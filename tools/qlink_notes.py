#!/usr/bin/env python3
"""Turns every Q-Linked parameter of the real library while keys are played (the shared qlink_check plays no notes), with
whatever has to be set before that control can be heard. Run after tools/build_all.py: python tools/qlink_notes.py"""
import json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE.parents[1] / "tools"))
import build as sdk_build

exe = HERE / "build" / "qlink_notes.exe"
subprocess.run(sdk_build.find_zig(None) + ["c++", "-O2", "-std=c++17", "-I", str(HERE.parents[1] / "framework"),
               str(HERE / "tools" / "qlink_notes.cpp"), "-o", str(exe)], check=True)
params = json.loads((HERE / "build" / "params.json").read_text(encoding="utf8"))["params"]
by = {p["name"]: p for p in params}
used = {v for page in json.loads((HERE / "skins" / "Q-Links.json").read_text(encoding="utf8"))["Screen Mode Q-Links"]["map"]
        for v in page["Q-Links"].values() if v >= 0}

# why a control may not move the sound at every step
ALLOW = {"Drift": "a few cents of wander: under the render's difference floor at the low end; probe measures it",
         "Patch From": "picks the source for the next touched destination; it has no sound of its own"}


def value(name, v):
    p = by[name]
    return "%d=%.5f" % (p["index"], p["choices"].index(v) / (len(p["choices"]) - 1) if isinstance(v, str) else v)


def around(name):
    w = {}
    small = {"Machine": "Small"}
    if name.startswith("VCO3") or name == "Cord VCO3 FM":
        w["Mix VCO3"] = 1.0
    if name in ("VCO1 PWM", "High Pass", "S&H Level A", "S&H Level B"):
        w.update(small)
    if name == "VCO1 PWM":
        w.update({"VCO1 Wave": "Pulse"})
    if name in ("S&H Level A", "S&H Level B"):
        w.update({"VCO1 FM B": 0.6, "LFO Rate": 0.8})
    if name.endswith("FM B") and name.startswith("VCO"):
        w.update({"Attack": 0.4})
    if name in ("Ring A Level", "Ring B Level", "Cord Ring A", "Cord Ring B", "Cord VCF In 1"):
        w["Mix Ring"] = 1.0
    if name in ("Noise Colour", "Cord VCF In 5"):
        w["Mix Noise"] = 0.8
    if name in ("VCA AR", "AR Attack", "AR Release", "Cord VCA CV"):
        w.update({"VCA AR": 1.0, "VCA ADSR": 0.0})
    if name == "VCA ADSR":
        pass
    if name == "LFO Rate":
        w["VCO1 FM A"] = 0.6
    if name in ("S&H Output", "Cord VCO1 FM", "Cord S&H In"):
        w.update({"VCO1 FM A": 0.6, "LFO Rate": 0.8})
    if name == "Cord VCO2 FM":
        w.update({"VCO2 FM A": 0.6, "LFO Rate": 0.8})
    if name == "Cord VCO3 FM":
        w.update({"VCO3 FM A": 0.6, "LFO Rate": 0.8})
    if name == "Cord VCO2 PWM":
        w.update({"VCO2 PWM": 1.0})
    if name in ("Lag", "Cord Lag In"):
        w.update({"Cord VCF CV 3": "Lag", "Mod Amount": 0.8, "Cutoff": 0.4})
    if name == "Cord E Switch":
        w.update({"Cord VCF CV 3": "E Switch", "Mod Amount": 0.8, "Cutoff": 0.4, "LFO Rate": 0.8})
    if name in ("Inverter Offset", "Inverter Keys"):
        w.update({"Cord VCF CV 3": "Inverter", "Mod Amount": 0.8, "Cutoff": 0.5})
    if name in ("Mod Amount", "Cord VCF CV 3", "Key Track", "Cord VCF CV 2"):
        w.update({"Cutoff": 0.4})
    if name == "Cord VCF CV 3":
        w.update({"Mod Amount": 0.8})
    if name.startswith("Echo "):
        w.update({"Echo": 0.8, "Echo Repeats": 0.6, "Echo Time": 0.5})
    if name == "Chorus Rate":
        w["Chorus"] = 0.8
    if name == "Width":
        w["Chorus"] = 0.8
    if name == "VCO3 Width":                       # VCO3's pulse reaches the sound only through a cord
        w.update({"Cord VCF In 5": "VCO3 Pulse", "Mix Noise": 0.8, "Mix VCO3": 0.0})
    w.pop(name, None)
    return {k: v for k, v in w.items() if k in by}


def job(p):
    r = subprocess.run([str(exe), str(HERE / "build" / "native" / "sliderz.dll"), str(p["index"])] +
                       [value(k, v) for k, v in around(p["name"]).items()], capture_output=True, text=True)
    return p["name"], r.returncode, r.stdout.strip() or "LOOK  %s: no answer (exit %d)" % (p["name"], r.returncode)


todo = [p for p in params if p["index"] in used]
look = allowed = 0
with ThreadPoolExecutor(2) as pool:
    for name, code, text in pool.map(job, todo):
        why = ALLOW.get(name)
        if code or "-v" in sys.argv:
            print(text + (" (allowed: %s)" % why if code and why else ""), flush=True)
        look += code != 0 and not why
        allowed += code != 0 and bool(why)
print("qlink_notes: %d Q-Linked parameters, %d allowed, %d to look at" % (len(todo), allowed, look))
sys.exit(1 if look else 0)
