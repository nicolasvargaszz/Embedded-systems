#!/usr/bin/env python3
"""Compile, or explicitly upload, one board using project-local dependencies."""
import argparse
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOARDS = {"wio": ("Seeeduino:samd:seeed_wio_terminal", "WioCoach"),
          "xiao": ("esp32:esp32:XIAO_ESP32C3", "XiaoBridge")}

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("board", choices=BOARDS)
    p.add_argument("--upload", metavar="PORT", help="Flash this port after a successful compile")
    p.add_argument("--self-test", action="store_true", help="Wio output test; no camera inference")
    p.add_argument("--no-servo", action="store_true", help="Build Wio without Servo library")
    p.add_argument("--ei", action="store_true", help="Enable AUTO with the model from tools/install_ei.py")
    p.add_argument("--wifi", action="store_true", help="Phone web app over the Wio's own Wi-Fi (WebApp.h)")
    p.add_argument("--config", type=Path, default=ROOT / ".arduino" / "config.yaml")
    a = p.parse_args()
    if not a.config.is_file() or not shutil.which("arduino-cli"):
        p.error("Run tools/install_arduino.py first and ensure arduino-cli is on PATH")
    if a.board == "xiao" and (a.self_test or a.no_servo or a.ei):
        p.error("--self-test, --no-servo and --ei apply to the Wio only")
    if a.ei and not (ROOT / "firmware" / "WioCoach" / "ei_model.h").is_file():
        p.error("Run tools/install_ei.py <edge-impulse-arduino.zip> first")
    fqbn, folder = BOARDS[a.board]
    sketch = ROOT / "firmware" / folder
    build = ROOT / "build" / (a.board + ("-selftest" if a.self_test else ""))
    common = ["arduino-cli", "--config-file", str(a.config)]
    command = common + ["compile", "--fqbn", fqbn, "--build-path", str(build)]
    flags = []
    if a.self_test: flags.append("-DCOACH_SELF_TEST=1")
    if a.no_servo: flags.append("-DCOACH_USE_SERVO=0")
    if a.ei: flags.append("-DCOACH_USE_EI=1")
    if a.wifi:
        flags.append("-DCOACH_USE_WIFI=1")
        secrets = ROOT / "firmware" / "WioCoach" / "secrets.h"  # git-ignored; never commit it
        if not secrets.exists():
            import secrets as rnd
            password = "".join(rnd.choice("abcdefghjkmnpqrstuvwxyz23456789") for _ in range(10))
            secrets.write_text('#pragma once\n// Local only (git-ignored). Shown on the Wio screen at boot.\n'
                               'constexpr const char* WIFI_SSID = "GymCoach-IA";\n'
                               f'constexpr const char* WIFI_PASSWORD = "{password}";\n')
            print(f"Created {secrets} (git-ignored) with a random Wi-Fi password")
    if flags: command += ["--build-property", "compiler.cpp.extra_flags=" + " ".join(flags)]
    subprocess.run(command + [str(sketch)], check=True)
    if a.upload:
        subprocess.run(common + ["upload", "--fqbn", fqbn, "--port", a.upload,
                                 "--input-dir", str(build), str(sketch)], check=True)
