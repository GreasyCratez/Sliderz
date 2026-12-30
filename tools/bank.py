"""The 64 programs (names ours), written to src/sz_bank.h.  python tools/bank.py [--level]

A program lists only what differs from the parameter defaults (tools/panel.py). --level measures every program with the
probe and stores a volume trim per program in tools/bank_levels.json.
"""
import json
import pathlib
import sys

import panel

root = pathlib.Path(__file__).resolve().parents[1]
LEVELS = root / "tools/bank_levels.json"

BIG, SMALL = {}, {"machine": "Small", "vaar": 0, "mxf": 0}


def P(name, base, **kw):
    d = dict(base)
    d.update(kw)
    return name, d


# ---------------- BIG: c_* are patch cords (value = source name) ----------------
BIG_PROGRAMS = [
    P("Init Big", BIG),
    P("Bass Root Cellar", BIG, c1=-12, c2=-12, w1="Pulse", m1=90, m2=70, cutoff=260, reso=30, eamt=45, dec=280, sus=20, rel=120, drive=20, prio="Low"),
    P("Bass Rubber Stair", BIG, c1=-12, c2=-12, f2=9, cutoff=180, reso=55, eamt=55, dec=220, sus=0, rel=100, fbig="Late", drive=35),
    P("Bass Twin Pipe", BIG, c1=-12, c2=-24, m1=85, m2=85, cutoff=420, reso=15, eamt=30, dec=500, sus=55, revl=6, revr=6),
    P("Bass Sync Growl", BIG, c1=-12, c2=-5, sync=1, m1=0, m2=90, fm2b=38, cutoff=900, reso=25, eamt=25, dec=350, sus=40, drive=30),
    P("Bass Ring Iron", BIG, c1=-12, c2=-7, m1=50, m2=0, mring=80, cutoff=700, reso=30, eamt=40, dec=260, sus=30),
    P("Lead Slider Solo", BIG, prio="Last", glide=22, m1=80, m2=80, f2=11, cutoff=1500, reso=35, eamt=30, att=12, dec=600, sus=70, rel=250, echo=28, revl=20, revr=20),
    P("Lead Sync Sweep", BIG, prio="Last", c2=7, sync=1, m1=0, m2=90, fm2b=60, cutoff=4000, reso=20, eamt=15, att=10, dec=1500, sus=35, rel=300, echo=22, glide=12),
    P("Lead Hollow Reed", BIG, w1="Pulse", m1=0, m2=90, pw2=30, c_pwm="VCO3 Saw", r3="Low", c3=-6, pwm2=25, cutoff=2200, reso=30, att=40, sus=80, revl=18, revr=18),
    P("Lead Whistle Self", BIG, m1=0, m2=0, mn=0, reso=92, cutoff=1046, kbd=100, eamt=0, att=60, sus=90, rel=300, glide=30, prio="Last", revl=35, revr=35, echo=20),
    P("Lead Octave Stack", BIG, c2=12, c3=-12, m1=70, m2=55, m3=75, cutoff=2600, reso=20, eamt=25, dec=700, sus=60, prio="Last", echo=15),
    P("Pad Slow Tide", BIG, m1=65, m2=65, m3=60, f2=8, f3=-9, c3=0, cutoff=700, reso=18, eamt=30, att=900, dec=2500, sus=70, rel=1800, chor=55, revl=35, revr=35),
    P("Pad Glass Orbit", BIG, m1=0, m2=55, m3=0, mring=55, c2=19, cutoff=3500, reso=10, att=600, sus=85, rel=2200, chor=45, revl=45, revr=45),
    P("Keys Plucked Wire", BIG, w1="Pulse", cutoff=350, reso=40, eamt=62, dec=320, sus=0, rel=280, vaad=100, revl=14, revr=14, vel=40),
    P("Keys Soft Organ", BIG, m1=55, c2=12, m2=45, c3=19, m3=35, cutoff=5000, reso=0, eamt=0, att=8, dec=100, sus=100, rel=90, chor=30, egate="Keys"),
    P("Brass Fanfare Panel", BIG, m1=80, m2=80, f2=-12, cutoff=420, reso=18, eamt=52, att=70, dec=600, sus=55, rel=180, voices="Poly 4", revl=18, revr=18),
    P("Poly Four Sliders", BIG, voices="Poly 4", m1=70, m2=60, cutoff=1200, reso=22, eamt=35, dec=800, sus=45, rel=500, chor=40, revl=20, revr=20),
    # ---- patched ----
    P("Patch Wandering Steps", BIG, c_cv2="S&H", eamt=40, reso=62, cutoff=600, lfo=8, lsync="1/16", c_vacv="ADSR", vaar=100, vaad=0, sus=70, echo=30, etime=375),
    P("Patch Clock Run Fog", BIG, c_fm1="S&H", c_fm2="S&H", fm1a=30, fm2a=30, lsync="1/8", egate="Repeat", dec=160, sus=0, rel=200, cutoff=1400, eamt=30, echo=35, etime=375, revl=30, revr=30),
    P("Patch Siren Pipe", BIG, c_fm1="VCO3 Saw", fm1a=26, r3="Low", c3=-14, m1=80, m2=0, cutoff=3000, sus=90, att=30, revl=30, revr=30),
    P("Patch Metal Bell", BIG, c_fm1="VCO2 Sine", fm1a=48, c2=19, mring=75, m1=0, m2=0, m3=0, cutoff=8000, att=5, dec=2500, sus=0, rel=2000, revl=40, revr=40),
    P("Patch Ring Gong", BIG, c2=6, f2=33, m1=0, m2=0, mring=90, cutoff=5000, reso=15, eamt=20, att=5, dec=4000, sus=0, rel=3500, c_rb="VCO2 Tri", revl=55, revr=55),
    P("Patch Wind Over Dunes", BIG, m1=0, m2=0, mn=90, ncol=50, reso=72, cutoff=600, eamt=0, c_cv3="Lag", c_lag="Noise", cv3=45, lag=80, att=1200, sus=100, rel=2500, revl=40, revr=40),
    P("Patch Kick Drum Cord", BIG, c1=-24, m1=45, m2=0, reso=80, cutoff=70, kbd=0, eamt=30, att=5, dec=220, sus=0, rel=180, c_cv2="ADSR", c_vacv="ADSR", vaar=100, vaad=0, drive=30, prio="Last"),
    P("Patch Snare Sand", BIG, m1=30, m2=0, mn=90, c1=-5, cutoff=4200, reso=20, eamt=25, att=5, dec=190, sus=0, rel=170, c_fm1="ADSR", fm1a=18, c_vacv="ADSR", vaar=100, vaad=0),
    P("Patch Switch Flip", BIG, c_in1="E Switch", mring=80, m1=0, m2=0, c_esw="VCO1 Saw", c_sh="VCO2 Saw", r2="Audio", c2=12, lsync="1/16", lfo=8, cutoff=1800, reso=40, egate="Keys", sus=75, echo=25, etime=250),
    P("Patch Inverted Swell", BIG, c_cv2="Inverter", c_lag="ADSR", lag=20, vpofs=30, eamt=55, cutoff=900, reso=45, att=600, dec=900, sus=30, rel=700, revl=25, revr=25),
    P("Patch Velocity Bite", BIG, c_cv3="Velocity", cv3=65, cutoff=250, reso=48, eamt=30, dec=240, sus=20, m1=85, m2=75, c2=-12),
    P("Patch Wheel Opens", BIG, c_cv3="Wheel", cv3=80, cutoff=300, reso=55, eamt=20, sus=80, c2=-12, m2=80, glide=15, prio="Last"),
    P("Patch Follower Wah", BIG, c_cv2="Follower", eamt=70, cutoff=250, reso=65, m1=90, m2=0, sus=0, dec=900),
    P("Patch Key High Fifths", BIG, c_cv3="VCO3 Saw", r3="Low", c3=-20, cv3=25, c2=7, m1=75, m2=75, cutoff=1000, reso=40, sus=70, chor=35),
    P("Patch Drone Engine", BIG, gain=55, vaad=0, m1=60, m2=60, c1=-24, c2=-24, f2=14, cutoff=350, reso=50, c_cv3="VCO3 Saw", r3="Low", c3=-30, cv3=30, revl=35, revr=35),
]

# ---------------- SMALL ----------------
SMALL_PROGRAMS = [
    P("Init Small", SMALL),
    P("Duo Two Fingers", SMALL, m1=80, m2=80, f2=8, cutoff=2000, reso=20, eamt=25, att=8, dec=700, sus=60, rel=250, chor=25),
    P("Duo Hollow Pair", SMALL, w1="Pulse", w2="Pulse", pw1=50, pw2=28, cutoff=2600, reso=25, sus=80, rel=300, echo=20),
    P("Duo Drone and Tune", SMALL, c1=-12, m1=75, m2=70, cutoff=1100, reso=35, eamt=30, dec=1200, sus=50, rel=600, trig="Single", echo=25),
    P("Duo Ring Talk", SMALL, snr="Ring", mn=90, m1=0, m2=0, mring=0, cutoff=4500, reso=15, sus=75, rel=400, echo=25),
    P("Duo Cross Sweep", SMALL, c2=7, sync=1, fm2b=55, spw1="ADSR", m1=40, m2=85, cutoff=5000, att=5, dec=1600, sus=20, rel=500),
    P("Bass Small Thump", SMALL, c1=-12, c2=-24, m1=85, m2=70, cutoff=220, reso=35, eamt=48, dec=200, sus=10, rel=90, fsmall="II 24 dB", drive=25),
    P("Bass Acid Ladder", SMALL, c1=-12, m1=90, m2=0, cutoff=240, reso=78, eamt=52, dec=170, sus=0, rel=90, fsmall="II 24 dB", drive=40, glide=15),
    P("Bass Two Pole Honk", SMALL, c1=-12, c2=-12, w1="Pulse", pw1=22, cutoff=350, reso=65, eamt=40, dec=260, sus=15, fsmall="I 12 dB"),
    P("Bass High Passed", SMALL, c1=-12, c2=-12, f2=12, cutoff=800, reso=30, eamt=35, hpf=140, dec=420, sus=45),
    P("Bass Pulse Motor", SMALL, c1=-24, c2=-12, w1="Pulse", w2="Pulse", pwm1=70, pwm2=60, lfo=3, cutoff=500, reso=20, sus=75, eamt=20, dec=500),
    P("Lead Small Screamer", SMALL, c2=12, sync=1, fm2b=42, m1=0, m2=90, cutoff=6000, reso=30, glide=20, sus=70, dec=900, rel=250, echo=30, drive=30),
    P("Lead Square Vibrato", SMALL, w1="Pulse", w2="Pulse", fm1a=12, fm2a=12, lfo=5.5, m1=70, m2=70, f2=-9, cutoff=3200, sus=85, glide=12, echo=22),
    P("Lead Narrow Voice", SMALL, w1="Pulse", pw1=14, m2=0, cutoff=1700, reso=45, eamt=30, att=45, sus=75, glide=25, rel=280, echo=25),
    P("Lead Three Versions", SMALL, m1=85, m2=60, c2=-12, fsmall="I 12 dB", cutoff=1400, reso=55, eamt=30, sus=65, glide=18, drive=20),
    P("Lead Fifth Stack", SMALL, c2=7, m1=75, m2=65, cutoff=2400, reso=25, eamt=28, dec=800, sus=55, chor=30, echo=20),
    P("Pad Two Voice Haze", SMALL, f2=10, pwm1=50, w1="Pulse", lfo=0.6, cutoff=900, reso=15, att=800, dec=2000, sus=75, rel=1600, eamt=20, chor=65, echo=25),
    P("Pad Slow Sync", SMALL, c2=5, sync=1, fm2a=30, lfo=0.3, m1=45, m2=65, cutoff=2500, att=700, sus=80, rel=1800, chor=55, echo=30),
    P("Keys Small Clav", SMALL, w1="Pulse", w2="Pulse", pw1=18, pw2=10, hpf=350, cutoff=1500, reso=30, eamt=40, dec=300, sus=0, rel=120, svca="ADSR", vel=50),
    P("Keys Twin Pluck", SMALL, c2=12, m1=75, m2=50, cutoff=400, reso=35, eamt=60, dec=400, sus=0, rel=400, echo=28, chor=20),
    P("Keys Reed Couple", SMALL, w1="Pulse", pw1=32, spw1="LFO", pwm1=30, lfo=4, cutoff=1900, hpf=120, att=20, dec=300, sus=80, rel=140),
    P("Seq Sample Steps", SMALL, fm1b=45, fm2b=45, sfm1b="S&H", sfm2b="S&H", shtrig="LFO", sha_l=0, shb_l=100, lsync="1/16", sus=80, cutoff=2000, reso=40, echo=30, etime=375),
    P("Seq Bubble Filter", SMALL, cv3=60, smod="S&H", lsync="1/8 T", reso=70, cutoff=600, eamt=15, sus=85, shb_l=100, lag=15, echo=25),
    P("Seq Repeat Hammer", SMALL, egate="Repeat", rgate="Repeat", lsync="1/8", dec=130, sus=0, rel=100, cutoff=700, reso=45, eamt=50, m2=80, c2=-12),
    P("Seq Scale Ladder", SMALL, sha="VCO1 Saw", sha_l=80, shb_l=0, r1="Low", c1=4, fm2a=55, sfm2a="S&H Mix", lsync="1/16", m1=0, m2=90, sus=85, cutoff=2600, echo=30),
    P("FX Falling Saucer", SMALL, fm1a=70, sfm1a="LFO Square", fm2a=40, sfm2a="LFO", lfo=2.5, sus=90, cutoff=4000, rel=900, echo=45, efb=60),
    P("FX Radio Static", SMALL, mn=80, m1=0, m2=40, cv3=75, smod="S&H", lfo=14, reso=60, cutoff=1500, sus=80, hpf=400, echo=30),
    P("FX Robot Chorus", SMALL, snr="Ring", mn=85, m1=30, m2=0, fm1b=40, sfm1b="ADSR", dec=600, sus=30, cutoff=3000, reso=40, chor=60, echo=30),
    P("FX Sync Riser", SMALL, c2=-5, sync=1, fm2b=80, att=2500, dec=2000, sus=90, rel=800, m1=0, m2=90, cutoff=7000, echo=35),
    P("Perc Small Tom", SMALL, c1=-12, m1=70, m2=0, reso=72, cutoff=140, kbd=100, eamt=30, dec=240, sus=0, rel=220, fsmall="I 12 dB", vaad=100),
    P("Perc Noise Hat", SMALL, mn=100, m1=0, m2=0, hpf=3500, cutoff=16000, dec=320, sus=0, rel=200, eamt=0),
    P("Perc Zap Gun", SMALL, m1=90, m2=0, fm1b=72, sfm1b="ADSR", att=5, dec=220, sus=0, rel=200, cutoff=5000, reso=30, echo=25),
]

PROGRAMS = BIG_PROGRAMS + SMALL_PROGRAMS


def value(pid, v):
    p = panel.params[panel.ID[pid]]
    if p[6] == "choice":
        if pid.startswith("c_") or pid == "psrc":
            assert v == "Normal" or v in panel.SOURCES, (pid, v)
        return float(p[7].index(v)) if isinstance(v, str) else float(v)
    assert p[3] <= v <= p[4], (pid, v, p[3], p[4])
    return float(v)


def generate():
    assert len(PROGRAMS) == 64, len(PROGRAMS)
    names = [n for n, _ in PROGRAMS]
    assert len(set(names)) == 64 and max(map(len, names)) <= 23, max(names, key=len)
    trims = json.loads(LEVELS.read_text()) if LEVELS.exists() else {}
    out = ["// Generated by tools/bank.py - do not hand-edit.", "#pragma once", '#include "sz_params.h"', "", "namespace sz {",
           "struct Set { int id; float v; };", "struct Program { const char* name; const Set* set; int count; };"]
    table = []
    cords = 0
    for n, (name, d) in enumerate(PROGRAMS):
        d = dict(d)
        vol = d.get("volume", -6.0) + trims.get(name, 0.0)
        d["volume"] = round(max(-40.0, min(6.0, vol)), 2)
        cords += any(k.startswith("c_") for k in d)
        items = ", ".join("{k_%s, %.4ff}" % (k, value(k, v)) for k, v in sorted(d.items(), key=lambda kv: panel.ID[kv[0]]))
        out.append("static const Set kSet%d[] = {%s};" % (n, items))
        table.append('    {%s, kSet%d, %d},' % (json.dumps(name), n, len(d)))
    out += ["static const Program kPrograms[] = {"] + table + ["};", "} // namespace sz"]
    (root / "src/sz_bank.h").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("bank: %d programs, %d with cords, %d BIG, %d SMALL" % (len(PROGRAMS), cords, len(BIG_PROGRAMS), len(SMALL_PROGRAMS)))


def level():
    import probe
    exe = probe.build()
    trims = json.loads(LEVELS.read_text()) if LEVELS.exists() else {}
    for _ in range(2):
        res = probe.spread(exe, [["--level", i, 2] for i in range(2)])
        got = {}
        for code, text in res:
            for line in text.splitlines():
                if line.startswith("L\t"):
                    _, idx, loud, pk = line.split("\t")
                    got[int(idx)] = (float(loud), float(pk))
        assert len(got) == 64, len(got)
        target = -23.0
        for i, (loud, pk) in got.items():
            step = target - loud
            if pk > 1e-6:
                step = min(step, 20 * __import__("math").log10(0.88 / pk))     # keep four notes under 0.9
            name = PROGRAMS[i][0]
            trims[name] = round(max(-30.0, min(12.0, trims.get(name, 0.0) + step)), 2)
        LEVELS.write_text(json.dumps(trims, indent=1))
        generate()
        exe = probe.build()
    vals = [v[0] for v in got.values()]
    print("level: before last pass %.1f .. %.1f dB" % (min(vals), max(vals)))


if __name__ == "__main__":
    generate()
    if "--level" in sys.argv:
        level()
