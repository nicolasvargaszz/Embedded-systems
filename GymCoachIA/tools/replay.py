#!/usr/bin/env python3
"""Replay raw recordings through the firmware's rep counter and score it against the real reps.

It compiles tools/replay.cpp with the same CoachCore.h the Wio runs, so a threshold that works
here works on the board. Real reps come from `grabar.py --reps N` (stored in the .json next to
each raw .csv). Rest recordings ("descanso") are replayed as every exercise: any rep counted
there is a false positive.

  python3 tools/replay.py data/raw
  python3 tools/replay.py data/raw --set curl.target=100 --set sentadilla.goodRest=150 -v
"""
from __future__ import annotations
import argparse
import json
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXERCISES = ("curl", "sentadilla", "extension")
FAULTS = {1: "range", 2: "rest_range", 4: "fast", 8: "torso"}
FIELDS = ("startGate", "goodRest", "target", "maxTorso", "depart", "reversal", "minimumTravel",
          "minimumCycleMs", "minimumGoodMs", "restHoldMs", "maximumCycleMs")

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

def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("paths", nargs="*", type=Path, default=[ROOT / "data" / "raw"], help="raw .csv files or folders")
    p.add_argument("--set", action="append", default=[], metavar="[EXERCISE.]FIELD=VALUE")
    p.add_argument("-v", "--verbose", action="store_true", help="print every rep")
    a = p.parse_args()
    files = sorted({f for path in a.paths for f in ([path] if path.is_file() else path.glob("*.csv"))})
    files = [f for f in files if label_of(f) in (*EXERCISES, "descanso")]
    if not files:
        raise SystemExit("No raw recordings found (expected <label>.<persona>_... .csv from grabar.py)")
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
