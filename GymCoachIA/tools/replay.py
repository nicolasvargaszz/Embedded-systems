#!/usr/bin/env python3
"""Replay raw recordings through the firmware's rep counter and score it against the real reps.

It compiles tools/replay.cpp with the same CoachCore.h the Wio runs, so a threshold that works
here works on the board. Real reps come from `grabar.py --reps N` (stored in the .json next to
each raw .csv). Rest recordings ("descanso") are replayed as every exercise: any rep counted
there is a false positive.

  python3 tools/replay.py data/raw
  python3 tools/replay.py data/raw --set curl.target=100 --set sentadilla.goodRest=150 -v
  python3 tools/replay.py data/raw --sweep     # search target/goodRest (and the squat's maxTorso)
  python3 tools/replay.py data/raw --modelo    # the installed EI model, as the Wio runs it

--sweep scores each candidate by |good reps - real reps| over the recordings that have real reps,
plus every rep counted on a rest recording. It prints the best candidates and what to change in
CoachCore.h profile() and panel.html; it never edits them.

--modelo compiles the Edge Impulse library installed by tools/install_ei.py for this computer (once,
~30 s, cached in build/) together with the Wio's EIAdapter.h, and replays every recording through it:
F1 per window (like EI's Model testing, but with the Wio's own resampling), per participant, and
what AUTO mode would do: how long it takes to identify, wrong switches, reps counted vs real.
"""
from __future__ import annotations
import argparse
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXERCISES = ("curl", "sentadilla", "extension")
FAULTS = {1: "range", 2: "rest_range", 4: "fast", 8: "torso"}
FIELDS = ("startGate", "goodRest", "target", "maxTorso", "depart", "reversal", "minimumTravel",
          "minimumCycleMs", "minimumGoodMs", "restHoldMs", "maximumCycleMs")

LIBRARIES = ROOT / ".arduino" / "user" / "libraries"
EI_FLAGS = ["-O2", "-w", "-DEIDSP_USE_CMSIS_DSP=0", "-DEI_CLASSIFIER_TFLITE_ENABLE_CMSIS_NN=0",
            "-DTF_LITE_DISABLE_X86_NEON=1", "-DNDEBUG"]

def compilers() -> tuple[str, str]:
    cxx = shutil.which("clang++") or shutil.which("g++")
    cc = shutil.which("clang") or shutil.which("gcc")
    if not cxx or not cc:
        raise SystemExit("Install a C/C++ compiler; on macOS use xcode-select --install")
    return cc, cxx

def binary_ei() -> Path:
    """replay.cpp + the installed EI library, built for this computer. Objects are cached per model."""
    libraries = sorted(LIBRARIES.glob("*_inferencing"))
    if len(libraries) != 1 or not (ROOT / "firmware" / "WioCoach" / "ei_model.h").is_file():
        raise SystemExit("Install the model first: python3 tools/install_ei.py <edge-impulse-arduino.zip>")
    src = libraries[0] / "src"
    metadata = src / "model-parameters" / "model_metadata.h"
    cache = ROOT / "build" / "ei_host" / f"{libraries[0].name}-{int(metadata.stat().st_mtime)}"
    if not cache.is_dir():
        for old in cache.parent.glob("*"):
            shutil.rmtree(old)  # objects of a model that is no longer installed
        cache.mkdir(parents=True)
    include = ROOT / "build" / "host_include"
    include.mkdir(parents=True, exist_ok=True)
    shim = include / "Arduino.h"
    line = f'#include "{ROOT / "tools" / "host_ei.h"}"\n'
    if not shim.exists() or shim.read_text() != line:
        shim.write_text(line)
    cc, cxx = compilers()
    flags = EI_FLAGS + ["-I", str(src), "-I", str(include)]
    skip = ("/porting/arduino/", "/porting/particle/", "/porting/espressif/", "/CMSIS/")
    sources = [f for f in sorted(src.rglob("*")) if f.suffix in (".c", ".cpp")
               and not any(part in f.as_posix() for part in skip)]
    def build(source: Path) -> Path:
        out = cache / (source.relative_to(src).as_posix().replace("/", "__") + ".o")
        if not out.exists():
            command = [cc, "-std=c11"] if source.suffix == ".c" else [cxx, "-std=c++17"]
            done = subprocess.run(command + flags + ["-c", str(source), "-o", str(out)], capture_output=True, text=True)
            if done.returncode:
                raise SystemExit(f"Could not compile {source.name} for this computer:\n{done.stderr[-2000:]}")
        return out
    if not all((cache / (f.relative_to(src).as_posix().replace("/", "__") + ".o")).exists() for f in sources):
        print(f"Compiling the Edge Impulse library for this computer ({len(sources)} files, once)...", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=4) as pool:
        objects = list(pool.map(build, sources))
    out = ROOT / "build" / "replay_ei"
    inputs = [ROOT / "tools" / "replay.cpp", ROOT / "tools" / "host_ei.h", metadata,
              *(ROOT / "firmware" / "WioCoach").glob("*.h")]
    if not out.exists() or out.stat().st_mtime < max(f.stat().st_mtime for f in inputs):
        subprocess.run([cxx, "-std=c++17", "-DREPLAY_EI=1", *flags, str(ROOT / "tools" / "replay.cpp"),
                        *map(str, objects), "-o", str(out)], check=True)
    return out

def binary() -> Path:
    source = ROOT / "tools" / "replay.cpp"
    core = ROOT / "firmware" / "WioCoach" / "CoachCore.h"
    out = ROOT / "build" / ("replay.exe" if sys.platform == "win32" else "replay")
    newest = max(source.stat().st_mtime, core.stat().st_mtime)
    if not out.exists() or out.stat().st_mtime < newest:
        compiler = shutil.which("g++") or shutil.which("clang++")
        if not compiler:
            raise SystemExit("Install g++ or clang++; on macOS use xcode-select --install")
        out.parent.mkdir(exist_ok=True)
        subprocess.run([compiler, "-std=c++11", "-O2", "-Wall", "-Wextra", str(source), "-o", str(out)], check=True)
    return out

def overrides(values: list[str]) -> dict[str, list[str]]:
    result = {e: [] for e in EXERCISES}
    for item in values:
        key, sep, value = item.partition("=")
        exercise, dot, field = key.rpartition(".")
        targets = [exercise] if dot else list(EXERCISES)
        if not sep or field not in FIELDS or any(t not in EXERCISES for t in targets):
            raise SystemExit(f"Bad --set {item!r}. Use [exercise.]field=value, fields: {', '.join(FIELDS)}")
        for t in targets:
            result[t].append(f"{field}={value}")
    return result

def run(exe: Path, raw: Path, exercise: str, extra: list[str]):
    with raw.open("rb") as f:
        out = subprocess.run([str(exe), exercise, *extra], stdin=f, capture_output=True, text=True, check=True).stdout
    reps, summary = [], {}
    for line in out.splitlines():
        kind, *pairs = line.split()
        data = {k: float(v) for k, v in (p.split("=") for p in pairs)}
        if kind == "REP":
            reps.append(data)
        elif kind == "SUMMARY":
            summary = data
    return reps, summary

def label_of(raw: Path) -> str:
    return raw.name.split(".", 1)[0]

def defaults() -> dict[str, dict[str, float]]:
    """startGate/goodRest/target per exercise and the shared maxTorso, read from CoachCore.h."""
    core = (ROOT / "firmware" / "WioCoach" / "CoachCore.h").read_text()
    rule = r"p\.startGate = ([\d.]+); p\.goodRest = ([\d.]+); p\.target = ([\d.]+);"
    torso = float(re.search(r"float maxTorso = ([\d.]+);", core).group(1))
    result = {}
    for exercise, head in (("curl", r"if \(e == Exercise::Curl\) \{ "), ("sentadilla", r"if \(e == Exercise::Squat\) \{ "),
                           ("extension", r"else \{ ")):
        gate, rest, target = map(float, re.search(head + rule, core).groups())
        result[exercise] = dict(startGate=gate, goodRest=rest, target=target, maxTorso=torso)
    return result

def candidates(base: dict[str, float], exercise: str):
    """Grid around the current values. startGate keeps its distance to goodRest, and the target
    stays at least 5 deg beyond the return position in the exercise's direction."""
    gap = base["goodRest"] - base["startGate"]
    flexion = exercise != "extension"
    torsos = (35, 40, 45, 50, 55, 60) if exercise == "sentadilla" else (base["maxTorso"],)
    for target in range(int(base["target"]) - 25, int(base["target"]) + 26, 5):
        for rest in range(int(base["goodRest"]) - 20, int(base["goodRest"]) + 21, 5):
            if (rest - target if flexion else target - rest) < 5 or not 0 < target < 180 or not 0 < rest < 180:
                continue
            for torso in torsos:
                yield dict(target=float(target), goodRest=float(rest), startGate=float(rest - gap), maxTorso=float(torso))

def score(exe: Path, recordings, exercise: str, params: dict[str, float]) -> dict[str, float]:
    extra = [f"{k}={v:g}" for k, v in params.items()]
    result = Counter()
    for raw, label, real in recordings:
        _, s = run(exe, raw, exercise, extra)
        if label == "descanso":
            result["false_positives"] += int(s["attempts"])
        else:
            result["good_error"] += abs(int(s["good"]) - real)
            result["count_error"] += abs(int(s["attempts"]) - real)
            result["real"] += real
    result["cost"] = result["good_error"] + result["false_positives"]
    return result

def participant_of(raw: Path) -> str:
    return raw.name.split(".", 1)[1].split("_", 1)[0]

def modelo(exe: Path, files: list[Path]) -> int:
    from evaluate_predictions import evaluate
    from dataset import LABELS
    rows, auto = [], []
    for raw in files:
        with raw.open("rb") as f:
            out = subprocess.run([str(exe), "modelo"], stdin=f, capture_output=True, text=True, check=True).stdout
        label, person = label_of(raw), participant_of(raw)
        summary, reps = {}, 0
        for line in out.splitlines():
            kind, *pairs = line.split()
            data = dict(p.split("=", 1) for p in pairs)
            if kind == "WIN":
                rows.append(dict(participant=person, truth=label, prediction=data["label"]))
            elif kind == "SUMMARY":
                summary = data
        meta = raw.with_suffix(".json")
        real = json.loads(meta.read_text()).get("real_reps") if meta.exists() else None
        auto.append((raw, label, real, summary))
    if not rows:
        raise SystemExit("No window reached the model: the recordings need 2 s with all four angles")
    (ROOT / "data").mkdir(exist_ok=True)
    with (ROOT / "data").joinpath("modelo_predicciones.csv").open("w", newline="") as f:
        f.write("participant,truth,prediction\n" + "".join(f"{r['participant']},{r['truth']},{r['prediction']}\n" for r in rows))
    result = evaluate(rows)
    print(f"Windows of 2 s, one every 200 ms (like the Wio): {result['samples']}")
    print(f"Macro F1 {result['macro_f1']:.3f}, accuracy {result['accuracy']:.3f}\n")
    print(f"  {'truth / prediction':20s}" + "".join(f"{l:>11s}" for l in LABELS) + f"{'F1':>7s}")
    for i, l in enumerate(LABELS):
        print(f"  {l:20s}" + "".join(f"{v:11d}" for v in result["confusion_matrix"][i]) + f"{result['per_class'][l]['f1']:7.2f}")
    print("\nPer participant:")
    for person in sorted({r["participant"] for r in rows}):
        r = evaluate([x for x in rows if x["participant"] == person])
        print(f"  {person:12s} macro F1 {r['macro_f1']:.3f}  accuracy {r['accuracy']:.3f}  windows {r['samples']}")
    print("\nAUTO mode (Start set, then the Wio picks the exercise):")
    print(f"  {'file':52s} {'picked':>10s} {'after':>6s} {'switch':>6s} {'real':>4s} {'good':>4s} {'cnt':>4s}")
    right = exercise_files = 0
    for raw, label, real, s in auto:
        picked = s.get("exercise", "none")
        if label != "descanso":
            exercise_files += 1; right += picked == label
        after = f"{int(s.get('identified_ms', 0)) / 1000:.1f}s" if s.get("identified") == "1" else "-"
        print(f"  {raw.stem[:52]:52s} {picked:>10s} {after:>6s} {s.get('switches', '0'):>6s} "
              f"{'-' if real is None else real:>4} {s.get('good', '0'):>4s} {s.get('attempts', '0'):>4s}"
              + ("  <- wrong exercise" if label != "descanso" and picked != label else "")
              + ("  <- started a set while resting" if label == "descanso" and picked != "none" else ""))
    if exercise_files:
        print(f"\n  Right exercise at the end of the recording: {right}/{exercise_files}")
    print(f"\nWindow predictions saved to {ROOT / 'data' / 'modelo_predicciones.csv'}")
    return 0

def sweep(exe: Path, files: list[Path]) -> int:
    base = defaults()
    any_scored = False
    for exercise in EXERCISES:
        recordings = []
        for raw in files:
            label = label_of(raw)
            meta = raw.with_suffix(".json")
            real = json.loads(meta.read_text()).get("real_reps") if meta.exists() else None
            if label == "descanso" or (label == exercise and real is not None):
                recordings.append((raw, label, real))
        if not any(label == exercise for _, label, _ in recordings):
            print(f"{exercise}: no recordings with real reps (grabar.py asks for them); skipped")
            continue
        any_scored = True
        grid = list(candidates(base[exercise], exercise))
        with ThreadPoolExecutor(max_workers=4) as pool:
            scores = list(pool.map(lambda c: score(exe, recordings, exercise, c), grid))
        current = score(exe, recordings, exercise, base[exercise])
        change = lambda c: sum(abs(c[k] - base[exercise][k]) for k in ("target", "goodRest", "maxTorso"))
        ranked = sorted(zip(grid, scores), key=lambda x: (x[1]["cost"], change(x[0])))
        print(f"\n{exercise}: {sum(1 for _, l, _ in recordings if l == exercise)} recordings, "
              f"{current['real']} real reps, {sum(1 for _, l, _ in recordings if l == 'descanso')} rest recordings")
        print(f"  {'':9s} {'target':>6s} {'goodRest':>8s} {'startGate':>9s} {'maxTorso':>8s} "
              f"{'good_err':>8s} {'count_err':>9s} {'rest_fp':>7s}")
        def row(name, c, r):
            print(f"  {name:9s} {c['target']:6g} {c['goodRest']:8g} {c['startGate']:9g} {c['maxTorso']:8g} "
                  f"{r['good_error']:8d} {r['count_error']:9d} {r['false_positives']:7d}")
        row("current", base[exercise], current)
        for i, (c, r) in enumerate(ranked[:5], 1):
            row(f"#{i}", c, r)
        best, r = ranked[0]
        if r["cost"] >= current["cost"]:
            print("  The current values are already as good as any candidate: keep them.")
            continue
        print(f"  To apply #1: CoachCore.h profile() {exercise}: startGate = {best['startGate']:g}; "
              f"goodRest = {best['goodRest']:g}; target = {best['target']:g};")
        if exercise == "sentadilla" and best["maxTorso"] != base[exercise]["maxTorso"]:
            print(f"               CoachCore.h Profile: float maxTorso = {best['maxTorso']:g};  panel.html maxTorso: {best['maxTorso']:g}")
        print(f"               panel.html PROFILE {exercise}: start: {best['goodRest']:g}, target: {best['target']:g}")
        print(f"  Check it: python3 tools/replay.py data/raw " +
              " ".join(f"--set {exercise}.{k}={best[k]:g}" for k in ("startGate", "goodRest", "target", "maxTorso")))
    return 0 if any_scored else 1

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("paths", nargs="*", type=Path, default=[ROOT / "data" / "raw"], help="raw .csv files or folders")
    p.add_argument("--set", action="append", default=[], metavar="[EXERCISE.]FIELD=VALUE")
    p.add_argument("-v", "--verbose", action="store_true", help="print every rep")
    p.add_argument("--sweep", action="store_true", help="search the thresholds that best match the real reps")
    p.add_argument("--modelo", action="store_true", help="replay the installed Edge Impulse model, as the Wio runs it")
    a = p.parse_args()
    files = sorted({f for path in a.paths for f in ([path] if path.is_file() else path.glob("*.csv"))})
    files = [f for f in files if label_of(f) in (*EXERCISES, "descanso")]
    if not files:
        raise SystemExit("No raw recordings found (expected <label>.<persona>_... .csv from grabar.py)")
    if a.modelo:
        if a.set or a.sweep:
            raise SystemExit("--modelo runs the firmware's thresholds; drop --set/--sweep")
        return modelo(binary_ei(), files)
    if a.sweep:
        if a.set:
            raise SystemExit("--sweep searches the thresholds itself; drop --set")
        return sweep(binary(), files)
    exe, extra = binary(), overrides(a.set)
    totals = {e: Counter() for e in EXERCISES}
    print(f"{'file':58s} {'real':>4s} {'cnt':>4s} {'good':>4s} {'bad':>4s}  faults")
    for raw in files:
        label = label_of(raw)
        meta = raw.with_suffix(".json")
        real = json.loads(meta.read_text()).get("real_reps") if meta.exists() else None
        for exercise in (EXERCISES if label == "descanso" else (label,)):
            reps, s = run(exe, raw, exercise, extra[exercise])
            faults = Counter(name for r in reps if r["counted"] for bit, name in FAULTS.items() if int(r["faults"]) & bit)
            t = totals[exercise]
            if label == "descanso":
                t["false_positives"] += int(s["attempts"])
                if not s["attempts"]:
                    continue
                name, shown_real = f"{raw.stem[:46]} as {exercise}", "0"
            else:
                t["files"] += 1; t["counted"] += int(s["attempts"]); t["good"] += int(s["good"])
                t.update({f"fault_{k}": v for k, v in faults.items()})
                if real is not None:
                    t["real"] += real; t["scored_counted"] += int(s["attempts"]); t["abs_error"] += abs(int(s["attempts"]) - real)
                name, shown_real = raw.stem[:58], "?" if real is None else str(real)
            usable = 100 * s["usable"] / s["frames"] if s["frames"] else 0
            print(f"{name:58s} {shown_real:>4s} {int(s['attempts']):4d} {int(s['good']):4d} {int(s['bad']):4d}  "
                  f"{dict(faults) or '-'}  usable={usable:.0f}%")
            if a.verbose:
                for r in reps:
                    print(f"    t={r['t_ms'] / 1000:6.1f}s counted={int(r['counted'])} valid={int(r['valid'])} "
                          f"faults={int(r['faults'])} dur={int(r['duration_ms'])}ms min={r['min']:.0f} max={r['max']:.0f}")
    print("\nPer exercise:")
    for exercise, t in totals.items():
        if not t:
            continue
        line = f"  {exercise:11s} counted={t['counted']} good={t['good']}"
        if t["real"]:
            line += (f" | real={t['real']} counted_in_scored={t['scored_counted']}"
                     f" abs_error={t['abs_error']} ({100 * t['abs_error'] / t['real']:.0f}%)")
        line += f" | false_positives_in_rest={t['false_positives']}"
        faults = {k[6:]: v for k, v in t.items() if k.startswith("fault_")}
        print(line + (f" | faults={faults}" if faults else ""))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
