"""panel_geom.py - where everything is on Sliderz's six pages (1280 x 628). One source for the print (panel_paint.py) and the
live skin (make_skin.py).

A page is four column frames. A frame holds up to four faders side by side (one Q-Link column, left to right = top to
bottom on the knobs) and up to three rows of touch switches, which may differ between the two machines.
"""
import panel

W, H = 1280, 628
PPU, TILT, PANEL_Z = 100.0, 15.0, 0.42                    # Blender: pixels per unit, camera tilt, panel height
CHEEK = 24                                                # BIG: the metal frame's side rails; SMALL: the wooden cheeks
HEADER = 60
COL_X = [34 + 304 * c for c in range(4)]
COL_W = 300
TOP, BOTTOM = 66, 616
TITLE_Y, NAME_Y = 77, 104
TRACK_Y, TRACK_H = 118, 252
WIN_Y, WIN_H, WIN_W = 374, 32, 88                        # read-outs: wider than a slot, so they sit in two staggered rows
WIN_STEP = 34
SW_Y, SW_STEP, KEY_H = 448, 56, 50
SLOT, SLOT_X0 = 68, 14
CAP = (47, 34)                                            # the slider cap; its picture (cap and shadow) is THUMB
THUMB = (60, 52)

ID = panel.ID
P = panel.params
BIG, SMALL = 0, 1

# fader prints and cap colours. Colour = job: blue pitch, orange modulation, red envelopes, white filter and level, grey mixer,
# black the rest, green effects.
FADER = {
    "c1": ("VCO 1", "blue"), "c2": ("VCO 2", "green"), "c3": ("VCO 3", "blue"), "f1": ("FINE 1", "blue"), "f2": ("FINE 2", "green"),
    "f3": ("FINE 3", "blue"), "pw1": ("WIDTH 1", "blue"), "pw2": ("WIDTH 2", "green"), "pw3": ("WIDTH 3", "blue"),
    "pwm1": ("PWM 1", "orange"), "pwm2": ("PWM 2", "orange"), "fm1a": ("FM 1 A", "orange"), "fm1b": ("FM 1 B", "orange"),
    "fm1c": ("FM 1 C", "orange"), "fm2a": ("FM 2 A", "orange"), "fm2b": ("FM 2 B", "orange"), "fm2c": ("FM 2 C", "orange"),
    "fm3a": ("FM 3 A", "orange"), "fm3b": ("FM 3 B", "orange"), "fm3c": ("FM 3 C", "orange"),
    "m1": ("MIX 1", "grey"), "m2": ("MIX 2", "grey"), "m3": ("MIX 3", "grey"), "mn": ("NOISE", "grey"), "mring": ("RING", "grey"),
    "ra": ("RING A", "grey"), "rb": ("RING B", "grey"), "ncol": ("COLOUR", "grey"),
    "cutoff": ("CUTOFF", "white"), "reso": ("RES", "white"), "hpf": ("HIGH P", "white"), "drive": ("DRIVE", "white"),
    "kbd": ("KEYS", "white"), "eamt": ("ENV", "white"), "cv3": ("MOD", "white"), "vel": ("VELO", "white"),
    "gain": ("GAIN", "black"), "vaar": ("BY AR", "black"), "vaad": ("BY ADSR", "black"), "vring": ("RING", "black"),
    "att": ("ATTACK", "red"), "dec": ("DECAY", "red"), "sus": ("SUSTAIN", "red"), "rel": ("RELEASE", "red"),
    "aratt": ("AR ATT", "red"), "arrel": ("AR REL", "red"), "lfo": ("LFO", "orange"), "lag": ("LAG", "orange"),
    "sha_l": ("S&H A", "orange"), "shb_l": ("S&H B", "orange"), "shlev": ("S&H OUT", "orange"), "vpofs": ("INV OFF", "orange"),
    "vpkbd": ("INV KEY", "orange"), "glide": ("GLIDE", "black"), "drift": ("DRIFT", "black"), "volume": ("VOLUME", "black"),
    "bend": ("BEND", "black"), "tune": ("TUNE", "black"), "echo": ("ECHO", "black"), "etime": ("TIME", "black"),
    "efb": ("REPEAT", "black"), "etone": ("TONE", "black"), "chor": ("CHORUS", "black"), "crate": ("RATE", "black"),
    "pan": ("PAN", "black"), "width": ("WIDTH", "black"), "revl": ("SPR L", "black"), "revr": ("SPR R", "black"),
    "mxf": ("VCF", "grey"), "mxa": ("VCA", "grey"),
}
# a fader that does nothing on one machine is not shown there
ONLY_BIG = {"c3", "f3", "pw3", "m3", "ra", "rb", "fm1c", "fm2c", "fm3a", "fm3b", "fm3c", "vaar", "vring", "shlev", "mxf", "mxa",
            "revl", "revr", "vpofs", "vpkbd", "pan"}
ONLY_SMALL = {"pwm1", "hpf", "sha_l", "shb_l"}

# switches: print, key texts
SWITCH = {
    "sync": ("SYNC", ["OFF", "ON"]), "w1": ("VCO 1", ["SAW", "PULSE"]), "w2": ("VCO 2", ["SAW", "PULSE"]),
    "fbig": ("FILTER", ["EARLY", "LATE"]), "fsmall": ("FILTER", ["I", "II", "III"]), "snr": ("MIXER", ["NOISE", "RING"]),
    "egate": ("ADSR", ["KEYS", "REPEAT"]), "rgate": ("AR", ["KEYS", "REPEAT"]), "envx": ("TIMES", ["x1", "x2", "x3"]),
    "svca": ("VCA BY", ["AR", "ADSR"]), "voices": ("VOICES", ["MONO", "POLY 4"]), "trig": ("TRIG", ["MULTI", "SINGLE"]),
    "octave": ("OCT", ["-2", "-1", "0", "+1", "+2"]), "prio": ("NOTE", ["LOW", "HIGH", "LAST"]),
    "r1": ("VCO 1", ["AUDIO", "LOW"]), "r2": ("VCO 2", ["AUDIO", "LOW"]), "r3": ("VCO 3", ["AUDIO", "LOW"]),
    "sfm1a": ("FM 1 A", ["SINE", "SQUARE"]), "sfm1b": ("FM 1 B", ["S&H", "ADSR"]), "sfm2a": ("FM 2 A", ["LFO", "S&H"]),
    "sfm2b": ("FM 2 B", ["S&H", "ADSR"]), "spw1": ("PWM 1", ["LFO", "ADSR"]), "spw2": ("PWM 2", ["LFO", "ADSR"]),
    "skb": ("KEYS", ["KEYS", "S&H"]), "smod": ("MOD", ["S&H", "LFO"]), "senv": ("ENV", ["ADSR", "AR"]),
    "shtrig": ("S&H BY", ["LFO", "KEYS"]), "sha": ("MIX A", ["SAW 1", "SQR 1"]), "shb": ("MIX B", ["NOISE", "SQR 2"]),
    "lsync": ("", ["FREE", "1/1", "1/2", "1/4", "1/8", "1/8T", "1/16", "1/32"]),
}

PAGES = ["SLIDERZ", "OSC", "FILTER", "MOD", "PATCH", "FX"]
SUBTITLE = ["THE MAIN SLIDERS", "OSCILLATORS", "FILTER, MIXER AND AMPLIFIER", "ENVELOPES, LFO AND SAMPLE AND HOLD", "PATCH BAY",
            "EFFECTS AND OUTPUT"]


def col(title, faders, big=(), small=(), both=(), title_small=None, note_big=None, note_small=None):
    return dict(title=(title, title_small or title), faders=faders, switches=(list(both) + list(big), list(both) + list(small)),
                note=(note_big, note_small))


# Page 1 is each machine's face: three oscillators on BIG, two on SMALL (the empty slot carries a printed legend).
COLS = {
    0: [col("OSCILLATORS", ["c1", "c2", "c3", "drift"], big=["sync", "voices"], small=["sync", "w1", "w2"], note_small="SYNC 2 TO 1"),
        col("MIXER", ["m1", "m2", "m3", "mn"], big=["trig"], small=["voices", "trig", "snr"], note_small="RING"),
        col("FILTER AND OUTPUT", ["cutoff", "reso", "glide", "volume"], big=["fbig", "octave"], small=["fsmall", "octave"]),
        col("ENVELOPE", ["att", "dec", "sus", "rel"], big=["egate", "envx"], small=["egate", "svca"])],
    1: [col("OSCILLATOR 1", ["c1", "f1", "fm1a", "fm1b"], both=["r1"], small=["sfm1a", "sfm1b"]),
        col("OSCILLATOR 2", ["c2", "f2", "fm2a", "fm2b"], both=["r2"], small=["sfm2a", "sfm2b"]),
        col("PULSE WIDTH", ["pw1", "pwm1", "pw2", "pwm2"], both=["sync"], small=["spw1", "spw2"]),
        col("OSCILLATOR 3", ["c3", "f3", "pw3", "fm3a"], big=["r3"], title_small="", note_small="TWO OSCILLATORS HERE")],
    2: [col("FILTER", ["cutoff", "reso", "hpf", "drive"], big=["fbig"], small=["fsmall"]),
        col("FILTER CONTROL", ["kbd", "eamt", "cv3", "vel"], small=["skb", "smod", "senv"]),
        col("MIXER", ["mring", "m3", "ra", "rb"], small=["snr"]),
        col("AMPLIFIER", ["gain", "vaar", "vaad", "vring"], small=["svca"])],
    3: [col("ADSR", ["att", "dec", "sus", "rel"], both=["egate"], big=["envx"]),
        col("AR, LFO AND LAG", ["aratt", "arrel", "lfo", "lag"], both=["rgate", "lsync"]),
        col("SAMPLE AND HOLD", ["sha_l", "shb_l", "shlev", "ncol"], small=["shtrig", "sha", "shb"]),
        col("MORE FM", ["fm1c", "fm2c", "fm3b", "fm3c"], title_small="", note_small="FIXED WIRING HERE")],
    5: [col("ECHO", ["echo", "etime", "efb", "etone"]),
        col("CHORUS AND WIDTH", ["chor", "crate", "pan", "width"]),
        col("SPRING AND MIXER", ["revl", "revr", "mxf", "mxa"], title_small="", note_small="NO SPRING HERE"),
        col("KEYBOARD", ["bend", "tune", "vpofs", "vpkbd"], big=["prio"])],
}
LSYNC_ROWS = 2          # the tempo choice takes two rows of four keys

# ---- patch bay (BIG only): sources in the upper row of jacks, destinations in the lower, on the same 48 px grid, so a cord's
# shape depends only on how far apart its two jacks are
SRC_N = len(panel.SOURCES) + 1          # with UNPLUG
PITCH, JACK_X0 = 48, 64
SRC_Y, DST_Y = 154, 368
DST_COL = [3, 4, 5, 6, 8, 9, 11, 12, 13, 14, 16, 17, 19, 20, 21]
VAL_Y = 492
CORD_IDS = [d[0] for d in panel.DESTS] + ["psrc"]
assert len(DST_COL) == len(panel.DESTS)


def src_cx(k):
    return JACK_X0 + PITCH * k


def dst_cx(j):
    return src_cx(DST_COL[j])


def val_box(j):
    """The value of cord j (the last is the picked source): 2 x 2 under one Q-Link column."""
    c, r = divmod(j, 4)
    x = COL_X[c] + 4 + 148 * (r % 2)
    y = VAL_Y + 58 * (r // 2)
    return (x, y, x + 144, y + 32)


def key_face(b):
    return (b[0] + 2, b[1] + 2, b[2] - 3, b[3] - 3)


MACHINE_KEYS = [(1020, 7, 1126, 55), (1132, 7, 1238, 55)]



def tall(page, machine):
    """BIG's first page has only two rows of switches, so they are taller."""
    return page == 0 and machine == BIG


def switch_boxes(c, pids, big_keys=False):
    """[(pid, option or None, text, box, label or None, label box)] for one column's switches."""
    y0, step, high = (456, 80, 68) if big_keys else (SW_Y, SW_STEP, KEY_H)
    out, y = [], y0
    x = COL_X[c]
    for pid in pids:
        label, texts = SWITCH[pid]
        lw = 40 if pid == "octave" else 92 if label else 8
        rows = LSYNC_ROWS if pid == "lsync" else 1
        per = len(texts) // rows
        kw = (COL_W - lw - (4 if pid == "octave" else 8)) // per
        for k, t in enumerate(texts):
            r, q = divmod(k, per)
            bx = x + lw + q * kw
            by = y + r * (high + 4 if pid == "lsync" else step)
            out.append((pid, k, t, (bx + 1, by, bx + kw - (1 if pid == "octave" else 3), by + high)))
        out.append((pid, None, label, (x + 8, y, x + max(lw - 4, 40), y + high)))
        y += step * rows - (4 if rows > 1 else 0)
    assert y <= BOTTOM + step - high, (c, pids, y)
    return out


def shown(pid, machine):
    return pid not in (ONLY_SMALL if machine == BIG else ONLY_BIG)


def fader_box(c, k):
    x = COL_X[c] + SLOT_X0 + SLOT * k
    return (x, TRACK_Y, x + SLOT, TRACK_Y + TRACK_H)


def win_box(c, k):
    x0, _, x1, _ = fader_box(c, k)
    cx, y = (x0 + x1) // 2, WIN_Y + WIN_STEP * (k % 2)
    return (cx - WIN_W // 2, y, cx + WIN_W // 2, y + WIN_H)


def check():
    faders, switches = set(), set()
    for page, cols in COLS.items():
        assert len(cols) == 4
        for cl in cols:
            assert len(cl["faders"]) == 4, cl
            faders.update(cl["faders"])
            for side in cl["switches"]:
                switches.update(side)
                assert sum(LSYNC_ROWS if s == "lsync" else 1 for s in side) <= 3, side
    for i, p in enumerate(P):
        pid, kind = p[0], p[6]
        if pid.startswith("c_") or pid in ("psrc", "tap", "machine"):
            continue
        if kind in ("choice", "bool"):
            assert pid in switches, "no switch for " + pid
            assert len(SWITCH[pid][1]) == (len(p[7]) if kind == "choice" else 2), pid
        else:
            assert pid in faders, "no fader for " + pid


check()
