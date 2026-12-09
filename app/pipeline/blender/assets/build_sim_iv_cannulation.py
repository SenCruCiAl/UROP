"""Simulation 1 (complexity 1): peripheral IV cannulation of the cephalic vein, forearm tissue pad.

Format: single percutaneous needle insertion into one superficial target (vein lumen).
Run: blender -b --factory-startup --python app/pipeline/blender/assets/build_sim_iv_cannulation.py
Draft, not clinically reviewed. ILLUSTRATIVE layered tissue pad (flat layers, straight vein), not imaging-derived.
Axes (mm): x along the forearm (+x = proximal), y across, z up; skin surface at z = 0.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix, Vector  # noqa: E402

import sim_common as sc  # noqa: E402

PKG = "vasc.iv-cannulation-forearm"
BLEND = os.path.join(sc.HERE, "sim_iv_cannulation.blend")

SRC_SKIN = "Forearm full-thickness skin ~1.68-1.73 mm, very high-frequency ultrasound, Chinese adults (QIMS, qims.amegroups.org/article/view/137923)"
SRC_SUBCUT = "Arm subcutaneous tissue 10.77 +/- 5.62 mm, pooled review table (PMC6822791 Tab1); arm, not forearm; indicative only"
SRC_VEIN = "Cephalic vein diameter ~0.37 cm, depth ~0.19 cm, preoperative ultrasound mapping n=114 (PMC7427647 table 5); age range not stated"
SRC_20G = "20G peripheral IV catheter OD 1.1 mm x 32 mm, pink (Vygon Biovalve Safe catalogue; BD Insyte 20G OD 1.092 mm)"

# CLINICIAN-REVIEW: secondary-source means, see docs/review-queue.md (IV cannulation)
SKIN = 1.70
SUBCUT = 10.77
VEIN_D = 3.7
VEIN_DEPTH = 1.9          # skin surface to the vein's superficial wall (assumed meaning of 'depth')
VEIN_WALL = 0.3           # unverified, visual
MUSCLE = 10.0             # unverified, non-anatomical base layer
PAD_L, PAD_W = 100.0, 60.0
CATH_OD, CATH_LEN = 1.1, 32.0
NEEDLE_PROTRUDE = 1.5     # unverified, visual: bevel beyond the catheter tip
HUB_LEN, HUB_D = 12.0, 6.0  # unverified, visual
INSERT_ANGLE = 20.0       # unverified: commonly taught low angle; no source retrieved


def vein_y(x):
    return 4.0 * math.sin(x / 35.0)   # gentle visual meander


def vein_points():
    zc = -(VEIN_DEPTH + VEIN_D / 2)
    return [(x, vein_y(x), zc) for x in range(-50, 51, 4)]


def build():
    scene, pkg, subs = sc.new_scene(PKG)
    A, I, E = subs["Anatomy"], subs["Instruments"], subs["Environment"]
    m = {
        "skin": sc.material("mat_skin", (0.87, 0.68, 0.58), roughness=0.55),
        "fat": sc.material("mat_subcutaneous_fat", (0.98, 0.88, 0.55), roughness=0.6),
        "muscle": sc.material("mat_muscle", (0.62, 0.20, 0.20), roughness=0.5),
        "vein": sc.material("mat_vein_wall", (0.38, 0.40, 0.62), roughness=0.45),
        "blood": sc.material("mat_venous_blood", (0.45, 0.05, 0.08), roughness=0.3),
        "steel": sc.material("mat_steel", (0.78, 0.79, 0.80), metallic=1.0, roughness=0.3),
        "cath": sc.material("mat_catheter", (0.92, 0.92, 0.96), roughness=0.2, alpha=0.6),
        "hub": sc.material("mat_hub_pink_20g", (0.95, 0.55, 0.70), roughness=0.4),
        "band": sc.material("mat_tourniquet", (0.25, 0.45, 0.75), roughness=0.7),
    }
    objs = {}
    z0 = 0.0
    for name, th, mat in (("forearm_skin", SKIN, "skin"), ("forearm_subcutaneous", SUBCUT, "fat"),
                          ("forearm_muscle_layer", MUSCLE, "muscle")):
        objs[name] = sc.obj(name, sc.box(name, (PAD_L, PAD_W, th), (0, 0, z0 - th / 2)), [m[mat]], A, smooth_shade=False)
        z0 -= th
    pts = vein_points()
    objs["forearm_vein_cephalic"] = sc.obj("forearm_vein_cephalic", sc.tube("v", pts, [VEIN_D / 2] * len(pts), 32), [m["vein"]], A)
    objs["forearm_vein_lumen"] = sc.obj("forearm_vein_lumen", sc.tube("l", pts, [VEIN_D / 2 - VEIN_WALL] * len(pts), 32), [m["blood"]], A)

    # Instruments: origin at the needle tip, shaft rising back at INSERT_ANGLE (rotation baked into the mesh).
    rot = Matrix.Rotation(math.radians(-INSERT_ANGLE), 4, "Y")
    def placed(name, mesh, mats, loc, mat_index=None):
        mesh.transform(rot)
        o = sc.obj(name, mesh, mats, I, mat_index=mat_index)
        o.location = Vector(loc) * sc.MM
        return o
    entry = (22.0, vein_y(22.0), 6.0)  # tip shown hovering above the entry site (pose for previews only)
    cath = sc.tube("c", [(NEEDLE_PROTRUDE, 0, 0), (NEEDLE_PROTRUDE + 1.0, 0, 0), (NEEDLE_PROTRUDE + CATH_LEN, 0, 0),
                         (NEEDLE_PROTRUDE + CATH_LEN + 0.5, 0, 0), (NEEDLE_PROTRUDE + CATH_LEN + HUB_LEN, 0, 0)],
                   [CATH_OD / 2 * 0.8, CATH_OD / 2, CATH_OD / 2, HUB_D / 2, HUB_D / 2 * 0.9], 24)
    objs["instrument_iv_catheter_20g"] = placed("instrument_iv_catheter_20g", cath, [m["cath"], m["hub"]], entry,
                                                mat_index=lambda p: 1 if p.center.length > (NEEDLE_PROTRUDE + CATH_LEN + 0.2) * sc.MM else 0)
    needle = sc.tube("n", [(0, 0, 0.25), (1.6, 0, 0), (NEEDLE_PROTRUDE + CATH_LEN + HUB_LEN + 8, 0, 0)],
                     [0.02, 0.4, 0.4], 12)
    objs["instrument_iv_needle_20g"] = placed("instrument_iv_needle_20g", needle, [m["steel"]], entry)
    band = sc.tube("b", [(-40, -PAD_W / 2 - 2, 2.0), (-40, 0, 2.5), (-40, PAD_W / 2 + 2, 2.0)], [(1.5, 12.5)] * 3, 16, ref=(0, 0, 1))
    objs["environment_tourniquet"] = sc.obj("environment_tourniquet", band, [m["band"]], E)

    sources = {"forearm_skin": SRC_SKIN, "forearm_subcutaneous": SRC_SUBCUT, "forearm_vein_cephalic": SRC_VEIN,
               "forearm_vein_lumen": SRC_VEIN, "instrument_iv_catheter_20g": SRC_20G}
    sc.tag(objs, sources)
    return scene, pkg, objs


def self_check(objs):
    dz = sc.dims_mm(objs["forearm_skin"])[2]
    assert abs(dz - SKIN) < 0.01, dz
    lo, hi = sc.bounds_mm(objs["forearm_vein_cephalic"])
    assert abs((hi[2] - lo[2]) - VEIN_D) < 0.05, (lo, hi)
    assert abs(-hi[2] - VEIN_DEPTH) < 0.05, hi           # vein's superficial wall depth below skin
    assert hi[2] < -SKIN, "vein must lie below the skin layer"
    print("[check] iv cannulation geometry OK")


def procedure():
    dims = {"outerDiameter": sc.sourced(CATH_OD, "mm", SRC_20G), "catheterLength": sc.sourced(CATH_LEN, "mm", SRC_20G),
            "insertionAngle": sc.sourced(INSERT_ANGLE, "deg")}
    return {
        "schema": 1, "id": PKG,
        "title": "Peripheral IV cannulation: cephalic vein, forearm",
        "validationStatus": "draft",
        "disclaimer": "Draft, not clinically reviewed. Illustrative layered tissue pad, not imaging-derived. For training research only; not for clinical use. Metrics are descriptive and do not indicate clinical competence.",
        "anatomy": [
            {"id": "skin", "name": "Skin (epidermis + dermis)", "node": "forearm_skin", "provenance": SRC_SKIN},
            {"id": "subcutaneous", "name": "Subcutaneous tissue", "node": "forearm_subcutaneous", "provenance": SRC_SUBCUT},
            {"id": "muscle", "name": "Muscle (non-anatomical base layer)", "node": "forearm_muscle_layer", "provenance": "unverified, visual"},
            {"id": "cephalic-vein", "name": "Cephalic vein (wall)", "node": "forearm_vein_cephalic", "provenance": SRC_VEIN},
            {"id": "vein-lumen", "name": "Vein lumen", "node": "forearm_vein_lumen", "provenance": SRC_VEIN + "; wall thickness unverified"},
        ],
        "instruments": [
            {"id": "iv-catheter-20g", "name": "IV catheter 20G (pink)", "node": "instrument_iv_catheter_20g", "dimensions": dims},
            {"id": "iv-needle-20g", "name": "Introducer needle", "node": "instrument_iv_needle_20g",
             "dimensions": {"bevelBeyondCatheter": sc.sourced(NEEDLE_PROTRUDE, "mm")}},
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
             "source": "Descriptive measure; no reference value (docs/app/10 section 5)"},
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
        "geometry": "ILLUSTRATIVE flat tissue layers and a swept vein, not imaging-derived. Not for clinical use.",
        "generator": "app/pipeline/blender/assets/build_sim_iv_cannulation.py",
        "units": "metres in the glb (+Y up, glTF); values below in mm",
        "dimensions": {
            "skinThickness": sc.sourced(SKIN, "mm", SRC_SKIN), "subcutaneousThickness": sc.sourced(SUBCUT, "mm", SRC_SUBCUT),
            "veinDiameter": sc.sourced(VEIN_D, "mm", SRC_VEIN), "veinDepth": sc.sourced(VEIN_DEPTH, "mm", SRC_VEIN),
            "veinWall": sc.sourced(VEIN_WALL, "mm"), "muscleLayer": sc.sourced(MUSCLE, "mm"),
            "catheterOD": sc.sourced(CATH_OD, "mm", SRC_20G), "catheterLength": sc.sourced(CATH_LEN, "mm", SRC_20G),
            "insertionAngle": sc.sourced(INSERT_ANGLE, "deg"),
        },
    })
    layers = ["forearm_skin", "forearm_subcutaneous", "forearm_muscle_layer", "forearm_vein_cephalic", "forearm_vein_lumen"]
    sc.render_previews(scene, objs, [
        ("overview.png", (110, -150, 90), (0, 0, -5), (), (), 0),
        ("section.png", (0, -70, -6), (0, 0, -6), ("instrument_iv_catheter_20g", "instrument_iv_needle_20g", "environment_tourniquet"),
         layers, vein_y(0)),
    ], "iv_cannulation")
    print("[build] done")


if __name__ == "__main__":
    main()
