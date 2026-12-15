"""Simulation 1 (complexity 1): peripheral IV cannulation of the cephalic vein, forearm tissue pad.

Format: single percutaneous needle insertion into one superficial target (vein lumen).
Run: blender -b --factory-startup --python Simulations/pipeline/blender/assets/build_sim_iv_cannulation.py
Draft, not clinically reviewed. ILLUSTRATIVE layered forearm segment (tapered ellipse, near-straight vein), not imaging-derived.
Axes (mm): x along the forearm (-x = proximal: the tourniquet side, and where the needle points), y across, z up; skin
surface at z = 0 above the entry site.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import realism as rl  # noqa: E402
import sim_common as sc  # noqa: E402

PKG = "vasc.iv-cannulation-forearm"
BLEND = os.path.join(sc.HERE, "sim_iv_cannulation.blend")

SRC_SKIN = "Forearm full-thickness skin ~1.68-1.73 mm, very high-frequency ultrasound, Chinese adults (QIMS, qims.amegroups.org/article/view/137923)"
SRC_SUBCUT = "Arm subcutaneous tissue 10.77 +/- 5.62 mm, pooled review table (PMC6822791 Tab1); arm, not forearm; indicative only"
SRC_VEIN = "Cephalic vein diameter ~0.37 cm, depth ~0.19 cm, preoperative ultrasound mapping n=114 (PMC7427647 table 5); age range not stated"
SRC_20G = "20G peripheral IV catheter OD 1.1 mm x 32 mm, pink (Vygon Biovalve Safe catalogue; BD Insyte 20G OD 1.092 mm)"

# CLINICIAN-REVIEW: secondary-source means, see Project Info/review-queue.md (IV cannulation)
SKIN = 1.70
SUBCUT = 10.77
VEIN_D = 3.7
VEIN_DEPTH = 1.9          # skin surface to the vein's superficial wall (assumed meaning of 'depth')
VEIN_WALL = 0.3           # unverified, visual
# Forearm segment, unverified and visual: half width and half height at the two ends, linear taper toward the wrist.
X0, X1 = -85.0, 75.0      # proximal and distal end
HALF_W, HALF_H = (44.0, 33.0), (33.0, 26.0)
SITE_X = 22.0             # entry site
TOURNIQUET_X = -40.0      # unverified, visual
CATH_OD, CATH_LEN = 1.1, 32.0
NEEDLE_PROTRUDE = 1.5     # unverified, visual: bevel beyond the catheter tip
HUB_LEN, HUB_D = 12.0, 6.0  # unverified, visual
INSERT_ANGLE = 20.0       # to the skin; unverified: commonly taught low angle; no source retrieved




def taper(x):
    """(half width, half height) of the forearm at x."""
    t = (x - X0) / (X1 - X0)
    return sc.lerp(HALF_W[0], HALF_W[1], t), sc.lerp(HALF_H[0], HALF_H[1], t)


BASE_Z = -2 * taper(SITE_X)[1]                                           # the underside rests flat at this height
SLOPE = math.degrees(math.atan(2 * (HALF_H[0] - HALF_H[1]) / (X1 - X0)))  # fall of the skin toward the wrist


def skin_z(x, y):
    """Nominal skin height on the upper side."""
    a, b = taper(x)
    return BASE_Z + b + b * math.sqrt(1 - (y / a) ** 2)


def vein_y(x):
    return 2.5 * math.sin(x / 60.0)   # gentle visual meander; nearly straight, so its convex contact hull fits closely


def vein_points():
    return [(x, vein_y(x), skin_z(x, vein_y(x)) - VEIN_DEPTH - VEIN_D / 2) for x in (sc.lerp(X0 + 0.5, X1 - 0.5, k / 60) for k in range(61))]


def arm_ring(x, inset, n, relief=False):
    """Ellipse ring inset mm below the skin; vertices crowd toward the top, where the vein and the needle are."""
    a, b = taper(x)
    out = []
    for k in range(n):
        t = k / n
        th = 2 * math.pi * t - 0.72 * math.sin(2 * math.pi * t)
        y, z = (a - inset) * math.sin(th), BASE_Z + b + (b - inset) * math.cos(th)
        if relief and math.cos(th) > 0:
            bulge = 0.45 * math.exp(-((y - vein_y(x)) / 2.3) ** 2)                     # filled vein under the skin
            band = -0.9 * math.exp(-((x - TOURNIQUET_X) / 11.0) ** 4)                  # skin pressed in by the tourniquet
            z += (bulge + band) * math.cos(th)
        out.append((x, y, z))
    return out


def arm_layer(name, outer, inner, nx, n, relief=False):
    """Shell between two insets (solid when inner is None), UV-mapped: u along the arm, v around it (inside: a thin strip)."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")

    def add(ring):
        return [bm.verts.new(Vector(p) * sc.MM) for p in ring]

    def skin(rings, us, v0, v1):
        for (ra, ua), (rb, ub) in zip(zip(rings, us), zip(rings[1:], us[1:])):
            for j in range(n):
                f = bm.faces.new((ra[j], ra[(j + 1) % n], rb[(j + 1) % n], rb[j]))
                for lp, (u, t) in zip(f.loops, ((ua, j), (ua, j + 1), (ub, j + 1), (ub, j))):
                    # half a turn of offset puts the seam on the underside
                    tt = ((t + n / 2) / n) % 1.0 if j != n // 2 - 1 or t != j + 1 else 1.0
                    lp[uv].uv = (u, sc.lerp(v0, v1, tt))
    xs = [sc.lerp(X0, X1, i / nx) for i in range(nx + 1)]
    us = [i / nx for i in range(nx + 1)]
    out = [add(arm_ring(x, outer, n, relief)) for x in xs]
    skin(out, [0.005 + 0.99 * u for u in us], 0.0, 0.80)
    ends = [(out[0], X0, 0.82), (out[-1], X1, 0.91)]
    depth = outer + 60 if inner is None else inner
    inn = []
    for ring, x, v0 in ends:
        steps = [ring]
        if inner is None:  # cap: concentric rings to the centre, so the cut muscle has texture
            for f in (0.75, 0.5, 0.25, 0.04):
                c = Vector((x, 0, BASE_Z + taper(x)[1]))
                steps.append([bm.verts.new((c + (Vector(p) - c) * f) * sc.MM) for p in arm_ring(x, outer, n)])
        else:
            steps.append(add(arm_ring(x, depth, n)))
            inn.append(steps[-1])
        for ra, rb in zip(steps, steps[1:]):
            for j in range(n):
                bm.faces.new((ra[j], ra[(j + 1) % n], rb[(j + 1) % n], rb[j]))
        if inner is None:
            bm.faces.new(steps[-1])
        # End faces: planar map of the cross-section into its own corner of the texture.
        seen = {f for r in steps[1:] for v in r for f in v.link_faces}
        for f in seen:
            for lp in f.loops:
                p = lp.vert.co / sc.MM
                lp[uv].uv = ((p.y + 45) / 100 + (0.0), v0 + (p.z - BASE_Z) / 68 * 0.085)
    if inner is not None:
        skin(inn, [0.005, 0.995], 0.805, 0.815)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return sc._mesh_from_bm(name, bm)


def build():
    scene, pkg, subs = sc.new_scene(PKG)
    A, I, E = subs["Anatomy"], subs["Instruments"], subs["Environment"]
    m = {
        "vein": sc.material("mat_vein_wall", (0.33, 0.36, 0.58), roughness=0.3),
        "blood": sc.material("mat_venous_blood", (0.36, 0.02, 0.05), roughness=0.15),
        "steel": sc.material("mat_steel", (0.82, 0.83, 0.84), metallic=1.0, roughness=0.2),
        "cath": sc.material("mat_catheter", (0.93, 0.94, 0.97), roughness=0.15, alpha=0.45),
        "hub": sc.material("mat_hub_pink_20g", (0.93, 0.45, 0.62), roughness=0.3),
        "clear": sc.material("mat_clear_plastic", (0.90, 0.94, 0.97), roughness=0.05, alpha=0.30),
        "white": sc.material("mat_white_plastic", (0.93, 0.93, 0.92), roughness=0.45),
        "buckle": sc.material("mat_tourniquet_clip", (0.12, 0.13, 0.15), roughness=0.4),
    }
    plain = sc.material("mat_unbaked", (0.8, 0.8, 0.8))
    objs = {}
    for name, outer, inner, nx, n, relief in (
            ("forearm_skin", 0.0, SKIN, 130, 112, True), ("forearm_subcutaneous", SKIN, SKIN + SUBCUT, 48, 96, False),
            ("forearm_muscle_layer", SKIN + SUBCUT, None, 40, 80, False)):
        objs[name] = sc.obj(name, arm_layer(name, outer, inner, nx, n, relief), [plain], A)
        rl.crisp(objs[name], 50)
    pts = vein_points()
    objs["forearm_vein_cephalic"] = sc.obj("forearm_vein_cephalic", sc.tube("v", pts, [VEIN_D / 2] * len(pts), 32), [m["vein"]], A)
    objs["forearm_vein_lumen"] = sc.obj("forearm_vein_lumen", sc.tube("l", pts, [VEIN_D / 2 - VEIN_WALL] * len(pts), 32), [m["blood"]], A)

    # Instruments: origin at the tip, shaft rising back toward the wrist at INSERT_ANGLE to the sloping skin. The catheter
    # is a child of the needle: they go in together, then the catheter alone slides off along its axis.
    rot = Matrix.Rotation(math.radians(-(INSERT_ANGLE - SLOPE)), 4, "Y")

    def placed(name, parts):
        return rl.multi(name, parts, I, rot)
    hub0 = NEEDLE_PROTRUDE + CATH_LEN
    back = hub0 + HUB_LEN
    needle = placed("instrument_iv_needle_20g", [
        (rl.bevelled_needle(0.4, 0.26, back + 6), m["steel"]),
        (rl.turned("hub", [(back - 1, 2.0), (back + 0.5, 2.0), (back + 0.5, 3.6), (back + 2.5, 3.6), (back + 2.5, 2.7), (back + 5, 2.7)]), m["white"]),
        (rl.turned("chamber", [(back + 5, 2.6), (back + 6, 2.9), (back + 20, 2.9), (back + 21, 2.6)]), m["clear"]),
        (rl.turned("plug", [(back + 21, 2.9), (back + 22, 3.1), (back + 25, 3.1), (back + 25.6, 2.7)]), m["white"]),
        (sc.box("grip_plate", (5, 14, 1.4), (back + 1.6, 0, 0), bevel=0.5), m["white"]),
    ])
    z0 = 0.4  # shaft axis above the needle's point (the point is the lowest edge of the bevel)
    wings = [sc.box("wing", (9.0, 9.5, 1.1), (hub0 + 5.0, s * 7.2, 0), bevel=0.5) for s in (-1, 1)]
    parts = [
        (rl.turned("tube", [(0, 0.46), (1.6, CATH_OD / 2), (CATH_LEN, CATH_OD / 2)], 24), m["cath"]),
        (rl.turned("hub", [(CATH_LEN - 1.5, 0.8), (CATH_LEN, 1.5), (CATH_LEN + 2.5, 2.2), (CATH_LEN + 4, HUB_D / 2 * 0.85), (CATH_LEN + HUB_LEN - 2, HUB_D / 2 * 0.9),
                        (CATH_LEN + HUB_LEN - 2, HUB_D / 2), (CATH_LEN + HUB_LEN - 0.2, HUB_D / 2), (CATH_LEN + HUB_LEN, HUB_D / 2 - 0.2)]), m["hub"]),
    ]
    for w in wings:
        w.transform(Matrix.Translation((-NEEDLE_PROTRUDE * sc.MM, 0, 0)))
        parts.append((w, m["hub"]))
    cath = placed("instrument_iv_catheter_20g", parts)
    needle.location = Vector((SITE_X, vein_y(SITE_X), 6.0)) * sc.MM  # hovering above the entry site
    cath.parent = needle
    cath.location = rot @ (Vector((NEEDLE_PROTRUDE, 0, z0)) * sc.MM)
    for name, o in (("instrument_iv_needle_20g", needle), ("instrument_iv_catheter_20g", cath)):
        rl.helper(name + "_axis", o, rot @ Vector((20, 0, 0)), I)
        objs[name] = o

    # Tourniquet: webbing strap pressed into the arm, with a clip. Drapes: hand and upper arm covered (cloth simulation).
    def strap(x, out, n=96):
        return [(x, p[1] * (1 + out / taper(x)[0]), p[2] + out * (p[2] - BASE_Z - taper(x)[1]) / taper(x)[1]) for p in arm_ring(x, 0, n)]
    tx = TOURNIQUET_X
    rings = [strap(tx + dx, o) for dx, o in ((-10, 0.0), (-10, 0.9), (-9.3, 1.2), (9.3, 1.2), (10, 0.9), (10, 0.0))]
    objs["environment_tourniquet"] = sc.obj("environment_tourniquet", rl.loft("band", rings, caps=False), [plain], E)
    rl.crisp(objs["environment_tourniquet"])
    cz = skin_z(tx, 14)
    clip = sc.join_meshes("clip", [sc.box("c", (24, 15, 4.5), (0, 0, 0), bevel=1.2), sc.box("b", (17, 4, 2), (0, 5.0, 2.6), bevel=0.7)])
    clip.transform(Matrix.Translation(Vector((tx, 15, cz + 2.0)) * sc.MM) @ Matrix.Rotation(-math.asin(14 / taper(tx)[0]) * 0.8, 4, "X"))
    objs["environment_tourniquet_clip"] = sc.obj("environment_tourniquet_clip", clip, [m["buckle"]], E)
    rl.crisp(objs["environment_tourniquet_clip"])

    def body():  # the limb as the cloth feels it: upper arm side and a resting hand, hidden under the drapes
        arm = sc.tube("arm", [(x, 0, BASE_Z + taper(x)[1]) for x in (-190, -180, X0, X1, 95, 104)],
                      [(20, 30), (36, 46), taper(X0)[::-1], taper(X1)[::-1], (20, 28), (14, 24)], 64, ref=(0, 0, 1))
        hand = sc.ellipsoid("hand", (50, 40, 17), (128, 0, BASE_Z + 17))
        return [arm, hand, sc.box("table", (700, 600, 10), (0, 0, BASE_Z - 5))]
    sheets = []
    for k, (edge, far, hem) in enumerate(((-62.0, -232.0, -70.0), (50.0, 214.0, 58.0))):
        lo, hi = min(edge, far), max(edge, far)

        def start(x, y):
            xx = min(max(x, -180), 95)
            a, b = taper(min(max(xx, X0), X1))
            return max(BASE_Z + 8, BASE_Z + b + (b + 0) * math.sqrt(max(0.0, 1 - (y / (a + 12)) ** 2))) + 1.6
        sheets.append(rl.drape(f"sheet{k}", (hi - lo, 260), ((lo + hi) / 2, 0), 3.0, start, body()))
    fab = rl.fabric("drape_fabric", (0.20, 0.47, 0.52))
    objs["environment_drape"] = sc.obj("environment_drape", sc.join_meshes("drapes", sheets), [fab], E)
    pad = rl.fabric("underpad_fabric", (0.80, 0.86, 0.90))
    objs["environment_table"] = sc.obj("environment_table", sc.box("tb", (480, 360, 10), (0, 0, BASE_Z - 5.2), bevel=3), [pad], E)
    rl.planar_uv(objs["environment_table"])

    skin = objs["forearm_skin"]
    rl.set_mask(skin, "mask_vein", lambda x, y, z: math.exp(-((y - vein_y(x)) / 1.9) ** 2) if z > BASE_Z + taper(x)[1] else 0.0)
    rl.set_mask(skin, "mask_red", lambda x, y, z: 0.35 * math.exp(-((abs(x - TOURNIQUET_X) - 12) / 4.0) ** 2))
    rl.bake_look(skin, "forearm_skin", lambda n: rl.skin_look(n, vein="mask_vein", red="mask_red"), 2048, uv=False)
    rl.bake_look(objs["forearm_subcutaneous"], "forearm_fat", rl.fat_look, 2048, uv=False)
    rl.bake_look(objs["forearm_muscle_layer"], "forearm_muscle", rl.muscle_look, 2048, uv=False)
    rl.bake_look(objs["environment_tourniquet"], "tourniquet", rl.webbing_look, 1024)

    # The lumen's point is also the target arrow: on the skin right above the vein, where the tip has to be placed.
    for name, at in (("forearm_vein_lumen", (SITE_X, vein_y(SITE_X), skin_z(SITE_X, vein_y(SITE_X)) + 0.4)), ("forearm_skin", (2, -26, skin_z(2, -26))),
                     ("forearm_vein_cephalic", (-16, vein_y(-16), skin_z(-16, vein_y(-16)))), ("forearm_subcutaneous", (30, -24, skin_z(30, -24) - 6)),
                     ("forearm_muscle_layer", (-8, -8, BASE_Z + taper(-8)[1])), ("environment_tourniquet", (TOURNIQUET_X, -26, skin_z(TOURNIQUET_X, -26) + 1.2)),
                     ("environment_drape", (90, -10, BASE_Z + 45))):
        rl.helper(name + "_label", objs[name], at, A if name.startswith("forearm") else E)

    sources = {"forearm_skin": SRC_SKIN, "forearm_subcutaneous": SRC_SUBCUT, "forearm_vein_cephalic": SRC_VEIN,
               "forearm_vein_lumen": SRC_VEIN, "instrument_iv_catheter_20g": SRC_20G}
    sc.tag(objs, sources)
    return scene, pkg, objs


def self_check(objs):
    def top(name, x, y, tol=0.9):  # highest vertex near (x, y)
        return max(v.co.z / sc.MM for v in objs[name].data.vertices if abs(v.co.x / sc.MM - x) < 2 and abs(v.co.y / sc.MM - y) < tol)
    x, y = SITE_X, vein_y(SITE_X)
    assert abs(skin_z(x, 0)) < 1e-6, "skin must be at z = 0 above the entry site"
    vein_top = top("forearm_vein_cephalic", x, y)
    assert abs(skin_z(x, y) - vein_top - VEIN_DEPTH) < 0.2, vein_top      # vein's superficial wall depth below the skin
    assert vein_top < skin_z(x, y) - SKIN, "vein must lie below the skin layer"
    ys = [v.co.y / sc.MM for v in objs["forearm_vein_cephalic"].data.vertices if abs(v.co.x / sc.MM - x) < 1.4]
    assert abs((max(ys) - min(ys)) - VEIN_D) < 0.2, ys
    # Pushing the needle along its shaft from the skin over the vein must reach the lumen before the muscle.
    a = math.radians(INSERT_ANGLE - SLOPE)
    px, pz = x - math.cos(a) * 12, skin_z(x, y) - math.sin(a) * 12
    lumen_top = skin_z(px, vein_y(px)) - VEIN_DEPTH - VEIN_WALL
    assert lumen_top - (VEIN_D - 2 * VEIN_WALL) < pz < lumen_top, (pz, lumen_top)
    print("[check] iv cannulation geometry OK")


def procedure():
    dims = {"outerDiameter": sc.sourced(CATH_OD, "mm", SRC_20G), "catheterLength": sc.sourced(CATH_LEN, "mm", SRC_20G),
            "insertionAngle": sc.sourced(INSERT_ANGLE, "deg")}
    return {
        "schema": 1, "id": PKG,
        "title": "Peripheral IV cannulation: cephalic vein, forearm",
        "validationStatus": "draft",
        "disclaimer": "Draft, not clinically reviewed. Illustrative layered forearm segment, not imaging-derived. For training research only; not for clinical use. Metrics are descriptive and do not indicate clinical competence.",
        "anatomy": [
            {"id": "skin", "name": "Skin (epidermis + dermis)", "node": "forearm_skin", "provenance": SRC_SKIN},
            {"id": "subcutaneous", "name": "Subcutaneous tissue", "node": "forearm_subcutaneous", "provenance": SRC_SUBCUT},
            {"id": "muscle", "name": "Muscle (non-anatomical base layer)", "node": "forearm_muscle_layer", "provenance": "unverified, visual"},
            {"id": "cephalic-vein", "name": "Cephalic vein (wall)", "node": "forearm_vein_cephalic", "provenance": SRC_VEIN},
            {"id": "vein-lumen", "name": "Vein lumen", "node": "forearm_vein_lumen", "provenance": SRC_VEIN + "; wall thickness unverified"},
            {"id": "tourniquet", "name": "Tourniquet", "node": "environment_tourniquet", "provenance": "Visual only"},
            {"id": "drape", "name": "Drapes", "node": "environment_drape", "provenance": "Visual only"},
        ],
        "instruments": [
            {"id": "iv-needle-20g", "name": "Introducer needle", "node": "instrument_iv_needle_20g",
             "dimensions": {"bevelBeyondCatheter": sc.sourced(NEEDLE_PROTRUDE, "mm")}},
            {"id": "iv-catheter-20g", "name": "IV catheter 20G (pink)", "node": "instrument_iv_catheter_20g", "dimensions": dims},
        ],
        "steps": [
            {"id": "tourniquet", "title": "Apply tourniquet", "goal": "Apply the tourniquet proximal to the site so the vein fills.", "completeOn": "manual"},
            {"id": "site-prep", "title": "Select and prepare site", "goal": "Identify the cephalic vein and prepare the skin over it.", "completeOn": "manual"},
            {"id": "venepuncture", "title": "Venepuncture", "goal": "Insert the needle at a low angle until its tip enters the vein lumen.",
             "instruments": ["iv-needle-20g", "iv-catheter-20g"], "completeOn": {"event": "vein_entered"}},
            {"id": "advance-catheter", "title": "Advance catheter", "goal": "Advance the catheter off the needle into the vein and withdraw the needle.",
             "instruments": ["iv-catheter-20g"], "completeOn": "manual"},
            {"id": "release-secure", "title": "Release and secure", "goal": "Release the tourniquet and secure the catheter.", "completeOn": "manual"},
        ],
        "errors": [
            {"id": "deep-overshoot", "name": "Needle too deep",
             "definition": "The needle tip enters forearm_muscle_layer (passed through the vein or missed it deep). Geometric contact, no force model.",
             "event": "muscle_entered"},
        ],
        "metrics": [
            {"id": "step-duration", "name": "Time per step", "unit": "s", "definition": "Time from step start to completion, per step.",
             "source": "Descriptive measure; no reference value (Literature & Research/architecture/10 section 5)"},
            {"id": "skin-punctures", "name": "Skin punctures", "unit": "count", "definition": "Number of times a needle tip entered forearm_skin.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "count", "event": "skin_punctured"}},
            {"id": "deep-overshoots", "name": "Deep overshoots", "unit": "count", "definition": "Number of muscle_entered events.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "count", "event": "muscle_entered"}},
            {"id": "max-lumen-depth", "name": "Maximum travel inside the vein lumen", "unit": "mm",
             "definition": "Largest distance the tip travelled inside forearm_vein_lumen before leaving it.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "max", "event": "lumen_exited", "field": "maxDepthMm"}},
        ],
        "zones": [
            {"node": "forearm_skin", "enterEvent": "skin_punctured"},
            {"node": "forearm_vein_lumen", "enterEvent": "vein_entered", "exitEvent": "lumen_exited"},
            {"node": "forearm_muscle_layer", "enterEvent": "muscle_entered"},
        ],
    }


def main():
    scene, pkg, objs = build()
    self_check(objs)
    sc.export(scene, pkg, PKG, BLEND)
    sc.write_json(PKG, "procedure.json", procedure())
    sc.write_provenance(PKG, objs, {
        "geometry": "ILLUSTRATIVE tapered forearm segment with tissue layers, a swept vein, procedural baked textures and cloth-simulated drapes; not imaging-derived. Not for clinical use.",
        "generator": "Simulations/pipeline/blender/assets/build_sim_iv_cannulation.py",
        "units": "metres in the glb (+Y up, glTF); values below in mm",
        "dimensions": {
            "skinThickness": sc.sourced(SKIN, "mm", SRC_SKIN), "subcutaneousThickness": sc.sourced(SUBCUT, "mm", SRC_SUBCUT),
            "veinDiameter": sc.sourced(VEIN_D, "mm", SRC_VEIN), "veinDepth": sc.sourced(VEIN_DEPTH, "mm", SRC_VEIN),
            "veinWall": sc.sourced(VEIN_WALL, "mm"), "forearmHalfWidth": sc.sourced(list(HALF_W), "mm"), "forearmHalfHeight": sc.sourced(list(HALF_H), "mm"),
            "catheterOD": sc.sourced(CATH_OD, "mm", SRC_20G), "catheterLength": sc.sourced(CATH_LEN, "mm", SRC_20G),
            "insertionAngle": sc.sourced(INSERT_ANGLE, "deg"),
        },
    })
    env = ("environment_drape", "environment_table", "environment_tourniquet", "environment_tourniquet_clip")
    sc.render_previews(scene, objs, [
        ("overview.png", (120, -190, 150), (8, 0, -14), (), (), 0),
        ("closeup.png", (62, -62, 48), (18, 0, 0), (), (), 0),
        ("section.png", (150, -95, 45), (20, 0, -26), (*env, "instrument_iv_catheter_20g", "instrument_iv_needle_20g"), (), 0),
    ], "iv_cannulation", env=rl.studio_env())
    print("[build] done")


if __name__ == "__main__":
    main()
