"""make_skin.py - Sliderz's touch screen: real sliders, touch switches and the patch bay over the printed panels.

    python tools/make_skin.py build/params.json skins --preview docs/skin-preview

Every page is printed once for each machine; the SMALL print lies over the BIG one and shows when MACHINE says Small, and a
control that does nothing on one machine is only there on the other. A patch cord is a picture shown while its destination
holds its source; cords of the same length share one picture. The four faders of a column, left to right, are that
Q-Link column, top to bottom.
"""
import argparse
import json
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

here = Path(__file__).resolve().parent
sdk = Path(os.getenv("MPC_SDK", here.parents[2]))
sys.path.insert(0, str(sdk / "tools"))
from gen_ui import Obj, obj, entry, component_definition as comp, action, overlay_component, knob_overlay_data, button_data, dump_json  # noqa: E402
import panel  # noqa: E402
import panel_geom as G  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("params", type=Path)
ap.add_argument("out", type=Path)
ap.add_argument("--preview", type=Path, required=True)
args = ap.parse_args()
for path in (args.out, args.preview):
    path.mkdir(parents=True, exist_ok=True)
for old in list(args.out.glob("*")) + list(args.preview.glob("*.png")):
    if old.is_file():
        old.unlink()

PL = json.loads(args.params.read_text(encoding="utf-8"))["params"][:len(panel.params)]
assert all(p["name"] == q[1] for p, q in zip(PL, panel.params)), "panel.py and build/params.json disagree"
ID = panel.ID
chassis = here / "chassis"
live_font = ImageFont.truetype(str(here / "fonts" / "TitilliumWeb-Bold.ttf"), 21)
FOCUS = "ffffc070"
TEXT = (246, 240, 226)


def H(pid):
    return "Parameter %d" % ID[pid]


def rect(x, y, w, h):
    return "%d %d %d %d" % (x, y, w, h)


assets, defs, tabs, links, touch = {}, {}, [], [], []
defs["knob overlay"] = overlay_component("KnobOverlay", knob_overlay_data(False), "ff1c1d20")
defs["bipolar overlay"] = overlay_component("KnobOverlay", knob_overlay_data(True), "ff1c1d20")


def label(size, handle="Data"):
    return obj(("version", 1),
               ("textStyle", obj(("version", 1), ("font", obj(("version", 1), ("name", "Titillium Web"), ("style", "SemiBold"), ("height", float(size)))),
                                 ("colour", "ff%02x%02x%02x" % TEXT), ("justification", "horizontallyCentred verticallyCentred"), ("case", "Original"))),
               ("type", "Value"), ("handleName", handle))


def gate(machine):
    """Shown only for this machine (None: always)."""
    return None if machine is None else ["IndexedEnabling/%d/2/%s" % (machine, H("machine"))]


def plate(page, m, lit=False):
    return Image.open(chassis / ("plate_%d_%s_%s.png" % (page, ("big", "small")[m], "lit" if lit else "rest"))).convert("RGB")


def cap(pid, m):
    name = "cap_%s.png" % (G.FADER[pid][1] if m == G.SMALL else "black")
    if name not in assets:
        assets[name] = Image.open(chassis / name).convert("RGBA")
    return name


def shown_value(pid):
    p = PL[ID[pid]]
    if pid in ("att", "dec", "rel", "aratt", "arrel", "etime"):
        v = panel.params[ID[pid]][2]
        return "%.0f ms" % v if v < 1000 else "%.1f s" % (v / 1000)
    if pid == "cutoff":
        return "900 Hz"
    if pid == "hpf":
        return "Off"
    unit = p.get("label") or ""
    return p["display"] + (" " + unit if unit else "")


def fader(pid, c, k, m, kids):
    i = ID[pid]
    x0, y0, x1, y1 = G.fader_box(c, k)
    w, h = x1 - x0, y1 - y0
    pic = cap(pid, m)
    bip = panel.params[i][3] < 0
    key = "fader %s%s" % (pic[4:-4], " bi" if bip else "")
    if key not in defs:
        over = "bipolar overlay" if bip else "knob overlay"
        slider = obj(("version", 4), ("sliderType", "TrackAndThumb"), ("direction", "Vertical"), ("thumbImage", pic), ("thumbTrackVisible", False),
                     ("revealedImage", ""), ("revealType", "Normal"), ("handleName", "Data"))
        defs[key] = comp([action("Mouse Down", "Q-Link", "Data", ""), action("Double Click", "Show Overlay", "Data", over),
                          action("Enter Pressed", "Show Overlay", "Data", over)],
                         [entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "10ffffff"), ("outlineColour", FOCUS), ("backgroundInset", 1.0),
                                                      ("outlineThickness", 2.0)), rect(0, 0, w, h), "No", "Show", "WhenFocussed"),
                          entry("slider", "Slider", slider, rect((w - G.THUMB[0]) // 2, 0, G.THUMB[0], G.TRACK_H), "No", "Show", "Always")],
                         "00000000")
    kids.append(entry("%s %s" % (PL[i]["name"], ("big", "small")[m]), key, obj(("version", 1), ("handleName", "Data")), rect(x0, y0, w, h),
                      "Yes", "Hide", "Always", remap=[("Data", H(pid))], invalidating=gate(m)))
    touch.append((m, PL[i]["name"], x0, y0, w, h))
    wx0, wy0, wx1, wy1 = G.win_box(c, k)              # outside the slider's own box: it is wider than a slot
    kids.append(entry("%s value %s" % (PL[i]["name"], ("big", "small")[m]), "Label", label(22), rect(wx0, wy0, wx1 - wx0, wy1 - wy0),
                      "No", "Hide", "Always", remap=[("Data", H(pid))], invalidating=gate(m)))


def draw_fader(im, pid, c, k, m):
    x0, y0, x1, y1 = G.fader_box(c, k)
    img = assets[cap(pid, m)]
    v = PL[ID[pid]]["default"]
    im.alpha_composite(img, (x0 + (x1 - x0 - img.width) // 2, int(round(y0 + (1 - v) * (G.TRACK_H - img.height)))))
    wx0, wy0, wx1, wy1 = G.win_box(c, k)
    ImageDraw.Draw(im).text(((wx0 + wx1) / 2, (wy0 + wy1) / 2), shown_value(pid), font=live_font, fill=TEXT, anchor="mm")


def keycap(kids, previews, plates, name, b, pid, opt, n, m, page):
    """A radio key or slide switch: opt of n. Both pictures are cut from the machine's two baked plates."""
    x0, y0, x1, y1 = b
    w, h = x1 - x0, y1 - y0
    tag = "k%d_%d_%d_%d_%d_" % (page, m, x0, y0, w)
    for state, k in (("off", 0), ("on", 1)):
        assets.setdefault("%s%s.png" % (tag, state), plates[m][k].crop(b))
    kids.append(entry(name, "Button", button_data(tag + "on.png", tag + "off.png", opt, n), rect(x0, y0, w, h), "No", "Hide", "Always",
                      remap=[("Data", H(pid))], invalidating=gate(m)))
    touch.append((m, name, x0, y0, w, h))
    on = int(round(PL[ID[pid]]["default"] * (n - 1))) == opt if pid != "machine" else m == opt
    previews[m].paste(assets[tag + ("on" if on else "off") + ".png"], (x0, y0))


def switches(c, cl, previews, plates, kids, page):
    for m in (G.BIG, G.SMALL):
        for pid, opt, text, b in G.switch_boxes(c, cl["switches"][m], G.tall(page, m)):
            if opt is None:
                continue
            p = panel.params[ID[pid]]
            n = len(p[7]) if p[6] == "choice" else 2
            keycap(kids, previews, plates, "%s %s %s" % (PL[ID[pid]]["name"], text, "small" if m else "big"), b, pid, opt, n, m, page)


def machine_keys(kids, previews, plates, page):
    for m in (G.BIG, G.SMALL):
        for opt, (b, text) in enumerate(zip(G.MACHINE_KEYS, ("BIG", "SMALL"))):
            keycap(kids, previews, plates, "Machine %s %d" % (text, m), b, "machine", opt, 2, m, page)


# ---------------------------------------------------------------- patch bay
def cord_piece(steps):
    d = steps * G.PITCH
    ax, bx = G.W // 2 - d // 2, G.W // 2 - d // 2 + d
    pad = 44 if abs(steps) < 2 else 24
    return (min(ax, bx) - pad, G.SRC_Y - 20, max(ax, bx) + pad, G.DST_Y + 46), ax    # the crop render_plates.py used


def cord_place(j, k):
    """(picture name, where on the page) of the cord from source k to destination j."""
    steps = G.DST_COL[j] - k
    (x0, y0, x1, y1), ax = cord_piece(steps)
    name = "cord_%d.png" % steps
    if name not in assets:
        pic = Image.open(chassis / name).convert("RGBA")
        # drop the faint veil the shadow catcher leaves over the whole crop; the cord and its shadow stay
        pic.putalpha(pic.split()[3].point(lambda a: 0 if a <= 30 else (a - 30) * 255 // 225))
        assets[name] = pic
    return name, (x0 + G.src_cx(k) - ax, y0, x1 - x0, y1 - y0)


def cord_text(pid, k):
    return ("Unplug" if pid == "psrc" else "Normal") if k == 0 else panel.SOURCES[k - 1]


def draw_patch(im, state):
    """The preview of one patch: cords and read-outs both from the same state."""
    for j, d in enumerate(panel.DESTS):
        k = state.get(d[0], 0)
        if k:
            name, (x, y, w, h) = cord_place(j, k)
            layer = Image.new("RGBA", im.size)
            layer.paste(assets[name].resize((w, h), Image.LANCZOS), (x, y))
            im.alpha_composite(layer)
    dr = ImageDraw.Draw(im)
    for j, pid in enumerate(G.CORD_IDS):
        x0, y0, x1, y1 = G.val_box(j)
        dr.text(((x0 + x1) / 2, (y0 + y1) / 2), cord_text(pid, state.get(pid, 0)), font=live_font, fill=TEXT, anchor="mm")
    k = state.get("psrc", 0)
    im.alpha_composite(assets["jack_ring.png"], (G.src_cx(k) - 24, G.SRC_Y - 24))


def patch_controls(kids, previews):
    off = Image.new("RGBA", (48, 48))
    ring = Image.new("RGBA", (48 * 4, 48 * 4))
    ImageDraw.Draw(ring).ellipse((14, 14, 177, 177), outline=(255, 190, 80, 255), width=17)
    assets["jack_clear.png"], assets["jack_ring.png"] = off, ring.resize((48, 48), Image.LANCZOS)
    # every possible cord is a picture that shows while its destination's value is its source; the pictures are shared by
    # length, so there are few of them
    cords = []
    for j, (pid, pname, text, normal) in enumerate(panel.DESTS):
        for k in range(1, G.SRC_N):
            name, at = cord_place(j, k)
            cords.append(entry("cord %s %d" % (text, k), "Image", obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", name),
                                                                      ("numFrames", 1), ("handleName", "Data")),
                               rect(*at), "No", "Hide", "Always", remap=[("Data", H(pid))],
                               invalidating=["IndexedEnabling/%d/%d/%s" % (k, G.SRC_N, H(pid))]))
    defs["cords"] = comp([], cords, "00000000", ignore_mouse=True)
    kids.append(entry("cords", "cords", obj(("version", 1), ("handleName", "Data")), rect(0, 0, G.W, G.H), "No", "Hide", "Always",
                      remap=[("Data", H("volume"))], invalidating=gate(G.BIG)))
    for k in range(G.SRC_N):
        cx = G.src_cx(k)
        name = "Patch From " + ("Unplug" if k == 0 else panel.SOURCES[k - 1])
        kids.append(entry(name, "Button", button_data("jack_ring.png", "jack_clear.png", k, G.SRC_N), rect(cx - 24, G.SRC_Y - 24, 48, 48), "No", "Hide",
                          "Always", remap=[("Data", H("psrc"))], invalidating=gate(G.BIG)))
        touch.append((G.BIG, name, cx - 24, G.SRC_Y - 24, 48, 48))
    n = len(panel.DESTS)
    for j, (pid, pname, text, normal) in enumerate(panel.DESTS):
        cx = G.dst_cx(j)
        kids.append(entry("Patch Tap " + text, "Button", button_data("jack_clear.png", "jack_clear.png", j + 1, n + 1), rect(cx - 24, G.DST_Y - 24, 48, 80), "No",
                          "Hide", "Always", remap=[("Data", H("tap"))], invalidating=gate(G.BIG)))
        touch.append((G.BIG, "tap " + text, cx - 24, G.DST_Y - 24, 48, 80))
    for j, pid in enumerate(G.CORD_IDS):
        x0, y0, x1, y1 = G.val_box(j)
        bw, bh = x1 - x0, 48
        if "cord box" not in defs:          # drag to step through the sources, or turn its Q-Link
            assets["cord_clear.png"] = Image.new("RGBA", (8, 8))
            defs["cord overlay"] = overlay_component("KnobOverlay", knob_overlay_data(False), "ff1c1d20")
            slider = obj(("version", 4), ("sliderType", "TrackAndThumb"), ("direction", "Vertical"), ("thumbImage", "cord_clear.png"),
                         ("thumbTrackVisible", False), ("revealedImage", ""), ("revealType", "Normal"), ("handleName", "Data"))
            defs["cord box"] = comp([action("Mouse Down", "Q-Link", "Data", ""), action("Double Click", "Show Overlay", "Data", "cord overlay"),
                                     action("Enter Pressed", "Show Overlay", "Data", "cord overlay")],
                                    [entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "10ffffff"), ("outlineColour", FOCUS),
                                                                 ("backgroundInset", 1.0), ("outlineThickness", 2.0)), rect(0, 0, bw, bh),
                                           "No", "Show", "WhenFocussed"),
                                     entry("slider", "Slider", slider, rect(0, 0, bw, bh), "No", "Show", "Always"),
                                     entry("value", "Label", label(22), rect(0, 8, bw, y1 - y0), "No", "Show", "Always")], "00000000")
        kids.append(entry(PL[ID[pid]]["name"], "cord box", obj(("version", 1), ("handleName", "Data")), rect(x0, y0 - 8, bw, bh), "Yes", "Hide",
                          "Always", remap=[("Data", H(pid))], invalidating=gate(G.BIG)))
        touch.append((G.BIG, "value " + pid, x0, y0 - 8, bw, bh))


def qmap(groups):
    m = {13 - 4 * k + c: ID[pid] for c, ids in enumerate(groups) for k, pid in enumerate(ids)}
    return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))


assert len({13 - 4 * k + c for c in range(4) for k in range(4)}) == 16

EXAMPLE = {"c_fm1": "S&H", "c_pwm": "VCO3 Saw", "c_rb": "Noise", "c_in5": "VCO3 Pulse", "c_cv2": "ADSR", "c_vacv": "AR",
           "c_sh": "VCO2 Saw", "c_esw": "Key CV", "psrc": "Velocity"}
for num, PAGE in enumerate(G.PAGES):
    kids = []
    plates = [[plate(num, m, lit) for lit in (False, True)] for m in (G.BIG, G.SMALL)]
    assets["page_%d_big.png" % num] = plates[0][0]
    assets["page_%d_small.png" % num] = plates[1][0]
    previews = [plates[0][0].convert("RGBA"), plates[1][0].convert("RGBA")]
    key = "small plate %d" % num
    defs[key] = comp([], [entry("plate", "Image", obj(("version", 2), ("imageType", "Regular"), ("colour", "0"), ("image", "page_%d_small.png" % num)),
                                rect(0, 0, G.W, G.H), "No", "Show", "Always", remap=[("Data", "Data")])], "00000000", ignore_mouse=True)
    kids.append(entry("small face", key, obj(("version", 1), ("handleName", "Data")), rect(0, 0, G.W, G.H), "No", "Hide", "Always",
                      remap=[("Data", H("volume"))], invalidating=gate(G.SMALL)))
    start = len(touch)
    if PAGE == "PATCH":
        patch_controls(kids, previews)
        groups = [G.CORD_IDS[4 * c:4 * c + 4] for c in range(4)]
        boxes = [rect(G.COL_X[c], G.VAL_Y - 30, G.COL_W, G.BOTTOM - G.VAL_Y + 30) for c in range(4)]
    else:
        groups = [cl["faders"] for cl in G.COLS[num]]
        boxes = []
        for c, cl in enumerate(G.COLS[num]):
            for k, pid in enumerate(cl["faders"]):
                for m in (G.BIG, G.SMALL):
                    if G.shown(pid, m):
                        fader(pid, c, k, m, kids)
                        draw_fader(previews[m], pid, c, k, m)
            switches(c, cl, previews, plates, kids, num)
            boxes.append(rect(G.COL_X[c], G.TRACK_Y - 4, G.COL_W, G.WIN_Y + G.WIN_STEP + G.WIN_H - G.TRACK_Y + 6))
    machine_keys(kids, previews, plates, num)
    for a in range(start, len(touch)):
        for b in range(a + 1, len(touch)):
            ma, na, ax, ay, aw, ah = touch[a]
            mb, nb, bx, by, bw, bh = touch[b]
            if ma == mb and ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah:
                sys.exit("touch areas overlap on %s: %s / %s" % (PAGE, na, nb))
    for t in touch[start:]:
        assert t[4] >= 48 and t[5] >= 48, (PAGE, t)
    tabs.append(obj(("version", 1), ("tabName", PAGE), ("fnKeyIndex", num), ("fnKeySubIndex", 0),
                    ("componentDefinition", comp([], kids, "ff30363f", bg_image="page_%d_big.png" % num)), ("qlinkBoundsData", boxes)))
    links.append(obj(("Tab", num + 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(groups))))
    if PAGE == "PATCH":                     # the default patch, and one with cords in: read-outs and cords from one state
        show = previews[0].copy()
        draw_patch(previews[0], {})
        draw_patch(show, {a: panel.SOURCES.index(b) + 1 for a, b in EXAMPLE.items()})
        show.convert("RGB").save(args.preview / ("%d-PATCH-cords.png" % (num + 1)))
    for m, mname in ((0, "big"), (1, "small")):
        previews[m].convert("RGB").save(args.preview / ("%d-%s-%s.png" % (num + 1, PAGE, mname)))
    im = previews[0].copy()
    dr = ImageDraw.Draw(im)
    for bx in boxes:
        x, y, w, h = map(int, bx.split())
        dr.rounded_rectangle((x, y, x + w, y + h), 5, outline=(255, 90, 200), width=2)
    im.convert("RGB").save(args.preview / ("%d-%s-frames.png" % (num + 1, PAGE)))

placed = {t[1] for t in touch}
missing = [p[1] for p in panel.params if p[6] == "float" and p[1] not in placed]
assert not missing, "not on any page: %s" % missing

total = 0
for name, im in assets.items():
    im.save(args.out / name, optimize=True)
    total += im.width * im.height * 4
print("skin: %d pictures, %.1f MB unpacked" % (len(assets), total / 1e6))

strings = [obj(("key", "Parameter %d" % i), ("value", ["Off", "On"] if q[6] == "bool" else list(q[7]))) for i, q in enumerate(panel.params)
           if q[6] in ("choice", "bool")]
info = obj(("version", 1), ("type", "CompleteDescription"))
tui = obj(("version", 1),
          ("componentDefinitions", obj(("version", 2), ("importFiles", []), ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs.items()]))),
          ("replacementStrings", strings), ("info", info), ("tabs", tabs))
q = obj(("version", 4), ("info", info), ("Screen Mode Q-Links", obj(("version", 4), ("map", links))),
        ("Program Mode Q-Links", qmap([cl["faders"] for cl in G.COLS[0]])))
for fn, data in (("TUI", obj(("pageData", tui))), ("Q-Links", q)):
    (args.out / (fn + ".json")).write_text(dump_json(data) + "\n", encoding="utf-8")

# tile art: the two machines side by side, a stretch of each face with its sliders, the middle left for the name
art = Image.new("RGBA", (810, 330))
for m, x in ((0, 0), (1, 405)):
    face = plate(0, m).convert("RGBA")
    for c, cl in enumerate(G.COLS[0]):
        for k, pid in enumerate(cl["faders"]):
            if G.shown(pid, m):
                fx0, fy0, fx1, _ = G.fader_box(c, k)
                img = assets[cap(pid, m)]
                v = (0.75, 0.35, 0.6, 0.2)[(k + c) % 4]
                face.alpha_composite(img, (fx0 + (fx1 - fx0 - img.width) // 2, int(fy0 + (1 - v) * (G.TRACK_H - img.height))))
    left = 34 if m == 0 else 642
    art.paste(face.crop((left, 66, left + 405, 66 + 330)), (x, 0))
art.convert("RGB").save(args.params.parent / "tile_art.png")
