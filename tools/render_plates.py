"""render_plates.py - Sliderz's two machines as 3D models, baked in Blender (Cycles).

    python tools/panel_paint.py
    blender -b -P tools/render_plates.py -- --all [--draft]           every plate, cap and cord
    blender -b -P tools/render_plates.py -- --page 0 [--draft]        one page, both machines
    blender -b -P tools/render_plates.py -- --caps | --cords

Plates are baked with every key at rest and with every key chosen; make_skin.py cuts both pictures of a key from the two.
Helpers copied from our own Bladez and Twentyz bakes.
"""
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import panel_geom as G  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "--draft" in ARGS
OUT = TOOLS / "chassis"
T = math.radians(G.TILT)
ST, CT = math.sin(T), math.cos(T)
Z = G.PANEL_Z
MN = ("big", "small")
PANEL_COL = [(86, 98, 116), (25, 24, 23)]
CAPS = {"black": (34, 34, 36), "blue": (66, 118, 176), "green": (78, 142, 92), "orange": (222, 134, 44),
        "red": (184, 62, 48), "white": (226, 222, 208), "grey": (132, 134, 134)}
CORD = [(200, 44, 36), (232, 118, 34), (236, 190, 40), (70, 160, 80), (48, 128, 200), (222, 218, 204)]    # by length


def wx(px):
    return (px - G.W / 2.0) / G.PPU


def wy(py, z):
    return ((G.H / 2.0 - py) / G.PPU - z * ST) / CT


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48 if DRAFT else 160
    scene.cycles.use_denoising = True
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            if any(dev.type == backend for dev in prefs.devices):
                for dev in prefs.devices:
                    dev.use = dev.type == backend
                scene.cycles.device = "GPU"
                break
        except (TypeError, RuntimeError):
            continue
    scene.render.resolution_x, scene.render.resolution_y = G.W, G.H
    scene.render.resolution_percentage = 100
    scene.render.image_settings.color_mode = "RGB"
    scene.world = bpy.data.worlds.new("Studio")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.19, 0.17, 0.15, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.40
    return scene


def material(name, color, metal=0.0, rough=0.4, coat=0.0, spec=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.12
    if spec is not None:
        p.inputs["Specular IOR Level"].default_value = spec
    return m


def grain(m, scale, strength):
    nt = m.node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.01
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


def projected(m, picture, x0, y0, w, h, z, top_only=None, emit=0.0):
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (G.PPU / w, G.PPU * CT / h, 1)
    mp.inputs["Location"].default_value = ((G.W / 2.0 - x0) / w, 1.0 - (G.H / 2.0 - y0) / h + z * ST * G.PPU / h, 0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(OUT / picture))
    tex.extension = "EXTEND"
    tex.interpolation = "Cubic"
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    out = tex.outputs["Color"]
    if top_only is not None:
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        top = nt.nodes.new("ShaderNodeMapRange")
        top.inputs["From Min"].default_value, top.inputs["From Max"].default_value = 0.55, 0.90
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["A"].default_value = (*top_only, 1)
        nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["Z"], top.inputs["Value"])
        nt.links.new(top.outputs["Result"], mix.inputs["Factor"])
        nt.links.new(out, mix.inputs["B"])
        out = mix.outputs["Result"]
    nt.links.new(out, bsdf.inputs["Base Color"])
    if emit:
        nt.links.new(out, bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


def walnut():
    """Oiled red-brown wood: the Strataz walnut with a warmer stain."""
    m = material("Walnut", (0.10, 0.06, 0.035), 0.0, 0.70, 0.0, 0.08)
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (5.2, 0.30, 5.0)
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    wave.inputs["Scale"].default_value = 1.7
    wave.inputs["Distortion"].default_value = 5.5
    wave.inputs["Detail"].default_value = 4.5
    wave.inputs["Detail Scale"].default_value = 1.4
    fine = nt.nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 28.0
    fine.inputs["Detail"].default_value = 6.0
    add = nt.nodes.new("ShaderNodeMath")
    add.operation = "MULTIPLY_ADD"
    add.inputs[1].default_value = 0.35
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = 0.16, (*srgb((46, 20, 13)), 1)
    e[1].position, e[1].color = 0.94, (*srgb((152, 78, 46)), 1)
    mid = ramp.color_ramp.elements.new(0.54)
    mid.color = (*srgb((98, 46, 27)), 1)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.06
    bump.inputs["Distance"].default_value = 0.01
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], fine.inputs["Vector"])
    nt.links.new(fine.outputs["Fac"], add.inputs[0])
    nt.links.new(wave.outputs["Fac"], add.inputs[2])
    nt.links.new(add.outputs["Value"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(fine.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def finish(o, name, mat, bevel=0.0, segments=4):
    o.name = name
    o.data.materials.append(mat)
    if bevel:
        mod = o.modifiers.new("Rolled edge", "BEVEL")
        mod.width, mod.segments = bevel, segments
        normal = o.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    return o


def box(name, loc, dims, mat, bevel=0.03, segments=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, mat, bevel, segments)


def slab(name, x0, y0, x1, y1, z1, h, mat, bevel=0.03, segments=4):
    ya, yb = wy(y0, z1), wy(y1, z1)
    return box(name, (wx((x0 + x1) / 2.0), (ya + yb) / 2.0, z1 - h / 2.0),
               ((x1 - x0) / G.PPU, ya - yb, h), mat, bevel, segments)


def lathe(scene, name, x, y, z0, profile, mat, flutes=0, depth=0.0, seg=200):
    bm = bmesh.new()
    loops = []
    for zf, rf, kw in profile:
        loop = []
        for i in range(seg):
            a = i * math.tau / seg
            g = (0.5 - 0.5 * math.cos(flutes * a)) ** 1.6 if flutes else 0.0
            r = rf * (1.0 - depth * kw * g)
            loop.append(bm.verts.new((r * math.cos(a), r * math.sin(a), zf)))
        loops.append(loop)
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    bm.faces.new(loops[-1])
    bm.faces.new(list(reversed(loops[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = len(f.vertices) == 4
    o = bpy.data.objects.new(name, me)
    o.location = (x, y, z0)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def area(name, loc, power, color, size, height, aim=(0, 0, 0.3)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    o = bpy.context.object
    o.name = name
    o.rotation_euler = (Vector(aim) - o.location).to_track_quat("-Z", "Y").to_euler()
    o.data.energy, o.data.color = power, color
    o.data.shape = "RECTANGLE"
    o.data.size, o.data.size_y = size, height


def studio(scene, wide):
    area("Key softbox", (-8, 6, 15), 900, (1.0, 0.97, 0.93), 9, 6)
    area("Front fill", (2, -12, 9), 330, (1.0, 0.99, 0.97), 14, 4)
    area("Right edge", (12, 2, 7), 260, (0.90, 0.95, 1.0), 4, 8)
    area("Back strip", (0, 10, 7), 280, (1.0, 0.96, 0.88), 13, 1.2)
    bpy.ops.object.camera_add(location=(0, -ST * 40, CT * 40), rotation=(T, 0, 0))
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = wide / G.PPU
    cam.data.clip_end = 500
    scene.camera = cam


def glow(m, color, strength):
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Emission Color"].default_value = (*color, 1)
    p.inputs["Emission Strength"].default_value = strength
    return m


def frame(q, w, z, h, mat, bevel):
    x0, y0, x1, y1 = q
    for a in ((x0 - w, y0 - w, x1 + w, y0), (x0 - w, y1, x1 + w, y1 + w), (x0 - w, y0 - w, x0, y1 + w), (x1, y0 - w, x1 + w, y1 + w)):
        slab("Rim", *a, z, h, mat, bevel, 3)


def screw(scene, px, py, z, steel, slot, r=0.075):
    x, y = wx(px), wy(py, z)
    lathe(scene, "Screw", x, y, z, [(0, r, 0), (.02, r, 0), (.035, .8 * r, 0), (.042, .5 * r, 0), (.042, .01, 0)], steel, seg=48)
    for q in ((1.3 * r, .24 * r, .02), (.24 * r, 1.3 * r, .02)):
        box("Cross", (x, y, z + .042), q, slot, 0)


def jack(scene, px, py, nickel, slot):
    x, y = wx(px), wy(py, Z)
    lathe(scene, "Jack nut", x, y, Z, [(0, .175, 1), (.045, .175, 1), (.06, .158, 0), (.062, .128, 0)], nickel, flutes=12, depth=.06, seg=192)
    lathe(scene, "Jack collar", x, y, Z, [(.05, .128, 0), (.085, .122, 0), (.09, .11, 0), (.082, .086, 0), (.07, .082, 0)], nickel, seg=96)
    lathe(scene, "Jack bore", x, y, Z, [(.05, .085, 0), (.084, .085, 0), (.084, .01, 0)], slot, seg=48)


def plug(scene, px, py, mat, steel):
    x, y = wx(px), wy(py, Z)
    lathe(scene, "Plug sleeve", x, y, Z, [(.06, .095, 0), (.13, .095, 0)], steel, seg=64)
    lathe(scene, "Plug body", x, y, Z, [(.11, .13, 0), (.13, .143, 1), (.30, .136, 1), (.35, .112, 0), (.365, .066, 0),
                                        (.368, .01, 0)], mat, flutes=18, depth=.05, seg=180)


def keys_on(page, m):
    """The keycaps of a plate: the header's machine keys and, on BIG, every switch position."""
    out = list(G.MACHINE_KEYS)
    if m == 0 and page != 4:
        for c, cl in enumerate(G.COLS[page]):
            out += [b for pid, opt, t, b in G.switch_boxes(c, cl["switches"][0], G.tall(page, m)) if opt is not None]
    return out


def render_page(page, m, lit):
    scene = setup_scene()
    scene.cycles.samples = 24 if DRAFT else 128
    state = "lit" if lit else "rest"
    base_col = srgb(PANEL_COL[m])
    slot = material("Slot", (0.002, 0.002, 0.002), 0.0, 0.8, 0.0, 0.05)
    rim = material("Rim", (0.010, 0.010, 0.011), 0.0, 0.30, 0.3)
    glass = material("Readout glass", (0.004, 0.005, 0.006), 0.0, 0.42, 0.0, 0.10)
    steel = material("Steel", (0.58, 0.58, 0.56), 1.0, 0.32)
    alu = grain(material("Brushed aluminium", (0.46, 0.47, 0.48), 1.0, 0.42), 340.0, 0.10)
    base = material("Chassis", (0.008, 0.008, 0.009), 0.0, 0.6)
    slab("Chassis", -120, -120, G.W + 120, G.H + 160, 0.10, 0.4, base, 0)
    face = grain(projected(material("Panel", base_col, 0.55 if m == 0 else 0.0, 0.52 if m == 0 else 0.60, 0.0, 0.20),
                           "print_%d_%s_%s.png" % (page, MN[m], state), 0, 0, G.W, G.H, Z, top_only=base_col), 300.0, 0.05)
    slab("Panel", G.CHEEK - 2, -60, G.W - G.CHEEK + 2, G.H + 90, Z, 0.30, face, 0.02, 3)
    if m == 0:                                   # a metal frame all round
        slab("Rail L", -80, -90, G.CHEEK, G.H + 140, Z + 0.16, 0.6, alu, 0.05, 5)
        slab("Rail R", G.W - G.CHEEK, -90, G.W + 80, G.H + 140, Z + 0.16, 0.6, alu, 0.05, 5)
        slab("Rail T", G.CHEEK - 1, -60, G.W - G.CHEEK + 1, 5, Z + 0.11, 0.4, alu, 0.03, 4)
        slab("Rail B", G.CHEEK - 1, G.H - 6, G.W - G.CHEEK + 1, G.H + 60, Z + 0.11, 0.4, alu, 0.03, 4)
    else:                                        # wooden end cheeks
        wood = walnut()
        slab("Cheek L", -80, -90, G.CHEEK, G.H + 140, Z + 0.34, 0.9, wood, 0.06, 8)
        slab("Cheek R", G.W - G.CHEEK, -90, G.W + 80, G.H + 140, Z + 0.34, 0.9, wood, 0.06, 8)
    for sx in (11, G.W - 11):
        for sy in (22, G.H - 24):
            screw(scene, sx, sy, Z + (0.16 if m == 0 else 0.34), steel, slot)

    if page != 4:
        for c, cl in enumerate(G.COLS[page]):
            for k, pid in enumerate(cl["faders"]):
                if not G.shown(pid, m):
                    continue
                x0, _, x1, _ = G.fader_box(c, k)
                cx = (x0 + x1) / 2.0
                q = (cx - 4.5, G.TRACK_Y + 8, cx + 4.5, G.TRACK_Y + G.TRACK_H - 8)
                slab("Track", *q, Z + 0.004, 0.02, slot, 0)
                frame(q, 2.8, Z + 0.030, 0.05, rim, 0.010)
                win = G.win_box(c, k)
                slab("Glass", *win, Z + 0.008, 0.02, glass, 0)
                frame(win, 2.0, Z + 0.040, 0.06, rim, 0.012)
    else:
        if m == 0:
            for k in range(G.SRC_N):
                jack(scene, G.src_cx(k), G.SRC_Y, steel, slot)
            for j in range(len(G.DST_COL)):
                jack(scene, G.dst_cx(j), G.DST_Y, steel, slot)
            for j in range(len(G.CORD_IDS)):
                win = G.val_box(j)
                slab("Glass", *win, Z + 0.008, 0.02, glass, 0)
                frame(win, 2.0, Z + 0.040, 0.06, rim, 0.012)

    top = Z + (0.095 if lit else 0.150)
    cap_col = (0.5, 0.5, 0.5)
    sheet = projected(material("Key", cap_col, 0.0, 0.55, 0.0, 0.22), "keys_%d_%s_%s.png" % (page, MN[m], state),
                      0, 0, G.W, G.H, top, emit=0.20 if lit else 0.0)
    lamp = material("Lamp", (0.10, 0.012, 0.008), 0.0, 0.28, 0.4)
    if lit:
        glow(lamp, (1.0, 0.16, 0.05) if m == 0 else (1.0, 0.50, 0.06), 5.0)
    for b in keys_on(page, m):
        f = G.key_face(b)
        slab("Key well", f[0] - 2.4, f[1] - 2.4, f[2] + 2.4, f[3] + 2.4, Z + 0.006, 0.02, slot, 0)
        slab("Key", *f, top, 0.17, sheet, 0.028, 5)
        c = (f[0] + f[2]) / 2.0
        slab("Lamp", c - 10, f[1] + 5, c + 10, f[1] + 10, top + 0.012, 0.03, lamp, 0.010, 3)
    if m == 1 and page != 4:                     # slide switches: a slot under each position, the slider in the chosen one
        knob = material("Slider knob", srgb((228, 222, 204)), 0.0, 0.40, 0.2)
        ridge = material("Knob ridge", srgb((150, 144, 128)), 0.0, 0.50)
        for c, cl in enumerate(G.COLS[page]):
            for pid, opt, t, b in G.switch_boxes(c, cl["switches"][1]):
                if opt is None:
                    continue
                q = (b[0] + 4, b[1] + 25, b[2] - 4, b[3] - 4)
                slab("Switch slot", *q, Z + 0.006, 0.02, slot, 0)
                frame(q, 2.6, Z + 0.035, 0.05, steel, 0.010)
                if lit:
                    mid = (q[0] + q[2]) / 2.0
                    half = min(17.0, (q[2] - q[0]) / 2.0 - 2)
                    slab("Slider", mid - half, q[1] + 1.5, mid + half, q[3] - 1.5, Z + 0.17, 0.16, knob, 0.030, 4)
                    for d in (-7, 0, 7):
                        slab("Ridge", mid + d - 1.2, q[1] + 4, mid + d + 1.2, q[3] - 4, Z + 0.185, 0.02, ridge, 0.006, 2)

    studio(scene, G.W)
    scene.render.filepath = str(OUT / ("plate_%d_%s_%s.png" % (page, MN[m], state)))
    bpy.ops.render.render(write_still=True)


def render_cap(colour, rgb):
    scene = setup_scene()
    scene.cycles.samples = 48 if DRAFT else 256
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_x, scene.render.resolution_y = G.THUMB
    mat = material("Cap", srgb(rgb), 0.0, 0.40, 0.12, 0.32)
    index = material("Index", srgb((24, 23, 21) if sum(rgb) > 330 else (244, 240, 226)), 0.0, 0.5)
    high = 0.215
    py = G.H / 2.0 + high * 0.75 * ST * G.PPU                 # so the index line, not the foot, is at the picture's centre
    x, y = 0.0, wy(py, Z)
    w, d = G.CAP[0] / G.PPU / 2.0, G.CAP[1] / G.PPU / CT / 2.0
    prof = [(-d, 0.0), (-0.97 * d, 0.62 * high), (-0.80 * d, 0.97 * high), (-0.62 * d, high), (-0.34 * d, 0.80 * high), (0.0, 0.73 * high),
            (0.34 * d, 0.80 * high), (0.62 * d, high), (0.80 * d, 0.97 * high), (0.97 * d, 0.62 * high), (d, 0.0)]
    bm = bmesh.new()
    rings = [[bm.verts.new((sx * w * (1.0 - 0.10 * z / high), yy, z)) for yy, z in prof] for sx in (-1, 1)]
    for i in range(len(prof) - 1):
        bm.faces.new((rings[0][i], rings[0][i + 1], rings[1][i + 1], rings[1][i]))
    bm.faces.new(rings[1])
    bm.faces.new(list(reversed(rings[0])))
    bm.normal_update()
    me = bpy.data.meshes.new("Cap")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("Cap", me)
    o.location = (x, y, Z)
    scene.collection.objects.link(o)
    finish(o, "Cap", mat, 0.012, 3)
    box("Index", (x, y, Z + 0.735 * high), (1.84 * w, 0.032, 0.012), index, 0)
    floor = slab("Catcher", 0, 0, G.W, G.H, Z, 0.05, material("Floor", srgb((60, 66, 76)), 0.0, 0.7), 0)
    floor.is_shadow_catcher = True
    studio(scene, G.THUMB[0])
    scene.render.filepath = str(OUT / ("cap_%s.png" % colour))
    bpy.ops.render.render(write_still=True)


def cord_box(steps):
    """The crop (x0, y0, x1, y1), all even, and the jacks' x, for a cord whose jacks are `steps` columns apart, drawn
    about the middle of the page. make_skin.py places the picture by the same numbers."""
    d = steps * G.PITCH
    ax, bx = G.W // 2 - d // 2, G.W // 2 - d // 2 + d
    pad = 44 if abs(steps) < 2 else 24
    return (min(ax, bx) - pad, G.SRC_Y - 20, max(ax, bx) + pad, G.DST_Y + 46), ax, bx


def render_cords():
    """cord_<steps>.png at half size, clear: plug in the upper jack, a hanging cord, plug in the lower jack."""
    scene = setup_scene()
    scene.cycles.samples = 16 if DRAFT else 64
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.film_transparent = True
    r = scene.render
    r.resolution_percentage = 50
    r.use_border = r.use_crop_to_border = True
    catcher = slab("Catcher", 0, 0, G.W, G.H, Z, 0.1, material("Catcher", (.02, .02, .02)), 0)
    catcher.is_shadow_catcher = True
    steel = material("Nickel", (0.56, 0.55, 0.53), 1.0, 0.38)
    mats = [material("Cord %d" % i, srgb(c), 0.0, 0.42, 0.15, 0.35) for i, c in enumerate(CORD)]
    studio(scene, G.W)
    keep = set(scene.objects)
    need = sorted({dc - k for dc in G.DST_COL for k in range(1, G.SRC_N)})
    for steps in need:
        for o in [o for o in scene.objects if o not in keep]:
            bpy.data.objects.remove(o)
        (x0, y0, x1, y1), ax, bx = cord_box(steps)
        r.border_min_x, r.border_max_x = x0 / G.W, x1 / G.W
        r.border_min_y, r.border_max_y = 1 - y1 / G.H, 1 - y0 / G.H
        mat = mats[min(abs(steps) // 4, len(mats) - 1)]
        plug(scene, ax, G.SRC_Y, mat, steel)
        plug(scene, bx, G.DST_Y, mat, steel)
        a, b = Vector((wx(ax), wy(G.SRC_Y, Z), Z + .34)), Vector((wx(bx), wy(G.DST_Y, Z), Z + .34))
        side = 1.0 if bx >= ax else -1.0
        wide = abs(b.x - a.x)
        low_y = G.DST_Y - 16 + (abs(steps) * 7) % 17                        # each length hangs a little differently
        mid_x = a.x + (b.x - a.x) * 0.55 if wide > 0.6 else a.x + 0.34     # jacks one above the other: a loop to the side
        mid = Vector((mid_x, wy(low_y, Z), Z + .10))
        cu = bpy.data.curves.new("Cord", "CURVE")
        cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = "3D", .040, 6, 48
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(2)
        along = Vector((side * max(0.16, wide * 0.24), 0, 0))
        for p, co, d in zip(sp.bezier_points, (a, mid, b),
                            (Vector((side * min(0.25, wide * 0.12), -0.95, .14)), along,
                             Vector((side * min(0.20, wide * 0.10) if wide > 0.6 else -0.30, 0.26, -.02)))):
            p.co, p.handle_left, p.handle_right = co, co - d, co + d
        o = bpy.data.objects.new("Cord", cu)
        o.data.materials.append(mat)
        scene.collection.objects.link(o)
        r.filepath = str(OUT / ("cord_%d.png" % steps))
        bpy.ops.render.render(write_still=True)


if "--caps" in ARGS or "--all" in ARGS:
    for c, rgb in CAPS.items():
        render_cap(c, rgb)
for p in (range(len(G.PAGES)) if "--all" in ARGS else [int(b) for a, b in zip(ARGS, ARGS[1:]) if a == "--page"]):
    for m in (0, 1):
        for state in (False, True):
            render_page(p, m, state)
if "--cords" in ARGS or "--all" in ARGS:
    render_cords()
