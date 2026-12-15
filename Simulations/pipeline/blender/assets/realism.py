"""Realism helpers for the SurgiFlow simulation builders: baked PBR tissue textures, cloth-simulated drapes, lofted parts.

Tissue looks are procedural node graphs evaluated in object space (mm) and baked with Cycles to JPEG textures, because
glTF carries images, not Blender node graphs. All colours and surface patterns are visual choices, not measured values.
"""
from __future__ import annotations

import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

import sim_common as sc

TEX_DIR = os.path.join(sc.HERE, "textures")
CLOTH = 0.01  # cloth solver scale, Blender units per mm: real size (0.001) is too small for a stable simulation


def cycles(samples=16):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = samples
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue  # backend not in this build
        prefs.get_devices()
        for d in prefs.devices:
            d.use = d.type == kind
        if any(d.use for d in prefs.devices):
            scene.cycles.device = "GPU"
            return
    scene.cycles.device = "CPU"


# ---------------------------------------------------------------- node graph shorthand
class Nodes:
    """Tiny wrapper so a tissue look reads as a formula. Sockets and plain values are interchangeable as inputs."""

    def __init__(self, mat):
        self.t = mat.node_tree
        co = self.t.nodes.new("ShaderNodeTexCoord").outputs["Object"]
        self.pos = self.vec("SCALE", co, scale=1000.0)  # metres -> mm

    def set(self, socket, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, socket)
        else:
            socket.default_value = v

    def vec(self, op, a, b=None, scale=None):
        n = self.t.nodes.new("ShaderNodeVectorMath")
        n.operation = op
        self.set(n.inputs[0], a)
        if b is not None:
            self.set(n.inputs[1], b)
        if scale is not None:
            n.inputs["Scale"].default_value = scale
        return n.outputs[0]

    def warped(self, scale, amount):
        n = self.t.nodes.new("ShaderNodeTexNoise")
        self.set(n.inputs["Vector"], self.pos)
        n.inputs["Scale"].default_value = scale
        return self.vec("ADD", self.pos, self.vec("SCALE", n.outputs["Color"], scale=amount))

    def math(self, op, a, b=0.0):
        n = self.t.nodes.new("ShaderNodeMath")
        n.operation = op
        self.set(n.inputs[0], a)
        self.set(n.inputs[1], b)
        return n.outputs[0]

    def add(self, *v):
        out = v[0]
        for x in v[1:]:
            out = self.math("ADD", out, x)
        return out

    def mul(self, a, b):
        return self.math("MULTIPLY", a, b)

    def noise(self, scale, detail=3.0, at=None):
        n = self.t.nodes.new("ShaderNodeTexNoise")
        self.set(n.inputs["Vector"], at or self.pos)
        n.inputs["Scale"].default_value, n.inputs["Detail"].default_value = scale, detail
        return n.outputs[0]

    def voronoi(self, scale, feature="F1", at=None):
        n = self.t.nodes.new("ShaderNodeTexVoronoi")
        n.feature = feature
        self.set(n.inputs["Vector"], at or self.pos)
        n.inputs["Scale"].default_value = scale
        return n.outputs["Distance"]

    def ramp(self, v, lo, hi):
        """Smoothstep 0..1 from lo to hi (lo > hi gives a falling ramp)."""
        n = self.t.nodes.new("ShaderNodeMapRange")
        n.interpolation_type = "SMOOTHSTEP"
        self.set(n.inputs["Value"], v)
        a, b, c, d = (lo, hi, 0.0, 1.0) if lo < hi else (hi, lo, 1.0, 0.0)
        for k, x in (("From Min", a), ("From Max", b), ("To Min", c), ("To Max", d)):
            n.inputs[k].default_value = x
        return n.outputs["Result"]

    def mix(self, fac, a, b):
        """a, b: sRGB triples or colour sockets."""
        n = self.t.nodes.new("ShaderNodeMix")
        n.data_type = "RGBA"
        self.set(n.inputs[0], fac)
        for s, v in ((n.inputs[6], a), (n.inputs[7], b)):
            self.set(s, (*[sc.srgb_to_linear(c) for c in v], 1.0) if isinstance(v, tuple) else v)
        return n.outputs[2]

    def vec_x(self):
        n = self.t.nodes.new("ShaderNodeSeparateXYZ")
        self.set(n.inputs[0], self.pos)
        return n.outputs["X"]

    def axis(self, k):
        n = self.t.nodes.new("ShaderNodeSeparateXYZ")
        self.set(n.inputs[0], self.pos)
        return n.outputs[k]

    def attr(self, name):
        n = self.t.nodes.new("ShaderNodeAttribute")
        n.attribute_name = name
        return n.outputs["Fac"]


# ---------------------------------------------------------------- baking
def set_mask(o, name, fn):
    """Per-vertex float attribute from fn(x, y, z) in mm; read in a look with n.attr(name)."""
    a = o.data.attributes.new(name, "FLOAT", "POINT")
    for i, v in enumerate(o.data.vertices):
        a.data[i].value = fn(*(v.co / sc.MM))


def _select(o):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)


def smart_uv(o):
    _select(o)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")


def _save(name, rgb, px, colour):
    """Write rgb (n, 3) exactly as given (already sRGB encoded for colour maps) and return the image loaded from disk."""
    os.makedirs(TEX_DIR, exist_ok=True)
    path = os.path.join(TEX_DIR, name + ".jpg")
    space = "sRGB" if colour else "Non-Color"
    img = bpy.data.images.new(name, px, px)
    img.colorspace_settings.name = space
    rgba = np.ones((px * px, 4), np.float32)
    rgba[:, :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(rgba.ravel())
    img.file_format, img.filepath_raw = "JPEG", path
    img.save(quality=90)
    bpy.data.images.remove(img)
    img = bpy.data.images.load(path)
    img.name, img.colorspace_settings.name = name, space
    img.filepath_raw = f"//textures/{name}.jpg"  # relative to the .blend: no user name in committed files
    return img


def planar_uv(o, tile=20.0):
    """UVs from x, y in mm for tileable fabric."""
    uv = o.data.uv_layers.new(name="UVMap")
    for lp in o.data.loops:
        co = o.data.vertices[lp.vertex_index].co / sc.MM
        uv.data[lp.index].uv = (co.x / tile, co.y / tile)


def bake_look(o, name, look, px=2048, ao=0.0, uv=True):
    """Bake look(Nodes) -> (colour, roughness, height_mm) on o and replace its materials with one textured PBR material.
    ao: 0..1 share of self-occlusion multiplied into the colour. uv=False keeps the UVs the mesh already has."""
    if uv:
        smart_uv(o)
    scene = bpy.context.scene
    tmp = bpy.data.materials.new("bake_tmp")
    tmp.use_nodes = True
    nt = tmp.node_tree
    nt.nodes.clear()
    n = Nodes(tmp)
    colour, rough, height = look(n)
    out, emit, bsdf, bump, target = (nt.nodes.new(k) for k in (
        "ShaderNodeOutputMaterial", "ShaderNodeEmission", "ShaderNodeBsdfPrincipled", "ShaderNodeBump", "ShaderNodeTexImage"))
    bump.inputs["Distance"].default_value = sc.MM  # height sockets are in mm
    n.set(bump.inputs["Height"], height)
    nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
    nt.nodes.active = target
    o.data.materials.clear()
    o.data.materials.append(tmp)
    o.data.polygons.foreach_set("material_index", [0] * len(o.data.polygons))

    others = [x for x in scene.objects if x is not o and not x.hide_render]
    for x in others:
        x.hide_render = True  # self-occlusion only: layers can be switched off one by one in the app
    _select(o)

    def bake(kind, samples, source=None):
        img = bpy.data.images.new("bake_" + kind, px, px, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        target.image = img
        if source is None:
            nt.links.new(bsdf.outputs[0], out.inputs["Surface"])
        else:
            n.set(emit.inputs["Color"], source)
            nt.links.new(emit.outputs[0], out.inputs["Surface"])
        cycles(samples)
        bpy.ops.object.bake(type=kind, margin=12)
        data = np.empty(px * px * 4, dtype=np.float32)
        img.pixels.foreach_get(data)
        bpy.data.images.remove(img)
        return data.reshape(-1, 4)[:, :3]

    lin = bake("EMIT", 4, colour)
    if ao > 0:
        scene.world = scene.world or bpy.data.worlds.new("bake_world")
        lin = lin * (1 - ao + ao * bake("AO", 64))
    lin = np.clip(lin, 0, 1)
    srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * np.power(np.maximum(lin, 1e-6), 1 / 2.4) - 0.055)
    r = bake("EMIT", 4, rough)[:, 0]
    nrm = bake("NORMAL", 8)
    for x in others:
        x.hide_render = False

    maps = {"c": _save(f"{name}_basecolor", srgb, px, True),
            "r": _save(f"{name}_orm", np.stack([np.ones_like(r), r, np.zeros_like(r)], axis=1), px, False),
            "n": _save(f"{name}_normal", nrm, px, False)}
    o.data.materials.clear()
    o.data.materials.append(textured(f"mat_{name}", maps))
    bpy.data.materials.remove(tmp)
    for a in [a.name for a in o.data.attributes if a.name.startswith("mask_")]:
        o.data.attributes.remove(o.data.attributes[a])


def textured(name, maps, roughness=0.5):
    """Principled material the glTF exporter understands: base colour, metallic-roughness and normal images."""
    m = sc.material(name, (0.8, 0.8, 0.8), roughness=roughness)
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")

    def tex(img):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        return t.outputs["Color"]
    nt.links.new(tex(maps["c"]), bsdf.inputs["Base Color"])
    if "r" in maps:
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(tex(maps["r"]), sep.inputs[0])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex(maps["n"]), nm.inputs["Color"])
    nt.links.new(nm.outputs[0], bsdf.inputs["Normal"])
    return m


def fabric(name, rgb, px=512):
    """Tileable non-woven drape fabric: bonded-dot embossing plus crossed fibres, as a colour and a normal map."""
    rng = np.random.default_rng(7)
    u, v = np.meshgrid(np.arange(px) / px, np.arange(px) / px)
    h = np.zeros((px, px))
    for _ in range(220):  # random fibres as tileable plane waves
        fx, fy = rng.integers(-60, 61, 2)
        h += np.cos(2 * np.pi * (fx * u + fy * v) + rng.uniform(0, 2 * np.pi)) / 220 ** 0.5
    k = 16
    du, dv = (u * k) % 1 - 0.5, (v * k + 0.5 * (np.floor(u * k) % 2)) % 1 - 0.5
    dots = np.exp(-(du ** 2 + dv ** 2) / 0.03)
    height = 0.35 * h - 1.6 * dots
    gx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.55
    gy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.55
    nrm = np.stack([-gx, -gy, np.ones_like(gx)], axis=-1) / np.sqrt(gx ** 2 + gy ** 2 + 1)[..., None] * 0.5 + 0.5
    shade = np.clip(1 + 0.035 * h - 0.10 * dots, 0, 1.1)[..., None]
    m = textured(f"mat_{name}", {"c": _save(f"{name}_basecolor", (np.array(rgb) * shade).reshape(-1, 3), px, True),
                                 "n": _save(f"{name}_normal", nrm.reshape(-1, 3), px, False)}, roughness=0.85)
    m.use_backface_culling = False  # exported as doubleSided: the sheet has no thickness
    return m


# ---------------------------------------------------------------- tissue looks (lengths in mm)
def skin_look(n, vein=None, red=None, blood=None):
    """Skin: mottling, furrow network, pores, freckles; optional vertex masks for a vein, redness and dried blood."""
    warm = n.mix(n.ramp(n.noise(0.09, 4), 0.35, 0.65), (0.80, 0.60, 0.48), (0.86, 0.67, 0.55))
    c = n.mix(n.mul(n.ramp(n.noise(0.35, 5), 0.45, 0.75), 0.45), warm, (0.83, 0.52, 0.44))
    warp = n.warped(0.8, 0.6)
    furrow = n.ramp(n.voronoi(1.75, "DISTANCE_TO_EDGE", warp), 0.18, 0.0)
    fine = n.ramp(n.voronoi(3.6, "DISTANCE_TO_EDGE", warp), 0.16, 0.0)
    pore = n.ramp(n.voronoi(0.62), 0.13, 0.04)
    c = n.mix(n.mul(furrow, 0.16), c, (0.60, 0.38, 0.30))
    c = n.mix(n.mul(pore, 0.28), c, (0.55, 0.34, 0.27))
    freckle = n.mul(n.ramp(n.voronoi(0.075), 0.085, 0.03), n.ramp(n.noise(0.05, 1), 0.45, 0.6))
    c = n.mix(n.mul(freckle, 0.55), c, (0.50, 0.31, 0.22))
    if vein:
        c = n.mix(n.mul(n.attr(vein), n.add(0.08, n.mul(n.noise(0.10, 3), 0.55))), c, (0.46, 0.50, 0.50))
    rough = n.add(0.44, n.mul(n.noise(0.5, 3), 0.16))
    if red:
        c = n.mix(n.mul(n.attr(red), n.add(0.35, n.mul(n.noise(0.5, 3), 0.6))), c, (0.78, 0.27, 0.23))
    if blood:
        wet = n.ramp(n.add(n.attr(blood), n.mul(n.add(n.noise(0.55, 6), -0.5), 1.3)), 0.48, 0.58)
        c = n.mix(n.mul(wet, 0.95), c, (0.42, 0.03, 0.03))
        rough = n.add(rough, n.mul(wet, 0.12))
    h = n.add(n.mul(furrow, -0.022), n.mul(fine, -0.010), n.mul(pore, -0.035), n.mul(n.noise(0.5, 4), 0.07))
    return c, rough, h


def dermis_look(n):
    c = n.mix(n.ramp(n.noise(0.8, 5), 0.35, 0.7), (0.88, 0.62, 0.57), (0.80, 0.36, 0.33))
    c = n.mix(n.mul(n.ramp(n.voronoi(0.9), 0.20, 0.06), 0.85), c, (0.58, 0.06, 0.07))  # cut capillaries
    return c, n.add(0.26, n.mul(n.noise(1.2, 3), 0.15)), n.mul(n.noise(1.6, 5), 0.35)


def fat_look(n):
    warp = n.warped(0.4, 1.6)
    edge = n.ramp(n.voronoi(0.50, "DISTANCE_TO_EDGE", warp), 0.14, 0.0)
    c = n.mix(n.ramp(n.noise(0.2, 4), 0.3, 0.7), (0.98, 0.84, 0.47), (0.97, 0.74, 0.38))
    c = n.mix(n.mul(edge, 0.45), c, (0.86, 0.50, 0.30))
    c = n.mix(n.mul(n.ramp(n.noise(0.55, 6), 0.60, 0.68), 0.6), c, (0.70, 0.14, 0.10))
    h = n.add(n.mul(n.voronoi(0.50, "SMOOTH_F1", warp), -1.1), n.mul(n.noise(1.8, 3), 0.12))
    return c, n.add(0.28, n.mul(n.noise(0.9, 2), 0.12)), h


def muscle_look(n):
    """Fibres along x."""
    fibre = n.noise(1.0, 6, n.vec("MULTIPLY", n.pos, (0.05, 1.5, 1.5)))
    septa = n.ramp(n.voronoi(1.0, "DISTANCE_TO_EDGE", n.vec("MULTIPLY", n.pos, (0.015, 0.32, 0.32))), 0.10, 0.0)
    c = n.mix(n.ramp(fibre, 0.35, 0.65), (0.46, 0.10, 0.10), (0.66, 0.22, 0.19))
    c = n.mix(n.mul(septa, 0.6), c, (0.84, 0.66, 0.60))  # pale connective tissue between bundles
    return c, n.add(0.30, n.mul(fibre, 0.15)), n.add(n.mul(fibre, 0.5), n.mul(septa, -0.35))


def bone_look(n):
    c = n.mix(n.ramp(n.noise(0.15, 5), 0.35, 0.7), (0.90, 0.85, 0.72), (0.82, 0.73, 0.56))
    pore = n.ramp(n.voronoi(1.1, at=n.warped(0.6, 0.8)), 0.22, 0.08)
    c = n.mix(n.mul(pore, 0.40), c, (0.60, 0.44, 0.32))
    c = n.mix(n.mul(n.ramp(n.noise(0.10, 4), 0.55, 0.72), 0.35), c, (0.74, 0.42, 0.34))  # blood staining
    return c, n.add(0.48, n.mul(n.noise(0.8, 3), 0.2)), n.add(n.mul(pore, -0.18), n.mul(n.noise(0.7, 5), 0.35))


def ligament_look(n, rgb=((0.90, 0.88, 0.80), (0.78, 0.72, 0.62))):
    """Dense fibres along x."""
    f = n.noise(1.0, 5, n.vec("MULTIPLY", n.pos, (0.06, 2.2, 2.2)))
    return n.mix(n.ramp(f, 0.35, 0.65), *rgb), n.add(0.30, n.mul(f, 0.15)), n.mul(f, 0.4)


def flavum_look(n):
    return ligament_look(n, ((0.95, 0.83, 0.42), (0.85, 0.66, 0.26)))


def _vessels(n, scale, width, seed_warp=2.5):
    """Branching surface vessels: thin warped cell borders, faded out in patches."""
    line = n.ramp(n.voronoi(scale, "DISTANCE_TO_EDGE", n.warped(scale * 2.2, seed_warp)), width, 0.0)
    return n.mul(line, n.ramp(n.noise(scale * 0.9, 2), 0.42, 0.62))


def liver_look(n):
    c = n.mix(n.ramp(n.noise(0.05, 5), 0.35, 0.68), (0.40, 0.13, 0.10), (0.52, 0.20, 0.14))
    lob = n.ramp(n.voronoi(0.9, "DISTANCE_TO_EDGE"), 0.12, 0.0)
    c = n.mix(n.mul(lob, 0.16), c, (0.62, 0.32, 0.24))
    return c, n.add(0.24, n.mul(n.noise(0.15, 4), 0.16)), n.add(n.mul(lob, -0.05), n.mul(n.noise(0.12, 4), 0.9))


def gallbladder_look(n):
    c = n.mix(n.ramp(n.noise(0.07, 4), 0.35, 0.68), (0.47, 0.56, 0.44), (0.64, 0.64, 0.46))
    c = n.mix(n.mul(_vessels(n, 0.09, 0.045), 0.75), c, (0.62, 0.16, 0.14))
    c = n.mix(n.mul(n.ramp(n.noise(0.11, 5), 0.58, 0.72), 0.6), c, (0.93, 0.80, 0.50))  # fat streaks
    return c, n.add(0.20, n.mul(n.noise(0.2, 3), 0.16)), n.mul(n.noise(0.25, 4), 0.6)


def duct_look(n):
    c = n.mix(n.ramp(n.noise(0.22, 4), 0.35, 0.7), (0.66, 0.70, 0.46), (0.86, 0.80, 0.58))
    c = n.mix(n.mul(_vessels(n, 0.25, 0.05, 1.0), 0.6), c, (0.66, 0.20, 0.16))
    return c, n.add(0.24, n.mul(n.noise(0.5, 3), 0.14)), n.mul(n.noise(0.6, 4), 0.3)


def bowel_look(n):
    c = n.mix(n.ramp(n.noise(0.06, 4), 0.35, 0.68), (0.87, 0.60, 0.53), (0.80, 0.46, 0.41))
    c = n.mix(n.mul(_vessels(n, 0.10, 0.04), 0.7), c, (0.62, 0.13, 0.13))
    return c, n.add(0.22, n.mul(n.noise(0.2, 3), 0.15)), n.mul(n.noise(0.14, 4), 1.0)


def omentum_look(n):
    """Yellow lobulated fat with fine vessels."""
    c, r, h = fat_look(n)
    return n.mix(n.mul(_vessels(n, 0.05, 0.03, 5.0), 0.8), c, (0.66, 0.12, 0.10)), r, h


def wall_look(n):
    """Body wall from its mask_depth (0 outside, 1 inside): skin, fat, muscle, peritoneum on the cut edges."""
    d = n.add(n.attr("mask_depth"), n.mul(n.add(n.noise(0.12, 4), -0.5), 0.08))
    skin, sr, sh = skin_look(n)
    fat, _, fh = fat_look(n)
    mus, _, mh = muscle_look(n)
    a, b, p = n.ramp(d, 0.09, 0.11), n.ramp(d, 0.54, 0.57), n.ramp(d, 0.93, 0.96)
    c = n.mix(p, n.mix(b, n.mix(a, skin, fat), mus), (0.84, 0.50, 0.45))
    return c, n.add(sr, n.mul(a, -0.14)), n.add(n.mul(sh, n.add(1.0, n.mul(a, -1.0))), n.mul(n.mul(fh, a), 0.5))


def gum_look(n, z_margin=0.0):
    """Gingiva: pink, stippled, darker and shinier toward the loose mucosa, 6 to 9 mm below z_margin."""
    c = n.mix(n.ramp(n.noise(0.30, 4), 0.35, 0.7), (0.90, 0.60, 0.57), (0.84, 0.48, 0.47))
    low = n.ramp(n.add(n.axis("Z"), n.mul(n.noise(0.4, 3), 2.0)), z_margin - 5.0, z_margin - 8.0)
    c = n.mix(n.mul(low, 0.75), c, (0.74, 0.26, 0.28))
    c = n.mix(n.mul(_vessels(n, 0.35, 0.03, 1.0), n.mul(low, 0.6)), c, (0.60, 0.10, 0.14))
    stip = n.ramp(n.voronoi(1.5), 0.30, 0.10)
    return c, n.add(0.24, n.mul(n.noise(1.0, 3), 0.14)), n.add(n.mul(stip, -0.05), n.mul(n.noise(0.5, 4), 0.12))


def tooth_look(z_cej, z_top):
    """Enamel above z_cej (warm at the neck, cooler and greyer at the biting edge), root dentin below it."""
    def look(n):
        z = n.axis("Z")
        up = n.ramp(z, z_cej, z_top)
        e = n.mix(up, (0.90, 0.82, 0.66), (0.93, 0.91, 0.85))
        e = n.mix(n.mul(n.ramp(z, z_top - 1.8, z_top), 0.35), e, (0.78, 0.81, 0.82))
        e = n.mix(n.mul(n.ramp(n.noise(0.5, 4), 0.55, 0.75), 0.25), e, (0.97, 0.95, 0.90))
        e = n.mix(n.mul(n.attr("mask_fissure"), 0.75), e, (0.42, 0.27, 0.15))
        dentin = n.mix(n.ramp(n.noise(0.6, 5), 0.35, 0.7), (0.86, 0.73, 0.50), (0.77, 0.61, 0.38))
        k = n.ramp(n.add(z, n.mul(n.add(n.noise(0.5, 2), -0.5), 0.5)), z_cej - 0.12, z_cej + 0.12)
        ridges = n.noise(1.0, 3, n.vec("MULTIPLY", n.pos, (0.25, 0.25, 5.0)))  # perikymata
        return n.mix(k, dentin, e), n.add(0.46, n.mul(k, -0.30), n.mul(n.noise(0.8, 3), 0.08)), \
            n.add(n.mul(ridges, 0.010), n.mul(n.noise(0.5, 3), 0.05))
    return look


def webbing_look(n):
    """Woven elastic strap."""
    w = n.mul(n.math("SINE", n.mul(n.vec_x(), 5.0)), n.math("SINE", n.mul(n.add(n.noise(0.02, 0), 1.0), 1.0)))
    c = n.mix(n.ramp(w, -0.6, 0.6), (0.10, 0.22, 0.46), (0.17, 0.34, 0.63))
    return c, n.add(0.72, 0.0), n.mul(w, 0.12)


# ---------------------------------------------------------------- cloth
def drape(name, size, centre, step, start_z, colliders, hole=None, pinned=None, frames=90, excess=0.09):
    """Cloth-simulated sheet (mesh in metres, UVs tile every 20 mm).
    start_z(x, y): initial height in mm. colliders: meshes from sim_common (consumed).
    hole(x, y): no sheet there; pinned(x, y): the vertex stays at its start (adhesive edge)."""
    k = CLOTH / sc.MM
    scene = bpy.context.scene
    nx, ny = int(size[0] / step), int(size[1] / step)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    grid = []
    for i in range(nx + 1):
        x = centre[0] + (i / nx - 0.5) * size[0]
        ys = [centre[1] + (j / ny - 0.5) * size[1] for j in range(ny + 1)]
        grid.append([None if hole and hole(x, y) else bm.verts.new(Vector((x, y, start_z(x, y))) * CLOTH) for y in ys])
    for i in range(nx):
        for j in range(ny):
            q = (grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1])
            if all(q):
                for lp in bm.faces.new(q).loops:
                    lp[uv].uv = (lp.vert.co.x / CLOTH / 20, lp.vert.co.y / CLOTH / 20)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    sheet = sc.scratch_obj(sc._mesh_from_bm(name + "_sheet", bm))
    cols = []
    for me in colliders:
        me.transform(Matrix.Scale(k, 4))
        c = sc.scratch_obj(me)
        c.modifiers.new("col", "COLLISION")
        c.collision.thickness_outer, c.collision.cloth_friction = 0.4 * CLOTH, 12.0
        cols.append(c)
    md = sheet.modifiers.new("cloth", "CLOTH")
    s, cs = md.settings, md.collision_settings
    s.quality, s.mass, s.air_damping = 10, 0.25, 2.0
    s.tension_stiffness = s.compression_stiffness = 12
    s.shear_stiffness, s.bending_stiffness = 3, 0.15
    s.shrink_min = -excess  # a little spare cloth, so it folds instead of lying taut
    cs.collision_quality, cs.distance_min = 4, 0.4 * CLOTH
    cs.use_self_collision, cs.self_distance_min = True, 0.8 * CLOTH
    if pinned:
        g = sheet.vertex_groups.new(name="pin")
        g.add([v.index for v in sheet.data.vertices if pinned(v.co.x / CLOTH, v.co.y / CLOTH)], 1.0, "REPLACE")
        s.vertex_group_mass = "pin"
    scene.frame_start, scene.frame_end = 1, frames
    md.point_cache.frame_start, md.point_cache.frame_end = 1, frames
    for f in range(1, frames + 1):
        scene.frame_set(f)
    sm = sheet.modifiers.new("smooth", "SMOOTH")
    sm.factor, sm.iterations = 0.5, 2
    me = bpy.data.meshes.new_from_object(sheet.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.transform(Matrix.Scale(1 / k, 4))
    me.materials.clear()
    for x in (sheet, *cols):
        sc.drop(x)
    scene.frame_set(1)
    assert all(abs(c) < 1 for v in me.vertices for c in v.co), "cloth simulation exploded"
    return me


# ---------------------------------------------------------------- geometry
def loft(name, rings, caps=True):
    """Solid through rings of mm points (same count per ring)."""
    bm = bmesh.new()
    vs = [[bm.verts.new(Vector(p) * sc.MM) for p in ring] for ring in rings]
    n = len(vs[0])
    for a, b in zip(vs, vs[1:]):
        for j in range(n):
            bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))
    if caps:
        bm.faces.new(vs[0])
        bm.faces.new(vs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return sc._mesh_from_bm(name, bm)


def organic(name, parts, voxel=0.8, smooth=4, tris=9000):
    """Fuse overlapping part meshes (mm scale, in metres) into one smooth watertight surface."""
    o = sc.scratch_obj(sc.join_meshes(name, parts))
    r = o.modifiers.new("remesh", "REMESH")
    r.mode, r.voxel_size, r.adaptivity = "VOXEL", voxel * sc.MM, 0.0
    sm = o.modifiers.new("smooth", "SMOOTH")
    sm.factor, sm.iterations = 0.5, smooth
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    sc.drop(o)
    o = sc.scratch_obj(me)
    n = sc.tri_count(o)
    if n > tris:
        d = o.modifiers.new("decimate", "DECIMATE")
        d.ratio = tris / n
        out = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        sc.drop(o)
        me = out
    else:
        bpy.data.objects.remove(o)
    me.name = name
    me.materials.clear()
    return me


def gum_ridge(name, length, half_w, depth, crest, nx=150, ny=72):
    """Jaw ridge along x: rounded section hanging from crest(x) down to one flat base (mm)."""
    base = min(crest(0), crest(length / 2)) - depth

    def ring(i):
        x = sc.lerp(-length / 2, length / 2, i / nx)
        end = 1 - 0.16 * max(0.0, abs(x) / (length / 2) - 0.93) / 0.07   # rounded cut ends
        top, out = crest(x) - 2.5 * (1 - end), []
        for j in range(ny + 1):
            t = sc.lerp(-1, 1, j / ny)
            t = math.copysign(abs(t) ** 0.8, t)
            q = abs(t) * math.pi / 2
            y = half_w * end * math.copysign(math.sin(q) ** 0.85, t)
            out.append((x, y, sc.lerp(base, top, math.cos(q) ** 0.75)))
        return out
    return loft(name, [ring(i) for i in range(nx + 1)])


def turned(name, prof, segs=32):
    """Lathe part along +x from (x, radius) pairs."""
    return sc.tube(name, [(x, 0, 0) for x, _ in prof], [r for _, r in prof], segs, ref=(0, 0, 1))


def bevelled_needle(r_out, r_in, length, bevel_deg=17.0, segs=28):
    """Hollow needle along +x, bevel facing up, its point at the origin."""
    cot = 1 / math.tan(math.radians(bevel_deg))

    def ring(x, r, sheared=False):
        out = []
        for k in range(segs):
            a = 2 * math.pi * k / segs
            z = r * math.sin(a)
            out.append((x + ((z + r_out) * cot if sheared else 0.0), r * math.cos(a), z + r_out))
        return out
    far = 2 * r_out * cot + 2
    return loft("needle", [ring(6.0, r_in), ring(0, r_in, True), ring(0, r_out, True), ring(far, r_out), ring(length, r_out)])


def multi(name, parts, col, transform=None, location=(0, 0, 0)):
    """One object from [(mesh, material)], one slot per part; hard edges kept."""
    counts = [len(me.polygons) for me, _ in parts]
    me = sc.join_meshes(name, [p for p, _ in parts])
    me.polygons.foreach_set("material_index", [k for k, c in enumerate(counts) for _ in range(c)])
    if transform:
        me.transform(transform)
    o = sc.obj(name, me, [mt for _, mt in parts], col)
    crisp(o)
    o.location = Vector(location) * sc.MM
    return o


def crisp(o, degrees=35):
    """Smooth shading that keeps hard edges (machined metal, moulded plastic)."""
    o.data.set_sharp_from_angle(angle=math.radians(degrees))


STUDIO = os.path.join(sc.ROOT, "Simulations", "unity", "SurgiFlowDST", "Assets", "Settings", "StudioReflection.hdr")


def studio_env(px=512):
    """Equirectangular studio light map (soft boxes over a grey room). Used by the previews here and as the Unity
    runtime's reflection and ambient source, so steel and wet tissue look the same in both."""
    u, v = np.meshgrid((np.arange(px) + 0.5) / px, (np.arange(px // 2) + 0.5) / (px // 2))  # v = 0 floor, 1 ceiling
    img = np.full((px // 2, px, 3), 0.0)
    img += (0.16 + 0.34 * np.clip(v * 1.3 - 0.2, 0, 1))[..., None] * np.array([0.97, 1.0, 1.04])

    def box(cu, cv, hu, hv, power, tint):
        d = np.maximum(np.abs((u - cu + 0.5) % 1 - 0.5) / hu, np.abs(v - cv) / hv)
        return np.clip((1.0 - d) / 0.12, 0, 1)[..., None] * power * np.array(tint)
    img += box(0.15, 0.72, 0.09, 0.12, 5.0, (1.0, 0.97, 0.92)) + box(0.55, 0.66, 0.06, 0.16, 2.6, (0.92, 0.97, 1.0)) \
        + box(0.83, 0.60, 0.03, 0.20, 2.2, (1, 1, 1)) + np.where(v > 0.90, 3.0, 0.0)[..., None]
    out = bpy.data.images.new("studio", px, px // 2, float_buffer=True)
    out.colorspace_settings.name = "Linear Rec.709"
    out.pixels.foreach_set(np.concatenate([img, np.ones((px // 2, px, 1))], axis=-1).astype(np.float32).ravel())
    out.file_format, out.filepath_raw = "HDR", STUDIO
    out.save()
    return out


def helper(name, parent, loc_mm, col):
    """Empty child node the Unity runtime reads by name: <node>_axis (shaft direction), <node>_pivot
    (arc centre), <node>_label (where the part's name and target arrow point)."""
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = 0.002
    e.parent = parent
    e.location = Vector(loc_mm) * sc.MM
    col.objects.link(e)
    return e
