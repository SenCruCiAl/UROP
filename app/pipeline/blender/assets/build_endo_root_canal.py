"""Build the endo.root-canal-access asset package content with Blender (headless, deterministic).

Run (from the repo root):
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" -b --factory-startup \
      --python app/pipeline/blender/assets/build_endo_root_canal.py

Writes:
  app/pipeline/blender/assets/endo_root_canal_access.blend      source scene (input of the export add-on)
  content/endo.root-canal-access/endo.root-canal-access.glb     via app/pipeline/blender/surgiflow_export.py
  content/endo.root-canal-access/export-info.json               (add-on)
  content/endo.root-canal-access/provenance.json                sources, dimensions, triangle counts, materials
  docs/images/assets/endo_*.png                                 preview renders

Draft, not clinically reviewed. Geometry is ILLUSTRATIVE (a solid of revolution driven by the dataset means used by the
Unity prototype ToothData.cs), not CT-derived. Every number below carries a source or 'unverified' (docs/review-queue.md).
Units: millimetres in this file, converted to metres (MM) when meshes are built. Blender is Z up; the glTF export is +Y up.
"""
from __future__ import annotations

import json
import math
import os
import sys

import bmesh
import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
PKG_ID = "endo.root-canal-access"
CONTENT = os.path.join(ROOT, "content")
PKG_DIR = os.path.join(CONTENT, PKG_ID)
IMG_DIR = os.path.join(ROOT, "docs", "images", "assets")
BLEND = os.path.join(HERE, "endo_root_canal_access.blend")
MM = 0.001
SEGS = 48  # ring resolution of the tooth (visual choice)

UNVERIFIED = "unverified"
CSV_SRC = ("intro-root-canal-game/data/root_canal_anatomy.csv row 1 (Maxillary central incisor), secondary source: "
           "researchgate.net root-canal-length-of-the-anterior-upper-teeth tbl2_322572259; same values as ToothSpec.Library[0]")
PROTO_SRC = "unity/SurgiFlowDST/Assets/SurgiFlow/Endo/Scripts/ToothData.cs PatientTooth (game value, CLINICIAN-REVIEW, review-queue #2/#3)"

# ---------------------------------------------------------------- tooth (ToothSpec.Library[0], means, no random patient)
# CLINICIAN-REVIEW: secondary-source means; review-queue #1
CANAL_LEN = 21.8      # mm, incisal reference to radiographic apex (CSV mean_length_mm)
CROWN_LEN = 10.5      # mm (CSV crown_length_mm)
CROWN_W = 8.5         # mm mesio-distal (CSV crown_width_mm); the model is round in section, labio-lingual not modelled
CURV_DEG = 5.0        # deg apical curvature (CSV curvature_deg)
APICAL_D = 0.40       # mm apical canal diameter (CSV apical_diameter_mm)
# CLINICIAN-REVIEW: prototype game values (ToothData.cs), illustrative; review-queue #3
CHAMBER_HALF_W = 1.7
CHAMBER_ROOF = CROWN_LEN * 0.55
CHAMBER_FLOOR = CROWN_LEN + 1.5
CANAL_R_AT_FLOOR = 0.55
CURVE_START = CHAMBER_FLOOR + 0.55 * (CANAL_LEN - CHAMBER_FLOOR)
ROOT_TIP = CANAL_LEN + 0.5    # the prototype's outer root surface closes 0.5 mm past the canal end
# Training block (non-anatomical holder). Values mirror ToothModel.cs BoneHalfWidth / BoneBelowApex; block depth is a visual choice.
BLOCK_HALF_W = 9.5
BLOCK_HALF_D = 6.0
BLOCK_TOP = CROWN_LEN + 1.5
BLOCK_BOTTOM = CANAL_LEN + 2.4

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
}
WET = {"mat_pulp"}  # tissue that is wet in the default (opened) state; the glb carries this roughness


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def make_material(name):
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
    return {"tooth_11_enamel": enamel, "tooth_11_dentin": dentin_outer + cavity_up,
            "tooth_11_pulp_chamber": chamber, "tooth_11_canal": canal_p}


def build_holder(mat, col):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        x, y, z = v.co
        v.co = (x * 2 * BLOCK_HALF_W * MM, y * 2 * BLOCK_HALF_D * MM,
                -lerp(BLOCK_TOP, BLOCK_BOTTOM, 0.5 - z) * MM)
    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=1.0 * MM, segments=3, affect="EDGES", profile=0.5)
    me = bpy.data.meshes.new("holder_training_block")
    bm.to_mesh(me)
    bm.free()
    return add_object("holder_training_block", me, [mat], col, smooth=False)


# ---------------------------------------------------------------- build instruments (origin at the tip, shaft along +Z)
def ring_list(z_r_pairs):
    """[(z, r)] listed top -> tip so the outer surface goes 'down' (outward normals)."""
    return [(r, -z) for z, r in z_r_pairs]  # loft's z_of(d) = -d gives back z


def build_bur(mats, col, loc):
    rb, rs = BUR_HEAD_D / 2, BUR_SHANK_D / 2
    prof = [(BUR_LEN, 0.0), (BUR_LEN, rs), (BUR_HEAD_LEN + 0.3, rs), (BUR_HEAD_LEN, rb), (0.9, rb),
            (0.55, rb * 0.9), (0.25, rb * 0.62), (0.08, 0.3), (0.0, 0.0)]
    me = loft("instrument_access_bur", ring_list(prof), 24)
    return add_object("instrument_access_bur", me, mats, col, loc,
                      mat_index=lambda p: 1 if p.center.z <= (BUR_HEAD_LEN + 0.1) * MM else 0)


def build_kfile(mats, col, loc):
    def r(z):
        return (KFILE_TIP_D + KFILE_TAPER * min(z, KFILE_FLUTE)) / 2

    hr = HANDLE_D / 2
    top = KFILE_LEN + HANDLE_LEN
    prof = [(top, 0.0), (top, hr * 0.85), (top - 0.4, hr), (KFILE_LEN + 0.4, hr), (KFILE_LEN, hr * 0.85),
            (KFILE_LEN, r(KFILE_FLUTE))]
    flute_rings = [(z, r(z)) for z in frange(KFILE_FLUTE, 0.15, 0.2)]
    # round shank + handle shell, and a twisted square fluted shell; two closed shells meeting at the 16 mm join (visual)
    upper = loft("kfile_upper_tmp", ring_list(prof + [(KFILE_FLUTE, r(KFILE_FLUTE)), (KFILE_FLUTE, 0.0)]), 8)
    flute = loft("kfile_flute_tmp", ring_list([(KFILE_FLUTE, 0.0)] + flute_rings + [(0.0, 0.0)]),
                 8, square=True, twist=lambda z: 2 * math.pi * z / KFILE_PITCH)
    me = bpy.data.meshes.new("instrument_kfile_15")
    bm = bmesh.new()
    bm.from_mesh(upper)
    bm.from_mesh(flute)
    bm.to_mesh(me)
    bm.free()
    for tmp in (flute, upper):
        bpy.data.meshes.remove(tmp)
    return add_object("instrument_kfile_15", me, mats, col, loc,
                      mat_index=lambda p: 1 if p.center.z >= (KFILE_LEN - 0.01) * MM else 0)


def build_gp(mat, col, loc):
    def r(z):
        return (GP_TIP_D + GP_TAPER * z) / 2

    prof = [(GP_LEN, 0.0), (GP_LEN, r(GP_LEN) * 0.9)] + [(z, r(z)) for z in frange(GP_LEN - 0.1, 0.1, 0.5)] + [(0.0, 0.0)]
    me = loft("instrument_gutta_percha_30", ring_list(prof), 16)
    return add_object("instrument_gutta_percha_30", me, [mat], col, loc)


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
    for name, prof in tooth_profiles().items():
        objs[name] = add_object(name, loft(name, prof, SEGS, x_off=centerline_x), [mats[tooth_mat[name]]], subs["Anatomy"])
    objs["holder_training_block"] = build_holder(mats["mat_holder_gum"], subs["Environment"])
    objs["instrument_access_bur"] = build_bur([mats["mat_steel"], mats["mat_bur_head"]], subs["Instruments"], (14 * MM, 0, 2 * MM))
    objs["instrument_kfile_15"] = build_kfile([mats["mat_steel"], mats["mat_handle_iso_15"]], subs["Instruments"], (20 * MM, 0, 2 * MM))
    objs["instrument_gutta_percha_30"] = build_gp(mats["mat_gutta_percha"], subs["Instruments"], (26 * MM, 0, 2 * MM))

    review = "draft, not clinically reviewed"
    for name, o in objs.items():  # doc 07 anatomy metadata (kept in the .blend; the add-on exports without extras)
        o["review_status"] = review
        o["source_ref"] = UNVERIFIED if name.startswith(("instrument", "holder")) else CSV_SRC
    return scene, pkg, objs


def export(scene, pkg):
    sys.path.insert(0, os.path.join(ROOT, "app", "pipeline", "blender"))
    import surgiflow_export  # our add-on: validation + glb export + export-info.json

    surgiflow_export.register()
    pkg.surgiflow.is_package = True
    scene.surgiflow.export_dir = CONTENT
    scene.surgiflow.max_tris_object = 20_000          # doc 07: instruments 5-20k, hero anatomy 20-60k
    scene.surgiflow.max_tris_collection = 150_000     # doc 07: headset/tablet scene budget
    os.makedirs(PKG_DIR, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    issues = surgiflow_export.validate_scene(bpy.context)
    for lvl, msg in issues:
        print(f"[build] {lvl}: {msg}")
    if any(lvl == "ERROR" for lvl, _ in issues):
        raise SystemExit("validation failed")
    res = bpy.ops.surgiflow.export()
    if res != {"FINISHED"}:
        raise SystemExit(f"export failed: {res}")


def sourced(value, unit, source=UNVERIFIED):
    return {"value": value, "unit": unit, "source": source}


def write_provenance(objs):
    tris = {n: tri_count(o) for n, o in sorted(objs.items())}
    prov = {
        "package": PKG_ID,
        "status": "draft, not clinically reviewed",
        "geometry": "ILLUSTRATIVE procedural geometry (solid of revolution, round cross-section), not CT/micro-CT derived. "
                    "Shape functions ported from unity/.../Endo/Scripts/ToothData.cs PatientTooth using the dataset means "
                    "(no random patient). Not for clinical use.",
        "generator": "app/pipeline/blender/assets/build_endo_root_canal.py",
        "units": "metres in the glb (+Y up, glTF); values below in mm",
        "tooth": {
            "type": "Maxillary central incisor (FDI 11 used as a label; side and labio-lingual shape not modelled)",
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
        "holder": {
            "note": "Non-anatomical training block, not jaw or gingiva geometry",
            "halfWidth": sourced(BLOCK_HALF_W, "mm", "ToothModel.cs BoneHalfWidth (visual)"),
            "halfDepth": sourced(BLOCK_HALF_D, "mm", "visual choice"),
            "topBelowIncisal": sourced(BLOCK_TOP, "mm", "ToothModel.cs bone crest = crown length + 1.5 (visual)"),
            "bottomBelowIncisal": sourced(BLOCK_BOTTOM, "mm", "ToothModel.cs BoneBelowApex = apex + 2.4 (visual)"),
        },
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


def render_previews(scene, objs):
    os.makedirs(IMG_DIR, exist_ok=True)
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 800
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("preview_world")
    world.color = (0.18, 0.19, 0.21)
    scene.world = world
    scene.view_settings.view_transform = "Standard"

    def light(name, loc, energy):
        ld = bpy.data.lights.new(name, "AREA")
        ld.energy, ld.size = energy, 0.05
        lo = bpy.data.objects.new(name, ld)
        lo.location = loc
        scene.collection.objects.link(lo)
        aim(lo, (0, 0, -0.011))

    def aim(o, target):
        from mathutils import Vector
        d = Vector(target) - o.location
        o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()

    light("key", (0.06, -0.08, 0.06), 0.12)
    light("fill", (-0.08, -0.04, 0.02), 0.05)
    light("rim", (0.0, 0.08, 0.05), 0.06)
    cam_data = bpy.data.cameras.new("preview_cam")
    cam_data.clip_start, cam_data.lens = 0.001, 60
    cam = bpy.data.objects.new("preview_cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def shot(fname, loc, target, hide=(), cut=False):
        for n, o in objs.items():
            o.hide_render = n in hide
        cutter = None
        if cut:  # sectioned teaching view: boolean-cut a copy of the scene's front half (render only, after export)
            cutter = bpy.data.objects.new("section_cutter", bpy.data.meshes.new("section_cutter"))
            bm = bmesh.new()
            bmesh.ops.create_cube(bm, size=0.1)
            bmesh.ops.translate(bm, verts=bm.verts, vec=(0, -0.05, 0))
            bm.to_mesh(cutter.data)
            bm.free()
            scene.collection.objects.link(cutter)
            cutter.hide_render = True
            for n in ("tooth_11_enamel", "tooth_11_dentin", "tooth_11_pulp_chamber", "tooth_11_canal"):
                mod = objs[n].modifiers.new("section", "BOOLEAN")
                mod.operation, mod.object, mod.solver = "DIFFERENCE", cutter, "EXACT"
        cam.location = loc
        aim(cam, target)
        scene.render.filepath = os.path.join(IMG_DIR, fname)
        bpy.ops.render.render(write_still=True)
        if cut:
            for n in ("tooth_11_enamel", "tooth_11_dentin", "tooth_11_pulp_chamber", "tooth_11_canal"):
                objs[n].modifiers.remove(objs[n].modifiers["section"])
            bpy.data.objects.remove(cutter)

    shot("endo_root_canal_overview.png", (0.075, -0.14, 0.055), (0.013, 0, 0.008))
    shot("endo_root_canal_section.png", (0.0, -0.085, -0.011), (0.0, 0, -0.011),
         hide=("instrument_access_bur", "instrument_kfile_15", "instrument_gutta_percha_30", "holder_training_block"), cut=True)
    shot("endo_instruments.png", (0.02, -0.11, 0.03), (0.02, 0, 0.019),
         hide=("tooth_11_enamel", "tooth_11_dentin", "tooth_11_pulp_chamber", "tooth_11_canal", "holder_training_block"))


def main():
    scene, pkg, objs = build_scene()
    export(scene, pkg)
    write_provenance(objs)
    render_previews(scene, objs)
    print("[build] done")


if __name__ == "__main__":
    main()
