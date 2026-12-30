"""panel_paint.py - the print on Sliderz's two machines, at 2x, for render_plates.py to project on the 3D panels.

    python tools/panel_paint.py          writes tools/chassis/print_*.png and keys_*.png

BIG: white print on a grey-blue panel, white-boxed titles, keycaps with lamps. SMALL: cream print on a black panel, thin
ochre frames, slide switches. "lit" sheets are the same print with every key chosen; make_skin.py cuts both pictures of a
key from the two rendered plates.
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gc_mark  # noqa: E402
import panel  # noqa: E402
import panel_geom as G  # noqa: E402

S = 2
OUT = os.path.join(HERE, "chassis")
MN = ("big", "small")
PANEL = [(86, 98, 116), (25, 24, 23)]          # base colour of each machine's panel
INK = [(246, 248, 250), (242, 234, 214)]
SOFT = [(206, 214, 226), (192, 180, 156)]
RULE = [(226, 232, 240), (226, 150, 44)]
TITLE = [(24, 30, 40), (246, 170, 62)]
FONTS = {}


def font(size, kind="semi"):
    key = (size, kind)
    if key not in FONTS:
        name = {"semi": "BarlowSemiCondensed-SemiBold.ttf", "medium": "BarlowSemiCondensed-Medium.ttf",
                "black": "TitilliumWeb-Black.ttf"}[kind]
        FONTS[key] = ImageFont.truetype(os.path.join(HERE, "fonts", name), int(round(size * S)))
    return FONTS[key]


class Sheet:
    def __init__(self, col):
        self.im = Image.new("RGB", (G.W * S, G.H * S), col)
        self.d = ImageDraw.Draw(self.im)

    def width(self, s, size, kind="semi", track=0.0):
        return sum(font(size, kind).getlength(c) for c in s) / S + track * (len(s) - 1)

    def text(self, x, y, s, size, fill, anchor="m", kind="semi", track=0.0, most=None, least=17):
        if most:
            while self.width(s, size, kind, track) > most and size > least:
                size -= 0.5
                track = max(0.0, track - 0.2)
        f = font(size, kind)
        w = self.width(s, size, kind, track)
        cx = x - w / 2.0 if anchor == "m" else x - w if anchor == "r" else x
        for c in s:
            self.d.text((cx * S, y * S), c, font=f, fill=fill, anchor="lm")
            cx += f.getlength(c) / S + track
        return w

    def line(self, pts, col, w=1.5):
        self.d.line([v * S for v in pts], fill=col, width=max(1, int(round(w * S))), joint="curve")

    def box(self, b, fill=None, outline=None, r=6, w=1.5):
        self.d.rounded_rectangle([v * S for v in b], r * S, fill=fill, outline=outline, width=max(1, int(round(w * S))))

    def arrow(self, x, y, col):
        self.d.polygon([(x * S, (y - 6) * S), ((x + 9) * S, y * S), (x * S, (y + 6) * S)], fill=col)

    def save(self, name):
        self.im.save(os.path.join(OUT, name))


def header(sh, page, m):
    ink = INK[m]
    gc_mark.stamp(sh.im, 46 * S, int((31 - 100 / gc_mark.ASPECT / 2) * S), 100 * S, ink)
    sh.d = ImageDraw.Draw(sh.im)
    x = 162 + sh.text(162, 30, "SLIDERZ", 32, ink, "l", "black", 3.0) + 16
    sh.line((x, 17, x, 45), SOFT[m], 1.5)
    sh.text(x + 16, 31, G.SUBTITLE[page], 21, SOFT[m], "l", "medium", 1.0)
    sh.text(1004, 31, "MACHINE", 18, SOFT[m], "r", "semi", 1.5)
    sh.line((34, 61, G.W - 34, 61), RULE[m], 1.6)


def frame(sh, b, title, m):
    """A section frame with its name set into the top edge."""
    x0, y0, x1, y1 = b
    sh.box(b, outline=RULE[m], r=4 if m == 0 else 12, w=1.6 if m == 0 else 2.0)
    if not title:
        return
    w = sh.width(title, 19, "semi", 1.6) + 20
    c = (x0 + x1) / 2.0
    if m == 0:
        sh.box((c - w / 2.0, y0 - 1, c + w / 2.0, y0 + 22), fill=RULE[0], r=2)
    else:
        sh.box((c - w / 2.0, y0 - 2, c + w / 2.0, y0 + 22), fill=PANEL[1], r=2)
    sh.text(c, y0 + 11, title, 19, TITLE[m], "m", "semi", 1.6)


def ticks(sh, cx, pid, m):
    p = panel.params[panel.ID[pid]]
    top = G.TRACK_Y + G.THUMB[1] / 2.0
    bot = G.TRACK_Y + G.TRACK_H - G.THUMB[1] / 2.0
    for t in range(11):
        y = top + (bot - top) * t / 10.0
        major = t in (0, 10) or (t == 5 and p[3] < 0)
        long = 8 if major else 4
        for s in (-1, 1):
            sh.line((cx + s * 21, y, cx + s * (21 + long), y), INK[m] if major else SOFT[m], 1.6 if major else 1.2)


def legend(sh, cx, text, m):
    """A printed flow box where this machine has no fader."""
    top, low = text.split(" ", 1) if " " in text else (text, "")
    sh.box((cx - 31, 190, cx + 31, 262), outline=RULE[m], r=4)
    sh.text(cx, 213 if low else 226, top, 18, TITLE[m] if m else INK[m])
    if low:
        sh.text(cx, 238, low, 18, INK[m])
    sh.line((cx, 148, cx, 180), RULE[m])
    sh.line((cx, 272, cx, 340), RULE[m])
    sh.arrow(cx - 4, 345, RULE[m])


def column(sh, c, cl, m):
    x = G.COL_X[c]
    title, note = cl["title"][m], cl["note"][m]
    frame(sh, (x, G.TOP, x + G.COL_W, G.BOTTOM), title, m)
    any_fader = False
    for k, pid in enumerate(cl["faders"]):
        x0, _, x1, _ = G.fader_box(c, k)
        cx = (x0 + x1) / 2.0
        if not G.shown(pid, m):
            continue
        any_fader = True
        sh.text(cx, G.NAME_Y, G.FADER[pid][0], 17.5, INK[m], most=G.SLOT - 9)
        ticks(sh, cx, pid, m)
    if note:
        if not any_fader:
            sh.text(x + G.COL_W / 2.0, 250, note, 21, SOFT[m])
        else:
            gap = [k for k, pid in enumerate(cl["faders"]) if not G.shown(pid, m)]
            x0, _, x1, _ = G.fader_box(c, gap[0])
            legend(sh, (x0 + x1) / 2.0, note, m)


def switch_print(sh, c, cl, m, lit, big_keys):
    for pid, opt, text, b in G.switch_boxes(c, cl["switches"][m], big_keys):
        if opt is None:
            if text:
                sh.text(b[0] + 2, (b[1] + b[3]) / 2.0, text, 18, INK[m], "l", "semi", 0.4)
        elif m == 1:                                # SMALL: the position's name above its slide
            sh.text((b[0] + b[2]) / 2.0, b[1] + 11, text, 18, TITLE[1] if lit else SOFT[1], most=b[2] - b[0] - 2)


def patch_page(sh, m):
    if m == 1:
        frame(sh, (34, 90, G.W - 34, 600), "PATCH BAY", m)
        sh.text(640, 260, "THIS MACHINE HAS NO PATCH BAY", 34, TITLE[1], "m", "black")
        sh.text(640, 320, "Its wiring is set by the switches on OSC, FILTER and MOD.", 24, INK[1])
        sh.text(640, 366, "Touch BIG at the top to patch.", 24, SOFT[1])
        return
    sh.text(36, 77, "TOUCH A SOURCE, THEN A DESTINATION.  THE SAME PAIR AGAIN UNPLUGS IT.", 18, INK[0], "l", "semi", 0.8)
    sh.box((34, 90, G.W - 34, 178), outline=RULE[0], r=4)
    for k in range(G.SRC_N):
        cx = G.src_cx(k)
        top, low = ("UN", "PLUG") if k == 0 else panel.SRC_PRINT[k - 1]
        if low:
            sh.text(cx, 103, top, 17, INK[0])
            sh.text(cx, 121, low, 17, SOFT[0])
        else:
            sh.text(cx, 112, top, 17, INK[0], most=46)
    for j, d in enumerate(panel.DESTS):
        cx = G.dst_cx(j)
        top, low = d[2].rsplit(" ", 1) if " " in d[2] else (d[2], "")
        sh.text(cx, G.DST_Y + 30, top, 17, INK[0])
        sh.text(cx, G.DST_Y + 48, low, 17, SOFT[0])
    # the destination groups, as on a real jack field: a thin box round each family
    for a, b, name in ((0, 3, "PITCH AND WIDTH"), (4, 5, "RING"), (6, 9, "FILTER"), (10, 11, "AMP"), (12, 14, "S&H, LAG, SW")):
        x0, x1 = G.dst_cx(a) - 23, G.dst_cx(b) + 23
        sh.box((x0, G.DST_Y - 24, x1, G.DST_Y + 62), outline=RULE[0], r=4, w=1.2)
        sh.text((x0 + x1) / 2.0, G.DST_Y + 76, name, 17, SOFT[0], most=x1 - x0 + 12)
    for j, name in enumerate([d[2] for d in panel.DESTS] + ["FROM"]):
        x0, y0, x1, y1 = G.val_box(j)
        sh.text((x0 + x1) / 2.0, y0 - 11, name, 17, INK[0] if name == "FROM" else SOFT[0])
    for c in range(4):
        x = G.COL_X[c]
        sh.box((x, G.VAL_Y - 30, x + G.COL_W, G.BOTTOM), outline=RULE[0], r=4, w=1.2)


def page_print(page, m, lit):
    sh = Sheet(PANEL[m])
    header(sh, page, m)
    if page == 4:
        patch_page(sh, m)
    else:
        for c, cl in enumerate(G.COLS[page]):
            column(sh, c, cl, m)
            switch_print(sh, c, cl, m, lit, G.tall(page, m))
    sh.save("print_%d_%s_%s.png" % (page, MN[m], "lit" if lit else "rest"))


def key_list(page, m):
    """[(name, box, text)] of the keycaps on a page: the machine keys, and on BIG every switch position."""
    out = [("machine%d" % k, b, t) for k, (b, t) in enumerate(zip(G.MACHINE_KEYS, ("BIG", "SMALL")))]
    if m == 0 and page != 4:
        for c, cl in enumerate(G.COLS[page]):
            out += [("%s%d" % (pid, opt), b, t) for pid, opt, t, b in G.switch_boxes(c, cl["switches"][0], G.tall(page, m)) if opt is not None]
    return out


def key_sheet(page, m, lit):
    sh = Sheet((90, 94, 100))
    cap, ink = ((226, 222, 208), (24, 26, 30)) if lit else (((64, 70, 80), (246, 248, 250)) if m == 0 else ((48, 45, 42), (242, 234, 214)))
    for _, b, text in key_list(page, m):
        sh.box(b, fill=cap, r=0)
        f = G.key_face(b)
        sh.text((f[0] + f[2]) / 2.0, (f[1] + f[3]) / 2.0 + 6, text, 21, ink, most=f[2] - f[0] - 4)
    sh.save("keys_%d_%s_%s.png" % (page, MN[m], "lit" if lit else "rest"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for page in range(len(G.PAGES)):
        for m in (0, 1):
            for lit in (False, True):
                page_print(page, m, lit)
                key_sheet(page, m, lit)
    print("painted")
