"""One ordered contract for GreasyCratez Sliderz: the parameter list (order and ids permanent once released), the patch bay's
sources and destinations, and the generated src/sz_params.h.

    python tools/panel.py        writes src/sz_params.h and refreshes plugin.json
"""
import json
import pathlib

VERSION = "0.1.1"
UID = "Sldz"
DESCRIPTION = ("Two slider synths in one, in the spirit of the classic American semi-modular and duophonic keyboards of the "
               "early 1970s. BIG: three oscillators, ring modulator, four-pole filter, two envelopes, sample and hold, spring "
               "reverb and a patch bay whose cords override the built-in wiring. SMALL: a duophonic pair with hard sync, three "
               "filter versions and a high-pass. 64 programs.")
root = pathlib.Path(__file__).resolve().parents[1]

params = []     # (id, name, default, lo, hi, unit, kind, choices, dec, group)
_group = ""


def group(g):
    global _group
    _group = g


def add(pid, name, val, lo=0.0, hi=100.0, unit="%", kind="float", choices=None, dec=0):
    params.append((pid, name, val, lo, hi, unit, kind, choices, dec, _group))


def choice(pid, name, opts, index=0):
    add(pid, name, index, 0, len(opts) - 1, "", "choice", opts, 0)


def toggle(pid, name, val=0):
    add(pid, name, val, 0, 1, "", "bool", None, 0)


# Patch bay. Index in a cord parameter: 0 = the built-in wiring, k = SOURCES[k-1].
SOURCES = ["VCO1 Saw", "VCO1 Sqr", "VCO2 Tri", "VCO2 Saw", "VCO2 Sine", "VCO2 Pulse", "VCO3 Saw", "VCO3 Pulse",
           "Noise", "Ring Mod", "ADSR", "AR", "S&H", "Clock", "Lag", "Inverter", "E Switch", "Follower",
           "Key CV", "Key High", "Wheel", "Velocity", "VCF Out", "VCA Out"]
# short print on the jack (two lines)
SRC_PRINT = [("VCO1", "SAW"), ("VCO1", "SQR"), ("VCO2", "TRI"), ("VCO2", "SAW"), ("VCO2", "SIN"), ("VCO2", "PLS"),
             ("VCO3", "SAW"), ("VCO3", "PLS"), ("NOISE", ""), ("RING", ""), ("ADSR", ""), ("AR", ""), ("S&H", ""),
             ("CLK", ""), ("LAG", ""), ("INV", ""), ("E-SW", ""), ("FOLL", ""), ("KEY", "CV"), ("KEY", "HIGH"),
             ("WHL", ""), ("VEL", ""), ("VCF", "OUT"), ("VCA", "OUT")]
S = {n: i + 1 for i, n in enumerate(SOURCES)}
# (id, parameter name, print, built-in source)
DESTS = [("c_fm1", "Cord VCO1 FM", "1 FM", "S&H"), ("c_fm2", "Cord VCO2 FM", "2 FM", "S&H"),
         ("c_pwm", "Cord VCO2 PWM", "2 PWM", "Noise"), ("c_fm3", "Cord VCO3 FM", "3 FM", "Noise"),
         ("c_ra", "Cord Ring A", "RING A", "VCO1 Sqr"), ("c_rb", "Cord Ring B", "RING B", "VCO2 Sine"),
         ("c_in1", "Cord VCF In 1", "VCF 1", "Ring Mod"), ("c_in5", "Cord VCF In 5", "VCF 5", "Noise"),
         ("c_cv2", "Cord VCF CV 2", "CUT 2", "ADSR"), ("c_cv3", "Cord VCF CV 3", "CUT 3", "VCO2 Sine"),
         ("c_vain", "Cord VCA In", "VCA IN", "VCF Out"), ("c_vacv", "Cord VCA CV", "VCA CV", "AR"),
         ("c_sh", "Cord S&H In", "S&H IN", "Noise"), ("c_lag", "Cord Lag In", "LAG IN", "Follower"),
         ("c_esw", "Cord E Switch", "SW IN", "VCO2 Sine")]

group("Master")
add("volume", "Volume", -6.0, -40.0, 6.0, "dB", dec=1)                      # parameter 0: nudged on every load
choice("machine", "Machine", ["Big", "Small"])
choice("voices", "Voices", ["Mono", "Poly 4"])
choice("prio", "Priority", ["Low", "High", "Last"])
choice("trig", "Trigger", ["Multi", "Single"])
add("glide", "Glide", 0.0)
add("bend", "Bend Range", 2, 0, 12, "st", "int")
choice("octave", "Octave", ["-2", "-1", "0", "+1", "+2"], 2)
add("tune", "Tune", 0.0, -100.0, 100.0, "ct")
add("drift", "Drift", 20.0)
add("vel", "Velocity", 0.0)

group("Oscillators")
add("c1", "VCO1 Coarse", 0, -36, 36, "st", "int")
add("f1", "VCO1 Fine", 0.0, -100.0, 100.0, "ct")
choice("r1", "VCO1 Range", ["Audio", "Low"])
choice("w1", "VCO1 Wave", ["Saw", "Pulse"])
add("c2", "VCO2 Coarse", 0, -36, 36, "st", "int")
add("f2", "VCO2 Fine", 6.0, -100.0, 100.0, "ct")
choice("r2", "VCO2 Range", ["Audio", "Low"])
choice("w2", "VCO2 Wave", ["Saw", "Pulse"])
toggle("sync", "Sync", 0)
add("c3", "VCO3 Coarse", -12, -36, 36, "st", "int")
add("f3", "VCO3 Fine", -5.0, -100.0, 100.0, "ct")
choice("r3", "VCO3 Range", ["Audio", "Low"])
add("pw1", "VCO1 Width", 50.0, 5.0, 50.0)
add("pwm1", "VCO1 PWM", 0.0)
add("pw2", "VCO2 Width", 50.0, 5.0, 50.0)
add("pwm2", "VCO2 PWM", 0.0)
add("pw3", "VCO3 Width", 50.0, 5.0, 50.0)
add("fm1a", "VCO1 FM A", 0.0)
add("fm1b", "VCO1 FM B", 0.0)
add("fm1c", "VCO1 FM C", 0.0)
add("fm2a", "VCO2 FM A", 0.0)
add("fm2b", "VCO2 FM B", 0.0)
add("fm2c", "VCO2 FM C", 0.0)
add("fm3a", "VCO3 FM A", 0.0)
add("fm3b", "VCO3 FM B", 0.0)
add("fm3c", "VCO3 FM C", 0.0)

group("Small Switches")
choice("sfm1a", "VCO1 FM A Source", ["LFO Sine", "LFO Square"])
choice("sfm1b", "VCO1 FM B Source", ["S&H", "ADSR"])
choice("sfm2a", "VCO2 FM A Source", ["LFO", "S&H Mix"])
choice("sfm2b", "VCO2 FM B Source", ["S&H", "ADSR"], 1)
choice("spw1", "VCO1 PWM Source", ["LFO", "ADSR"])
choice("spw2", "VCO2 PWM Source", ["LFO", "ADSR"])
choice("snr", "Noise or Ring", ["Noise", "Ring"])
choice("skb", "VCF Source A", ["Keyboard", "S&H Mix"])
choice("smod", "VCF Source B", ["S&H", "LFO"])
choice("senv", "VCF Source C", ["ADSR", "AR"])
choice("svca", "VCA Envelope", ["AR", "ADSR"], 1)
choice("sha", "S&H Mix A", ["VCO1 Saw", "VCO1 Sqr"])
choice("shb", "S&H Mix B", ["Noise", "VCO2 Sqr"])
choice("shtrig", "S&H Trigger", ["LFO", "Keys"])

group("Mixer and Ring")
add("ncol", "Noise Colour", 0.0)
add("mring", "Mix Ring", 0.0)
add("m1", "Mix VCO1", 80.0)
add("m2", "Mix VCO2", 60.0)
add("m3", "Mix VCO3", 0.0)
add("mn", "Mix Noise", 0.0)
add("ra", "Ring A Level", 100.0)
add("rb", "Ring B Level", 100.0)

group("Filter and Amp")
add("cutoff", "Cutoff", 900.0, 16.0, 16000.0, "Hz", "log")
add("reso", "Resonance", 20.0)
add("kbd", "Key Track", 50.0)
add("eamt", "Env Amount", 40.0)
add("cv3", "Mod Amount", 0.0)
add("hpf", "High Pass", 16.0, 16.0, 16000.0, "Hz", "log")
choice("fbig", "Big Filter", ["Early", "Late"])
choice("fsmall", "Small Filter", ["I 12 dB", "II 24 dB", "III 24 dB"], 2)
add("drive", "Drive", 0.0)
add("gain", "VCA Gain", 0.0)
add("vaar", "VCA AR", 0.0)
add("vaad", "VCA ADSR", 100.0)
add("vring", "VCA Ring", 0.0)

group("Envelopes")
add("att", "Attack", 5.0, 5.0, 5000.0, "ms", "log")
add("dec", "Decay", 400.0, 10.0, 8000.0, "ms", "log")
add("sus", "Sustain", 60.0)
add("rel", "Release", 200.0, 15.0, 10000.0, "ms", "log")
add("aratt", "AR Attack", 5.0, 5.0, 5000.0, "ms", "log")
add("arrel", "AR Release", 200.0, 10.0, 8000.0, "ms", "log")
choice("egate", "ADSR Gate", ["Keys", "Repeat"])
choice("rgate", "AR Gate", ["Keys", "Repeat"])
choice("envx", "Env Time", ["x1", "x2", "x3"])

group("LFO and Sample Hold")
add("lfo", "LFO Rate", 5.0, 0.2, 20.0, "Hz", "log", dec=1)
choice("lsync", "LFO Sync", ["Free", "1/1", "1/2", "1/4", "1/8", "1/8 T", "1/16", "1/32"])
add("sha_l", "S&H Level A", 0.0)
add("shb_l", "S&H Level B", 100.0)
add("shlev", "S&H Output", 100.0)
add("lag", "Lag", 0.0)
add("vpofs", "Inverter Offset", 0.0, -100.0, 100.0)
add("vpkbd", "Inverter Keys", 0.0)

group("Output")
add("mxf", "Mixer VCF", 0.0)
add("mxa", "Mixer VCA", 100.0)
add("pan", "Pan", 0.0, -100.0, 100.0)
add("revl", "Spring Left", 15.0)
add("revr", "Spring Right", 15.0)
add("echo", "Echo", 0.0)
add("etime", "Echo Time", 350.0, 20.0, 1000.0, "ms", "log")
add("efb", "Echo Repeats", 35.0, 0.0, 90.0)
add("etone", "Echo Tone", 50.0)
add("chor", "Chorus", 0.0)
add("crate", "Chorus Rate", 30.0)
add("width", "Width", 100.0)

group("Patch")
for pid, name, _, _ in DESTS:
    choice(pid, name, ["Normal"] + SOURCES)
choice("psrc", "Patch From", ["Unplug"] + SOURCES)
group("Live")
choice("tap", "Patch Tap", ["-"] + [d[2] for d in DESTS])

ID = {p[0]: i for i, p in enumerate(params)}
assert len(ID) == len(params), "duplicate parameter id"
assert len({p[1] for p in params}) == len(params), "duplicate parameter name"
assert params[0][0] == "volume"

# (name, function key)
TABS = ["SLIDERZ", "OSC", "FILTER", "MOD", "PATCH", "FX"]


def generate():
    pj = root / "plugin.json"
    p = json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else {}
    p.pop("supportsMPE", None)
    p.update({"name": "Sliderz", "manufacturer": "GreasyCratez", "author": "GreasyCratez", "version": VERSION,
              "sdk-version": "1.2", "format": "vst2", "kind": "instrument", "uid": UID, "numInputs": 0, "numOutputs": 2,
              "category": "Synth", "file32": "VST/sliderz-arm32.so", "file64": "VST/sliderz-arm64.so",
              "description": DESCRIPTION, "url": "https://greasy.wtf/cratez", "license": "MIT"})
    pj.write_text(json.dumps(p, indent=2) + "\n", encoding="utf-8")
    src = ["// Generated by tools/panel.py - do not hand-edit. Order and ids are permanent once released.", "#pragma once",
           '#include "mpc_plugin.h"', "#include <array>", "", "namespace sz {",
           "enum Param { " + ", ".join("k_" + a[0] for a in params) + ", Count };",
           "enum Source { s_Normal, " + ", ".join("s_" + n.replace(" ", "").replace("&", "") for n in SOURCES) + ", SourceCount };",
           "enum Dest { " + ", ".join("d_" + d[0][2:] for d in DESTS) + ", DestCount };",
           "constexpr int kCord0 = %d;" % ID[DESTS[0][0]],
           "constexpr int kNormalled[DestCount] = {%s};" % ", ".join(str(S[d[3]]) for d in DESTS),
           "using Patch = std::array<float, Count>;", "", "inline mpc::Param descriptor(int i) {", "    switch (i) {"]
    for i, (pid, name, v, lo, hi, u, k, c, dec, g) in enumerate(params):
        if k == "choice":
            e = 'mpc::choiceParam("%s", "%s", {%s}, %d)' % (pid, name, ", ".join(json.dumps(t) for t in c), int(v))
        elif k == "bool":
            e = 'mpc::boolParam("%s", "%s", %s)' % (pid, name, "true" if v else "false")
        elif k == "int":
            e = 'mpc::intParam("%s", "%s", %d, %d, %d, "%s")' % (pid, name, int(lo), int(hi), int(v), u)
        elif k == "log":
            e = 'mpc::logParam("%s", "%s", %.6ff, %.6ff, %.6ff, "%s", %d)' % (pid, name, lo, hi, v, u, dec)
        else:
            e = 'mpc::floatParam("%s", "%s", %.6ff, %.6ff, %.6ff, "%s", %d, 1.00f)' % (pid, name, lo, hi, v, u, dec)
        src.append("    case %d: return %s;" % (i, e))
    src += ["    default: return {};", "    }", "}", "} // namespace sz"]
    (root / "src/sz_params.h").write_text("\n".join(src) + "\n", encoding="utf-8")
    print("panel: %d parameters, %d sources, %d destinations" % (len(params), len(SOURCES), len(DESTS)))


if __name__ == "__main__":
    generate()
