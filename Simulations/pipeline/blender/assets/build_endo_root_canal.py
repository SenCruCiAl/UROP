"""Build the endo.root-canal-access asset package content with Blender (headless, deterministic).

Run (from the repo root):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" -b --factory-startup \
      --python Simulations/pipeline/blender/assets/build_endo_root_canal.py

Writes:
  Simulations/pipeline/blender/assets/endo_root_canal_access.blend      source scene (input of the export add-on)
  Simulations/packages/endo.root-canal-access/endo.root-canal-access.glb     via Simulations/pipeline/blender/surgiflow_export.py
  Simulations/packages/endo.root-canal-access/export-info.json               (add-on)
  Simulations/packages/endo.root-canal-access/provenance.json                sources, dimensions, triangle counts, materials
  Project Info/images/assets/endo_*.png                                 preview renders

Draft, not clinically reviewed. Geometry is ILLUSTRATIVE (a lofted tooth driven by the dataset means used by the
Unity prototype ToothData.cs), not CT-derived. Every number below carries a source or 'unverified' (Project Info/review-queue.md).
Units: millimetres in this file, converted to metres (MM) when meshes are built. Blender is Z up; the glTF export is +Y up.
"""
from __future__ import annotations

import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import realism as rl  # noqa: E402
import sim_common as sc  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
PKG_ID = "endo.root-canal-access"
CONTENT = os.path.join(ROOT, "Simulations", "packages")
PKG_DIR = os.path.join(CONTENT, PKG_ID)
IMG_DIR = os.path.join(ROOT, "Project Info", "images", "assets")
BLEND = os.path.join(HERE, "endo_root_canal_access.blend")
MM = 0.001
SEGS = 48  # ring resolution of the tooth (visual choice)

UNVERIFIED = "unverified"
CSV_SRC = ("Literature & Research/research-data/root_canal_anatomy.csv row 1 (Maxillary central incisor), secondary source: "
           "researchgate.net root-canal-length-of-the-anterior-upper-teeth tbl2_322572259; same values as ToothSpec.Library[0]")
PROTO_SRC = "Simulations/unity/SurgiFlowDST/Assets/SurgiFlow/Endo/Scripts/ToothData.cs PatientTooth (game value, CLINICIAN-REVIEW, review-queue #2/#3)"

# ---------------------------------------------------------------- tooth (ToothSpec.Library[0], means, no random patient)
# CLINICIAN-REVIEW: secondary-source means; review-queue #1
CANAL_LEN = 21.8      # mm, incisal reference to radiographic apex (CSV mean_length_mm)
CROWN_LEN = 10.5      # mm (CSV crown_length_mm)
CROWN_W = 8.5         # mm mesio-distal (CSV crown_width_mm); the labio-lingual shape (flatten) is visual only
CURV_DEG = 5.0        # deg apical curvature (CSV curvature_deg)
APICAL_D = 0.40       # mm apical canal diameter (CSV apical_diameter_mm)
# CLINICIAN-REVIEW: prototype game values (ToothData.cs), illustrative; review-queue #3
CHAMBER_HALF_W = 1.7
CHAMBER_ROOF = CROWN_LEN * 0.55
CHAMBER_FLOOR = CROWN_LEN + 1.5
CANAL_R_AT_FLOOR = 0.55
CURVE_START = CHAMBER_FLOOR + 0.55 * (CANAL_LEN - CHAMBER_FLOOR)
ROOT_TIP = CANAL_LEN + 0.5    # the prototype's outer root surface closes 0.5 mm past the canal end

# ---------------------------------------------------------------- instruments (all mm)
# CLINICIAN-REVIEW: K-file values follow the ISO 3630-1 convention as already used in InstrumentRig.cs (review-queue #15);
# the standard text was not consulted here, so every value is 'unverified'.
KFILE_ISO = 15
KFILE_TIP_D = KFILE_ISO / 100.0   # ISO size / 100
KFILE_TAPER = 0.02                # mm diameter per mm
KFILE_FLUTE = 16.0                # cutting part length
KFILE_LEN = 25.0                  # tip to handle (21/25/31 offered commercially)
KFILE_PITCH = 1.6                 # visual twist pitch of the square blank
HANDLE_LEN, HANDLE_D = 10.0, 3.2  # visual only
BUR_HEAD_D = 2 * 0.8              # EndoTwin.BurRadiusMm (game value)
BUR_HEAD_LEN = 4.0                # InstrumentRig.cs drawing
BUR_LEN = 21.0
BUR_SHANK_D = 1.6                 # believed ISO 1797 FG shank; not checked
GP_ISO = 30
GP_TIP_D = GP_ISO / 100.0
GP_TAPER = 0.02
GP_LEN = 28.0

# ---------------------------------------------------------------- materials (sRGB colours from ToothModel.cs; roughness = visual choice)
MATERIALS = {
    # name: (base colour, metallic, roughness_dry, roughness_wet or None, note)
    "mat_enamel": ((0.94, 0.92, 0.86), 0.0, 0.35, 0.12, "ToothModel.EnamelBody"),
    "mat_dentin": ((0.88, 0.76, 0.52), 0.0, 0.60, 0.25, "ToothModel.DentinOuter"),
    "mat_pulp": ((0.66, 0.27, 0.29), 0.0, 0.45, 0.20, "ToothModel.Pulp"),
    "mat_holder_gum": ((0.78, 0.42, 0.45), 0.0, 0.70, 0.30, "visual choice, training block"),
    "mat_steel": ((0.78, 0.79, 0.80), 1.0, 0.30, None, "stainless steel look"),
    "mat_bur_head": ((0.82, 0.80, 0.70), 1.0, 0.45, None, "InstrumentRig.BurHead"),
    "mat_handle_iso_15": ((0.95, 0.95, 0.95), 0.0, 0.50, None, "ISO colour white for #15 (InstrumentRig.IsoColors, review-queue #9)"),
    "mat_gutta_percha": ((0.96, 0.50, 0.28), 0.0, 0.55, 0.30, "ToothModel.Gutta"),
    "mat_silicone_stop": ((0.12, 0.42, 0.78), 0.0, 0.45, None, "visual choice, silicone stop"),
    "mat_handpiece": ((0.80, 0.81, 0.83), 1.0, 0.28, None, "visual choice, handpiece"),
}
WET = {"mat_pulp"}  # tissue that is wet in the default (opened) state; the glb carries this roughness


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def make_material(name):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    col, metal, r_dry, r_wet, _ = MATERIALS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        out = nt.nodes.get("Material Output") or nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*[srgb_to_linear(c) for c in col], 1.0)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = r_wet if name in WET else r_dry
    return m


# ---------------------------------------------------------------- tooth profile (port of ToothData.cs PatientTooth, mean patient)
def lerp(a, b, t):
    return a + (b - a) * t


def half_width(d):
    cl, w = CROWN_LEN, CROWN_W
    root_cej = w * 0.34
    if d <= cl:
        t = d / cl
        if t < 0.5:
            return w / 2 * (0.78 + 0.22 * math.sin(math.pi * t))
        return w / 2 + (root_cej - w / 2) * ((t - 0.5) / 0.5) ** 1.4
    if d > CANAL_LEN:
        return lerp(0.9, 0.05, min(1.0, (d - CANAL_LEN) / 0.5))
    tt = min(1.0, (d - cl) / (CANAL_LEN - cl))
    return root_cej * (1 - tt) ** 0.8 + 0.9 * tt


def enamel_thickness(d):
    """Crown only (0.15 mm at the CEJ, the root has none)."""
    return lerp(1.0, 0.15, min(d, CROWN_LEN) / CROWN_LEN)


def canal_radius(d):
    t = (d - CHAMBER_FLOOR) / (CANAL_LEN - CHAMBER_FLOOR)
    return 0.55 * (1 - t) + (APICAL_D / 2) * t


def centerline_x(d):
    if d <= CURVE_START:
        return 0.0
    span = max(1.0, CANAL_LEN - CURVE_START)
    k = math.tan(math.radians(CURV_DEG)) / (2 * span)
    return k * (d - CURVE_START) ** 2


def frange(a, b, step):
    n = max(1, round(abs(b - a) / step))
    return [a + (b - a) * i / n for i in range(n + 1)]


# ---------------------------------------------------------------- generic loft
def loft(name, profile, segs, z_of=lambda d: -d, x_off=lambda d: 0.0, square=False, twist=lambda z: 0.0):
    """Solid of revolution from a closed (r, d) profile. r == 0 -> single pole vertex.
    Convention: outer surfaces are listed going down (increasing d), cavities going up -> outward normals.
    square=True turns each ring into a square (8 verts: corners r, edge mid-points r*cos45) twisted by twist(z)."""
    verts, rings = [], []
    for r, d in profile:
        z, xo = z_of(d), x_off(d)
        if r <= 0:
            rings.append([len(verts)])
            verts.append((xo * MM, 0.0, z * MM))
            continue
        ring = []
        for j in range(segs):
            a = 2 * math.pi * j / segs + twist(z)
            rr = r * (math.cos(math.pi / 4) if square and j % 2 else 1.0)
            ring.append(len(verts))
            verts.append(((xo + rr * math.cos(a)) * MM, rr * math.sin(a) * MM, z * MM))
        rings.append(ring)
    faces = []
    for i in range(len(rings) - 1):
        a, b = rings[i], rings[i + 1]
        if len(a) == 1 and len(b) == 1:
            continue
        for j in range(segs):
            k = (j + 1) % segs
            if len(a) == 1:
                faces.append((a[0], b[j], b[k]))
            elif len(b) == 1:
                faces.append((a[j], b[0], a[k]))
            else:
                faces.append((a[j], b[j], b[k], a[k]))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    return me


def add_object(name, mesh, mats, collection, location=(0, 0, 0), smooth=True, mat_index=None):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.triangulate(bm, faces=bm.faces)  # doc 07: no n-gons in export
    bm.to_mesh(mesh)
    bm.free()
    if smooth:
        mesh.shade_smooth()
    obj = bpy.data.objects.new(name, mesh)
    for m in mats:
        obj.data.materials.append(m)
    if mat_index:
        for p in mesh.polygons:
            p.material_index = mat_index(p)
    obj.location = location
    collection.objects.link(obj)
    return obj


# ---------------------------------------------------------------- build anatomy
def tooth_profiles():
    et0 = enamel_thickness(0.0)
    crown = frange(0.0, CROWN_LEN, 0.35)
    crown_in = frange(et0, CROWN_LEN, 0.35)
    root = frange(CROWN_LEN, CANAL_LEN, 0.5)[1:]
    tip = frange(CANAL_LEN, ROOT_TIP - 0.05, 0.1)[1:]
    canal = frange(CHAMBER_FLOOR, CANAL_LEN, 0.5)

    enamel = [(0.0, 0.0)] + [(half_width(d), d) for d in crown] \
        + [(half_width(d) - enamel_thickness(d), d) for d in reversed(crown_in)] + [(0.0, et0)]
    dentin_outer = [(0.0, et0)] + [(half_width(d) - enamel_thickness(d), d) for d in crown_in] \
        + [(half_width(d), d) for d in root + tip] + [(0.0, ROOT_TIP)]
    cavity_up = [(0.0, CANAL_LEN)] + [(canal_radius(d), d) for d in reversed(canal)] \
        + [(CHAMBER_HALF_W, CHAMBER_FLOOR), (CHAMBER_HALF_W, CHAMBER_ROOF), (0.0, CHAMBER_ROOF)]
    chamber = [(0.0, CHAMBER_ROOF), (CHAMBER_HALF_W, CHAMBER_ROOF), (CHAMBER_HALF_W, CHAMBER_FLOOR), (0.0, CHAMBER_FLOOR)]
    canal_p = [(0.0, CHAMBER_FLOOR)] + [(canal_radius(d), d) for d in canal] + [(0.0, CANAL_LEN)]
    return {"tooth_11_enamel": enamel, "tooth_11_dentin": dentin_outer, "cavity": cavity_up,
            "tooth_11_pulp_chamber": chamber, "tooth_11_canal": canal_p}


def flatten(me):
    """Incisor crown form (visual): thin biting edge, hollowed lingual side (+y) with a cingulum; the root stays round."""
    for v in me.vertices:
        d = -v.co.z / MM
        k = lerp(0.17, 1.0, sc.smooth(d / (CROWN_LEN * 0.88)) ** 0.8)
        if v.co.y > 0:
            k *= 1 - 0.30 * math.exp(-((d - 4.2) / 2.0) ** 2) + 0.12 * math.exp(-((d - 8.2) / 1.2) ** 2)
        v.co.y *= k
        edge = math.exp(-(d / 0.9) ** 2)
        v.co.z -= 0.10 * MM * edge * math.cos(v.co.x / MM * 2.1) ** 2 * (abs(v.co.x) > 0.3 * MM)  # faint worn mamelons
    return me


def tooth_meshes():
    prof = tooth_profiles()
    out = {n: loft(n, p, SEGS, x_off=centerline_x) for n, p in prof.items()}
    for n in ("tooth_11_enamel", "tooth_11_dentin"):
        flatten(out[n])
    out["tooth_11_dentin"] = sc.join_meshes("tooth_11_dentin", [out["tooth_11_dentin"], out.pop("cavity")])
    return out


def crest(x):
    """Gum height along the ridge: scalloped, with a papilla between the teeth."""
    return -CROWN_LEN + 0.6 + 2.6 * math.exp(-((abs(x) - 4.35) / 0.9) ** 2)


def build_jaw(objs, cols, plain):
    """Gum ridge with sockets, and the two neighbouring teeth (both visual only)."""
    outline = tooth_profiles()["tooth_11_enamel"][:1] + [(half_width(d), d) for d in frange(0.0, CROWN_LEN, 0.35)] \
        + [(half_width(d), d) for d in frange(CROWN_LEN, CANAL_LEN, 0.5)[1:]] + [(0.0, ROOT_TIP)]
    mates = []
    for x, sx, sz in ((-8.6, 1.0, 1.0), (7.75, 0.80, 0.94)):  # the other central incisor, the lateral incisor
        me = flatten(loft("mate", outline, SEGS))
        me.transform(Matrix.Translation((x * MM, 0, -CROWN_LEN * (1 - sz) * MM)) @ Matrix.Diagonal((sx, 0.95, sz, 1)))
        mates.append(me)
    gum = sc.obj("holder_training_block", rl.gum_ridge("gum", 27.0, 6.4, 13.0, crest), [plain], cols["Environment"])
    for me in mates + [flatten(loft("self", outline, SEGS, x_off=centerline_x))]:
        o = sc.scratch_obj(me.copy())
        sc.boolean(gum, o)
        sc.drop(o)
    objs["holder_training_block"] = gum
    objs["environment_adjacent_teeth"] = sc.obj("environment_adjacent_teeth", sc.join_meshes("adjacent", mates), [plain], cols["Environment"])


# ---------------------------------------------------------------- build instruments (origin at the tip, shaft along +Z)
def ring_list(z_r_pairs):
    """[(z, r)] listed top -> tip so the outer surface goes 'down' (outward normals)."""
    return [(r, -z) for z, r in z_r_pairs]  # loft's z_of(d) = -d gives back z


def build_bur(mats, col, loc):
    """Diamond bur in a high-speed handpiece. The handpiece is a carried child part (visual only): only the bur tip makes contact."""
    rb, rs = BUR_HEAD_D / 2, BUR_SHANK_D / 2
    prof = [(BUR_LEN, 0.0), (BUR_LEN, rs), (BUR_HEAD_LEN + 0.6, rs), (BUR_HEAD_LEN + 0.3, rs * 0.8), (BUR_HEAD_LEN, rs * 0.8), (BUR_HEAD_LEN, rb)] \
        + [(z, rb) for z in frange(BUR_HEAD_LEN - 0.1, 0.9, 0.1)] + [(0.55, rb * 0.9), (0.25, rb * 0.62), (0.08, 0.3), (0.0, 0.0)]
    me = loft("instrument_access_bur", ring_list(prof), 40)
    import random
    rng = random.Random(3)
    for v in me.vertices:  # diamond grit
        if 0.3 * MM < v.co.z < (BUR_HEAD_LEN - 0.05) * MM:
            k = 1 + rng.uniform(-0.05, 0.03)
            v.co.x, v.co.y = v.co.x * k, v.co.y * k
    o = add_object("instrument_access_bur", me, mats, col, loc, mat_index=lambda p: 1 if p.center.z <= (BUR_HEAD_LEN + 0.1) * MM else 0)
    steel, dark = make_material("mat_handpiece"), sc.material("mat_handpiece_grip", (0.25, 0.27, 0.30), metallic=0.8, roughness=0.5)
    up = Matrix.Rotation(math.radians(-90), 4, "Y")
    head = [rl.turned("head", [(10.5, 2.2), (10.8, 3.6), (12.0, 4.5), (20.5, 4.7), (22.0, 4.3), (22.3, 3.6), (23.0, 3.4)], 40)]
    path = [(0, 3.5, 17.0), (0, 9, 17.6), (0, 17, 20.0), (0, 26, 25.0), (0, 60, 46.0), (0, 90, 64.5)]
    neck = sc.tube("neck", path, [3.2, 3.0, 3.4, 4.2, 5.6, 6.2], 32, ref=(1, 0, 0))
    rings = [sc.tube("ring", [tuple(Vector(path[4]).lerp(Vector(path[5]), t)), tuple(Vector(path[4]).lerp(Vector(path[5]), t + 0.03))], [5.95 + 0.6 * t] * 2, 32) for t in (0.1, 0.2, 0.3, 0.4, 0.5, 0.6)]
    for h in head:
        h.transform(up)
    hp = rl.multi("instrument_handpiece", [(head[0], steel), (neck, steel), (sc.join_meshes("rings", rings), dark)], col)
    hp.parent = o
    rl.helper("instrument_access_bur_axis", o, (0, 0, 10), col)
    return o


def build_kfile(mats, col, loc):
    """Twisted square file with a silicone stop and a grooved plastic handle."""
    def r(z):
        return (KFILE_TIP_D + KFILE_TAPER * min(z, KFILE_FLUTE)) / 2

    hr, top = HANDLE_D / 2, KFILE_LEN + HANDLE_LEN
    flute_rings = [(z, r(z)) for z in frange(KFILE_FLUTE, 0.15, 0.12)]
    flute = loft("kfile_flute_tmp", ring_list([(KFILE_FLUTE, 0.0)] + flute_rings + [(0.0, 0.0)]),
                 8, square=True, twist=lambda z: 2 * math.pi * z / KFILE_PITCH)
    shank = loft("kfile_shank_tmp", ring_list([(KFILE_LEN + 1, 0.0), (KFILE_LEN + 1, r(KFILE_FLUTE)), (KFILE_FLUTE, r(KFILE_FLUTE)), (KFILE_FLUTE, 0.0)]), 16)
    body = [(KFILE_LEN + 0.6 + k * 0.1, hr * (1.0 if int(k / 4) % 2 else 0.88)) for k in range(int((HANDLE_LEN - 1.2) / 0.1))]
    handle = loft("kfile_handle_tmp", ring_list([(top, 0.0), (top, hr * 0.7), (top - 0.4, hr * 0.95)] + body[::-1]
                                                + [(KFILE_LEN + 0.3, hr * 0.8), (KFILE_LEN, hr * 0.5), (KFILE_LEN, 0.0)]), 24)
    stop = loft("kfile_stop_tmp", ring_list([(19.6, 0.0), (19.6, 1.0), (19.4, 1.25), (18.6, 1.25), (18.4, 1.0), (18.4, 0.0)]), 24)
    metal = sc.join_meshes("kfile_metal_tmp", [flute, shank])
    o = rl.multi("instrument_kfile_15", [(metal, mats[0]), (handle, mats[1]), (stop, make_material("mat_silicone_stop"))], col)
    o.location = loc
    rl.helper("instrument_kfile_15_axis", o, (0, 0, 10), col)
    return o


def build_gp(mat, col, loc):
    def r(z):
        return (GP_TIP_D + GP_TAPER * z) / 2

    prof = [(GP_LEN, 0.0), (GP_LEN, r(GP_LEN) * 0.9)] + [(z, r(z)) for z in frange(GP_LEN - 0.1, 0.1, 0.5)] + [(0.0, 0.0)]
    me = loft("instrument_gutta_percha_30", ring_list(prof), 24)
    o = add_object("instrument_gutta_percha_30", me, [mat], col, loc)
    rl.helper("instrument_gutta_percha_30_axis", o, (0, 0, 10), col)
    return o


# ---------------------------------------------------------------- scene, export, provenance, previews
def tri_count(obj):
    me = obj.data
    me.calc_loop_triangles()
    return len(me.loop_triangles)


def build_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backups next to the source file
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    pkg = bpy.data.collections.new(PKG_ID)
    scene.collection.children.link(pkg)
    subs = {}
    for n in ("Anatomy", "Instruments", "Environment"):
        subs[n] = bpy.data.collections.new(n)
        pkg.children.link(subs[n])
    mats = {n: make_material(n) for n in MATERIALS}

    tooth_mat = {"tooth_11_enamel": "mat_enamel", "tooth_11_dentin": "mat_dentin",
                 "tooth_11_pulp_chamber": "mat_pulp", "tooth_11_canal": "mat_pulp"}
    objs = {}
    for name, me in tooth_meshes().items():
        objs[name] = add_object(name, me, [mats[tooth_mat[name]]], subs["Anatomy"])
    plain = sc.material("mat_unbaked", (0.8, 0.8, 0.8))
    build_jaw(objs, subs, plain)
    objs["instrument_access_bur"] = build_bur([mats["mat_steel"], mats["mat_bur_head"]], subs["Instruments"], (9 * MM, 0, 5 * MM))
    objs["instrument_kfile_15"] = build_kfile([mats["mat_steel"], mats["mat_handle_iso_15"]], subs["Instruments"], (15 * MM, 0, 5 * MM))
    objs["instrument_gutta_percha_30"] = build_gp(mats["mat_gutta_percha"], subs["Instruments"], (19 * MM, 0, 5 * MM))
    objs["instrument_handpiece"] = bpy.data.objects["instrument_handpiece"]

    for n, name, look, px, ao in (("tooth_11_enamel", "incisor_enamel", rl.tooth_look(-CROWN_LEN - 1, 0.0), 1024, 0),
                                  ("tooth_11_dentin", "incisor_dentin", rl.tooth_look(50.0, 60.0), 1024, 0),
                                  ("environment_adjacent_teeth", "incisor_neighbours", rl.tooth_look(-CROWN_LEN, 0.0), 1024, 0),
                                  ("holder_training_block", "incisor_gum", lambda n: rl.gum_look(n, -CROWN_LEN), 2048, 0.25)):
        rl.crisp(objs[n], 50)
        rl.bake_look(objs[n], name, look, px, ao=ao)
    for n, at in (("tooth_11_enamel", (0, -3.0, -5.0)), ("tooth_11_dentin", (0, -2.9, -CROWN_LEN - 0.2)), ("holder_training_block", (-3, -5.5, -16)),
                  ("environment_adjacent_teeth", (-8.6, -3.0, -5.0))):
        rl.helper(n + "_label", objs[n], at, subs["Anatomy"] if n.startswith("tooth") else subs["Environment"])

    review = "draft, not clinically reviewed"
    for name, o in objs.items():  # doc 07 anatomy metadata (kept in the .blend; the add-on exports without extras)
        o["review_status"] = review
        o["source_ref"] = UNVERIFIED if name.startswith(("instrument", "holder")) else CSV_SRC
    return scene, pkg, objs


def sourced(value, unit, source=UNVERIFIED):
    return {"value": value, "unit": unit, "source": source}


def write_provenance(objs):
    tris = {n: tri_count(o) for n, o in sorted(objs.items())}
    prov = {
        "package": PKG_ID,
        "status": "draft, not clinically reviewed",
        "geometry": "ILLUSTRATIVE procedural geometry (lofted tooth, flattened crown and baked textures are visual only), not CT/micro-CT derived. "
                    "Shape functions ported from Simulations/unity/.../Endo/Scripts/ToothData.cs PatientTooth using the dataset means "
                    "(no random patient). Not for clinical use.",
        "generator": "Simulations/pipeline/blender/assets/build_endo_root_canal.py",
        "units": "metres in the glb (+Y up, glTF); values below in mm",
        "tooth": {
            "type": "Maxillary central incisor (FDI 11 used as a label; side not modelled; labio-lingual shape is visual only)",
            "canalLength": sourced(CANAL_LEN, "mm", CSV_SRC),
            "crownLength": sourced(CROWN_LEN, "mm", CSV_SRC),
            "crownWidthMesioDistal": sourced(CROWN_W, "mm", CSV_SRC),
            "apicalCurvature": sourced(CURV_DEG, "deg", CSV_SRC),
            "apicalCanalDiameter": sourced(APICAL_D, "mm", CSV_SRC),
            "pulpChamberHalfWidth": sourced(CHAMBER_HALF_W, "mm", PROTO_SRC),
            "pulpChamberRoofDepth": sourced(round(CHAMBER_ROOF, 3), "mm", PROTO_SRC + " (0.55 x crown length)"),
            "pulpChamberFloorDepth": sourced(CHAMBER_FLOOR, "mm", PROTO_SRC + " (crown length + 1.5)"),
            "canalRadiusAtFloor": sourced(CANAL_R_AT_FLOOR, "mm", PROTO_SRC),
            "enamelThickness": {"value": "1.0 at incisal edge -> 0.15 at CEJ (linear)", "unit": "mm", "source": PROTO_SRC},
            "rootTipBeyondApex": sourced(0.5, "mm", PROTO_SRC),
        },
        "holder": {"note": "Gum ridge with sockets and two neighbouring teeth: visual only, non-anatomical, every dimension unverified"},
        "instruments": {
            "instrument_access_bur": {
                "origin": "tip", "axis": "+Z Blender / +Y glTF from tip to shank",
                "headDiameter": sourced(BUR_HEAD_D, "mm"), "headLength": sourced(BUR_HEAD_LEN, "mm"),
                "shankDiameter": sourced(BUR_SHANK_D, "mm"), "overallLength": sourced(BUR_LEN, "mm"),
                "note": "Head size from EndoTwin.BurRadiusMm (game value); shank believed ISO 1797 FG 1.6 mm, not checked",
            },
            "instrument_kfile_15": {
                "origin": "tip", "isoSize": KFILE_ISO,
                "tipDiameter": sourced(KFILE_TIP_D, "mm"), "taper": sourced(KFILE_TAPER, "mm/mm"),
                "cuttingLength": sourced(KFILE_FLUTE, "mm"), "lengthTipToHandle": sourced(KFILE_LEN, "mm"),
                "handleLength": sourced(HANDLE_LEN, "mm"), "handleDiameter": sourced(HANDLE_D, "mm"),
                "flutePitch": sourced(KFILE_PITCH, "mm"),
                "note": "ISO 3630-1 convention (size/100 tip, 0.02 taper, 16 mm cutting part) as in InstrumentRig.cs; "
                        "standard text not consulted. Twisted square blank and handle are visual only",
            },
            "instrument_gutta_percha_30": {
                "origin": "tip", "isoSize": GP_ISO,
                "tipDiameter": sourced(GP_TIP_D, "mm"), "taper": sourced(GP_TAPER, "mm/mm"),
                "length": sourced(GP_LEN, "mm"),
                "note": "Standardised point convention (believed ISO 6877); not checked",
            },
        },
        "materials": {n: {"baseColorSrgb": list(c), "metallic": m, "roughnessDry": rd, "roughnessWet": rw,
                          "inGlb": "wet" if n in WET else "dry", "source": f"{note}; roughness is a visual choice, not measured optics"}
                      for n, (c, m, rd, rw, note) in MATERIALS.items()},
        "triangles": {**tris, "total": sum(tris.values())},
        "blender": bpy.app.version_string,
    }
    with open(os.path.join(PKG_DIR, "provenance.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(prov, f, indent=2)
        f.write("\n")
    print("[build] triangles:", json.dumps(prov["triangles"]))


def main():
    scene, pkg, objs = build_scene()
    sc.export(scene, pkg, PKG_ID, BLEND)
    write_provenance(objs)
    tools = ("instrument_access_bur", "instrument_handpiece", "instrument_kfile_15", "instrument_gutta_percha_30")
    tooth = ("tooth_11_enamel", "tooth_11_dentin", "tooth_11_pulp_chamber", "tooth_11_canal")
    jaw = ("holder_training_block", "environment_adjacent_teeth")
    sc.render_previews(scene, objs, [
        ("root_canal_overview.png", (-22, -62, 24), (4, 0, -5), (), (), 0),
        ("root_canal_section.png", (0, -85, -11), (0, 0, -11), tools + jaw, tooth, 0),
        ("instruments.png", (14, -95, 30), (14, 0, 22), tooth + jaw, (), 0),
    ], "endo", env=rl.studio_env())
    print("[build] done")


if __name__ == "__main__":
    main()
