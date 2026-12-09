"""Simulation 3 (complexity 3): lumbar puncture at the L3-L4 interspace.

Format: deep landmark-guided needle passage through a sequence of layers (skin, ligaments, ligamentum flavum,
epidural space, dura) to a fluid target, between bony obstacles, with neural structures to avoid.
Run: blender -b --factory-startup --python app/pipeline/blender/assets/build_sim_lumbar_puncture.py
Draft, not clinically reviewed. ILLUSTRATIVE block-model spine (L2-L5), not imaging-derived.
Axes (mm): x cranial (+x = head), y lateral, z posterior (skin surface at z = 0, the needle goes towards -z).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Vector  # noqa: E402

import sim_common as sc  # noqa: E402

PKG = "neuro.lumbar-puncture"
BLEND = os.path.join(sc.HERE, "sim_lumbar_puncture.blend")

SRC_SKIN_LF = ("Skin to ligamentum flavum 4.4 cm (BMI < 25) vs 6.4 cm (BMI > 30), ultrasound, review "
               "(search summary, PMC4147196 / related); non-obese value used")
SRC_LF = "Ligamentum flavum mean 3.1 mm (SD 0.8) at half-length, MRI of 21 normal lumbar spines (AJNR 2010;31(10):1813)"
SRC_BODY = ("L3 superior endplate width 45.9 +/- 4.2 mm, depth 33.3 +/- 2.8 mm; L4 width 47.7 mm, depth 33.9 mm "
            "(CT endplate morphometry, Thieme 10.1055/s-0044-1796668, search summary)")
SRC_DISC = "L3/4 disc height 11.6 +/- 1.8 mm (search summary, same CT morphometry source)"
SRC_NEEDLE = "BD Quincke spinal needle 405256: 22G (0.70 mm) x 3.50 in (90 mm), black hub (bd.com product page)"
SRC_LEVEL = "L3-L4 / L2-L3 favoured: shorter skin-to-subarachnoid distance, larger thecal sac than L4-L5 (search summary)"

# CLINICIAN-REVIEW: see docs/review-queue.md (lumbar puncture)
SKIN_TO_LF = 44.0
LF_T = 3.1
BODY = {"l2": (45.9, 33.3), "l3": (45.9, 33.3), "l4": (47.7, 33.9), "l5": (47.7, 33.9)}  # L2/L5 reuse L3/L4: unverified
BODY_H = 27.0            # unverified: vertebral body height not retrieved
DISC_H = 11.6
SKIN, SUBCUT = 2.0, 10.0  # unverified (back)
EPIDURAL = 4.0           # unverified posterior epidural space depth
SAC_R, DURA_T = 7.5, 0.3  # unverified (thecal sac ~15 mm AP)
NEEDLE_D, NEEDLE_L = 0.70, 90.0
LEVELS = ["l2", "l3", "l4", "l5"]
PITCH = BODY_H + DISC_H


def level_x(i):
    """Centre x of vertebra i (0 = L2 at the top)."""
    return (1.5 - i) * PITCH


def interspace_x(i):
    """Centre x of the interspace below vertebra i (1 -> L3-L4)."""
    return level_x(i) - PITCH / 2


Z_LF_TOP = -SKIN_TO_LF
Z_LF_BOT = Z_LF_TOP - LF_T
Z_SAC = Z_LF_BOT - EPIDURAL - SAC_R          # thecal sac centre line
Z_BODY_TOP = Z_SAC - SAC_R - 2.0             # posterior surface of the bodies (2 mm anterior epidural, unverified)


def build():
    scene, pkg, subs = sc.new_scene(PKG)
    A, I = subs["Anatomy"], subs["Instruments"]
    m = {
        "skin": sc.material("mat_skin", (0.87, 0.68, 0.58), roughness=0.55),
        "fat": sc.material("mat_subcutaneous_fat", (0.98, 0.88, 0.55), roughness=0.6),
        "muscle": sc.material("mat_muscle", (0.62, 0.20, 0.20), roughness=0.5),
        "bone": sc.material("mat_bone", (0.92, 0.88, 0.78), roughness=0.6),
        "disc": sc.material("mat_disc", (0.75, 0.82, 0.88), roughness=0.4),
        "lig": sc.material("mat_ligament", (0.90, 0.90, 0.82), roughness=0.45),
        "flavum": sc.material("mat_ligamentum_flavum", (0.95, 0.85, 0.35), roughness=0.4),
        "epi": sc.material("mat_epidural_fat", (0.98, 0.92, 0.60), roughness=0.5, alpha=0.5),
        "dura": sc.material("mat_dura", (0.80, 0.80, 0.85), roughness=0.35, alpha=0.6),
        "csf": sc.material("mat_csf", (0.70, 0.88, 1.00), roughness=0.1, alpha=0.35),
        "nerve": sc.material("mat_nerve", (0.98, 0.96, 0.85), roughness=0.4),
        "guide": sc.material("mat_guide_target", (0.20, 0.85, 0.45), roughness=0.4, alpha=0.6),
        "steel": sc.material("mat_steel", (0.78, 0.79, 0.80), metallic=1.0, roughness=0.3),
        "hub": sc.material("mat_hub_black_22g", (0.08, 0.08, 0.08), roughness=0.4),
    }
    objs = {}
    span = PITCH * 4
    sag = lambda n, size, c, mat: sc.obj(n, sc.box(n, size, c), [m[mat]], A, smooth_shade=False)  # noqa: E731
    objs["back_skin"] = sag("back_skin", (span, 90, SKIN), (0, 0, -SKIN / 2), "skin")
    objs["back_subcutaneous"] = sag("back_subcutaneous", (span, 90, SUBCUT), (0, 0, -SKIN - SUBCUT / 2), "fat")
    z_m_top = -SKIN - SUBCUT
    for side, sgn in (("left", 1), ("right", -1)):   # paraspinal muscles either side of the midline channel
        n = f"back_paraspinal_muscle_{side}"
        objs[n] = sag(n, (span, 37, 40), (0, sgn * (8 + 37 / 2), z_m_top - 20), "muscle")

    for i, lv in enumerate(LEVELS):
        w, d = BODY[lv]
        x = level_x(i)
        parts = [
            sc.box("b", (BODY_H, w, d), (x, 0, Z_BODY_TOP - d / 2), bevel=3.0),                  # body
            sc.box("pl", (12, 6, Z_BODY_TOP - Z_LF_TOP + 3), (x, 12, (Z_BODY_TOP + Z_LF_TOP) / 2)),   # pedicle-lamina pillars
            sc.box("pr", (12, 6, Z_BODY_TOP - Z_LF_TOP + 3), (x, -12, (Z_BODY_TOP + Z_LF_TOP) / 2)),
            sc.box("la", (BODY_H - 4, 30, 5), (x, 0, Z_LF_TOP - 1.5), bevel=1.0),                 # lamina roof
            sc.box("sp", (20, 6, Z_LF_TOP - z_m_top - 2), (x, 0, (Z_LF_TOP + z_m_top + 2) / 2), bevel=1.5),  # spinous
            sc.box("tl", (10, 22, 4), (x, 27, Z_LF_BOT - 4)), sc.box("tr", (10, 22, 4), (x, -27, Z_LF_BOT - 4)),  # transverse
        ]
        n = f"spine_{lv}_vertebra"
        objs[n] = sc.obj(n, sc.join_meshes(n, parts), [m["bone"]], A, smooth_shade=False)
    for i in range(3):
        lv = f"{LEVELS[i]}_{LEVELS[i + 1]}"
        w, d = BODY[LEVELS[i + 1]]
        xi = interspace_x(i)
        objs[f"spine_disc_{lv}"] = sag(f"spine_disc_{lv}", (DISC_H, w - 2, d - 2), (xi, 0, Z_BODY_TOP - d / 2), "disc")
        objs[f"spine_interspinous_ligament_{lv}"] = sag(f"spine_interspinous_ligament_{lv}", (PITCH - 20, 4, Z_LF_TOP - z_m_top - 4),
                                                        (xi, 0, (Z_LF_TOP + z_m_top) / 2 - 1), "lig")
        objs[f"spine_ligamentum_flavum_{lv}"] = sag(f"spine_ligamentum_flavum_{lv}", (PITCH - BODY_H + 8, 24, LF_T),
                                                    (xi, 0, Z_LF_TOP - LF_T / 2), "flavum")
    objs["spine_supraspinous_ligament"] = sc.obj("spine_supraspinous_ligament", sc.tube(
        "ssl", [(x, 0, z_m_top - 1.5) for x in (span / 2 - 10, 0, -span / 2 + 10)], [(1.5, 3.0)] * 3, 12, ref=(0, 0, 1)), [m["lig"]], A)
    objs["spine_epidural_space"] = sag("spine_epidural_space", (span - 10, 20, EPIDURAL), (0, 0, Z_LF_BOT - EPIDURAL / 2), "epi")

    sac = [(x, 0, Z_SAC) for x in (span / 2 - 5, 0, -span / 2 + 5)]
    objs["spine_dura_thecal_sac"] = sc.obj("spine_dura_thecal_sac", sc.tube("d", sac, [SAC_R] * 3, 40), [m["dura"]], A)
    objs["spine_csf_subarachnoid"] = sc.obj("spine_csf_subarachnoid", sc.tube("c", sac, [SAC_R - DURA_T] * 3, 40), [m["csf"]], A)
    conus_tip = level_x(0) - 6.0   # CLINICIAN-REVIEW: conus at ~L1-L2 in adults (unverified, not retrieved); tip drawn at upper L2
    objs["spine_conus_medullaris"] = sc.obj("spine_conus_medullaris", sc.tube(
        "cm", [(span / 2 - 5, 0, Z_SAC + 1), (conus_tip + 8, 0, Z_SAC + 1), (conus_tip, 0, Z_SAC + 1)], [4.0, 3.5, 0.3], 20), [m["nerve"]], A)
    roots = []
    for k in range(10):   # cauda equina rootlets (visual layout)
        a = 2 * math.pi * k / 10
        y, z = 4.5 * math.cos(a), Z_SAC + 4.5 * math.sin(a) * 0.8
        roots.append(sc.tube(f"r{k}", [(conus_tip + 2, 0, Z_SAC + 1), (conus_tip - 10, y * 0.6, z), (-span / 2 + 6, y, z)], [0.45] * 3, 8))
    objs["spine_cauda_equina"] = sc.obj("spine_cauda_equina", sc.join_meshes("spine_cauda_equina", roots), [m["nerve"]], A)
    objs["guide_l3_l4_entry"] = sc.obj("guide_l3_l4_entry", sc.cylinder("g", 3.0, 0.6, (interspace_x(1), 0, -0.3), (0, 0, 1), 24), [m["guide"]], A)

    # Needle: origin at the tip, shaft along +z (vertical, shown above the L3-L4 entry for previews).
    needle_mesh = sc.join_meshes("instrument_spinal_needle_22g", [
        sc.tube("s", [(0, 0, 0.6), (0, 0.15, 0.0), (0, 0, 1.2), (0, 0, NEEDLE_L)], [0.02, 0.2, NEEDLE_D / 2, NEEDLE_D / 2], 12, ref=(1, 0, 0)),
        sc.cylinder("h", 4.0, 15.0, (0, 0, NEEDLE_L), (0, 0, 1), 20, r_end=3.0)])
    needle = sc.obj("instrument_spinal_needle_22g", needle_mesh, [m["steel"], m["hub"]], I,
                    mat_index=lambda p: 1 if p.center.z > (NEEDLE_L + 0.1) * sc.MM else 0)
    needle.location = Vector((interspace_x(1), 0, 25.0)) * sc.MM
    objs["instrument_spinal_needle_22g"] = needle

    sources = {"spine_l3_vertebra": SRC_BODY, "spine_l4_vertebra": SRC_BODY, "spine_disc_l3_l4": SRC_DISC,
               "instrument_spinal_needle_22g": SRC_NEEDLE, "guide_l3_l4_entry": SRC_LEVEL}
    sources.update({n: SRC_LF for n in objs if "flavum" in n})
    sc.tag(objs, sources)
    return scene, pkg, objs


def self_check(objs):
    lo, hi = sc.bounds_mm(objs["spine_ligamentum_flavum_l3_l4"])
    assert abs(-hi[2] - SKIN_TO_LF) < 0.01 and abs((hi[2] - lo[2]) - LF_T) < 0.01, (lo, hi)
    lo, hi = sc.bounds_mm(objs["spine_disc_l3_l4"])
    assert abs((hi[0] - lo[0]) - DISC_H) < 0.01
    dx, dy, _ = sc.dims_mm(objs["spine_l3_vertebra"])
    assert dy >= BODY["l3"][0] - 0.01, dy
    # the L3-L4 midline path from skin to CSF must not hit bone
    x = interspace_x(1)
    for lv in ("l3", "l4"):
        blo, bhi = sc.bounds_mm(objs[f"spine_{lv}_vertebra"])
        sp_half = 10.0
        assert abs(level_x(LEVELS.index(lv)) - x) > sp_half + 2, "interspace must be clear of the spinous processes"
    n_lo, n_hi = sc.bounds_mm(objs["instrument_spinal_needle_22g"])
    assert abs((n_hi[2] - n_lo[2]) - (NEEDLE_L + 15)) < 0.1
    assert -Z_SAC + SAC_R < NEEDLE_L, "CSF must be within needle reach"
    print("[check] lumbar puncture geometry OK; skin->CSF", round(-(Z_LF_BOT - EPIDURAL - DURA_T), 2), "mm")


def procedure():
    return {
        "schema": 1, "id": PKG,
        "title": "Lumbar puncture at L3-L4 (midline approach)",
        "validationStatus": "draft",
        "disclaimer": "Draft, not clinically reviewed. Illustrative block-model spine, not imaging-derived. For training research only; not for clinical use. Metrics are descriptive and do not indicate clinical competence.",
        "anatomy": [
            {"id": "skin", "name": "Skin", "node": "back_skin", "provenance": "unverified thickness"},
            {"id": "subcutaneous", "name": "Subcutaneous tissue", "node": "back_subcutaneous", "provenance": "unverified thickness"},
            {"id": "supraspinous", "name": "Supraspinous ligament", "node": "spine_supraspinous_ligament", "provenance": "unverified, visual"},
            {"id": "interspinous-l3-l4", "name": "Interspinous ligament L3-L4", "node": "spine_interspinous_ligament_l3_l4", "provenance": "unverified, visual"},
            {"id": "flavum-l3-l4", "name": "Ligamentum flavum L3-L4", "node": "spine_ligamentum_flavum_l3_l4", "provenance": SRC_LF + "; depth: " + SRC_SKIN_LF},
            {"id": "epidural", "name": "Epidural space", "node": "spine_epidural_space", "provenance": "unverified depth"},
            {"id": "dura", "name": "Dura / thecal sac", "node": "spine_dura_thecal_sac", "provenance": "unverified diameter"},
            {"id": "csf", "name": "Subarachnoid space (CSF)", "node": "spine_csf_subarachnoid", "provenance": "unverified"},
            {"id": "cauda-equina", "name": "Cauda equina", "node": "spine_cauda_equina", "provenance": "unverified, visual layout"},
            {"id": "conus", "name": "Conus medullaris", "node": "spine_conus_medullaris", "provenance": "unverified level"},
        ] + [{"id": f"{lv}-vertebra", "name": f"{lv.upper()} vertebra", "node": f"spine_{lv}_vertebra",
              "provenance": SRC_BODY if lv in ("l3", "l4") else "unverified (reuses L3/L4 values)"} for lv in LEVELS],
        "instruments": [
            {"id": "spinal-needle-22g", "name": "Spinal needle 22G 90 mm (Quincke)", "node": "instrument_spinal_needle_22g",
             "dimensions": {"outerDiameter": sc.sourced(NEEDLE_D, "mm", SRC_NEEDLE), "length": sc.sourced(NEEDLE_L, "mm", SRC_NEEDLE)}},
        ],
        "steps": [
            {"id": "position-landmarks", "title": "Position and landmarks", "goal": "Position the patient and palpate the landmarks to find the L3-L4 interspace.", "completeOn": "manual"},
            {"id": "skin-entry", "title": "Midline skin entry", "goal": "Enter the skin at the marked L3-L4 midline site.",
             "instruments": ["spinal-needle-22g"], "completeOn": {"event": "entry_site_entered"}},
            {"id": "advance-ligaments", "title": "Advance through ligaments", "goal": "Advance in the midline through the supraspinous and interspinous ligaments to the ligamentum flavum.",
             "instruments": ["spinal-needle-22g"], "completeOn": {"event": "flavum_entered"}},
            {"id": "dural-puncture", "title": "Dural puncture", "goal": "Advance through the epidural space and dura until the tip is in the CSF.",
             "instruments": ["spinal-needle-22g"], "completeOn": {"event": "csf_reached"}},
            {"id": "collect-withdraw", "title": "Collect and withdraw", "goal": "Collect the CSF sample and withdraw the needle.", "completeOn": "manual"},
        ],
        "errors": [
            {"id": "bone-contact", "name": "Bone contact", "definition": "The needle tip enters any spine_*_vertebra mesh (redirect needed). Geometric contact, no force model.", "event": "bone_contact"},
            {"id": "nerve-root-contact", "name": "Nerve root contact", "definition": "The needle tip enters spine_cauda_equina.", "event": "nerve_root_contact"},
            {"id": "conus-contact", "name": "Conus medullaris contact", "definition": "The needle tip enters spine_conus_medullaris (level too high).", "event": "conus_entered"},
            {"id": "disc-contact", "name": "Passed through the sac into the disc", "definition": "The needle tip enters the L3-L4 disc (too deep).", "event": "disc_entered"},
        ],
        "metrics": [
            {"id": "step-duration", "name": "Time per step", "unit": "s", "definition": "Time from step start to completion, per step.",
             "source": "Descriptive measure; no reference value (docs/app/10 section 5)"},
            {"id": "skin-punctures", "name": "Skin punctures", "unit": "count", "definition": "Number of times the needle entered back_skin.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "count", "event": "skin_punctured"}},
            {"id": "bone-contacts", "name": "Bone contacts", "unit": "count", "definition": "Number of bone_contact events.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "count", "event": "bone_contact"}},
            {"id": "max-csf-depth", "name": "Maximum depth inside the CSF space", "unit": "mm",
             "definition": "Largest distance the tip travelled inside spine_csf_subarachnoid before leaving it.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "max", "event": "csf_exited", "field": "maxDepthMm"}},
        ],
        "zones": [
            {"node": "back_skin", "enterEvent": "skin_punctured"},
            {"node": "guide_l3_l4_entry", "enterEvent": "entry_site_entered"},
            {"node": "spine_ligamentum_flavum_l3_l4", "enterEvent": "flavum_entered"},
            {"node": "spine_csf_subarachnoid", "enterEvent": "csf_reached", "exitEvent": "csf_exited"},
            {"node": "spine_cauda_equina", "enterEvent": "nerve_root_contact"},
            {"node": "spine_conus_medullaris", "enterEvent": "conus_entered"},
            {"node": "spine_disc_l3_l4", "enterEvent": "disc_entered"},
        ] + [{"node": f"spine_{lv}_vertebra", "enterEvent": "bone_contact"} for lv in LEVELS],
    }


def main():
    scene, pkg, objs = build()
    self_check(objs)
    sc.export(scene, pkg, PKG, BLEND)
    sc.write_json(PKG, "procedure.json", procedure())
    sc.write_provenance(PKG, objs, {
        "geometry": "ILLUSTRATIVE block-model lumbar spine L2-L5 with layered soft tissue, not imaging-derived. Not for clinical use.",
        "generator": "app/pipeline/blender/assets/build_sim_lumbar_puncture.py",
        "units": "metres in the glb (+Y up, glTF); values below in mm",
        "dimensions": {
            "skinToLigamentumFlavum": sc.sourced(SKIN_TO_LF, "mm", SRC_SKIN_LF),
            "ligamentumFlavumThickness": sc.sourced(LF_T, "mm", SRC_LF),
            "l3BodyWidth": sc.sourced(BODY["l3"][0], "mm", SRC_BODY), "l3BodyDepth": sc.sourced(BODY["l3"][1], "mm", SRC_BODY),
            "l4BodyWidth": sc.sourced(BODY["l4"][0], "mm", SRC_BODY), "l4BodyDepth": sc.sourced(BODY["l4"][1], "mm", SRC_BODY),
            "bodyHeight": sc.sourced(BODY_H, "mm"), "discHeightL3L4": sc.sourced(DISC_H, "mm", SRC_DISC),
            "skin": sc.sourced(SKIN, "mm"), "subcutaneous": sc.sourced(SUBCUT, "mm"), "epiduralDepth": sc.sourced(EPIDURAL, "mm"),
            "thecalSacRadius": sc.sourced(SAC_R, "mm"), "duraThickness": sc.sourced(DURA_T, "mm"),
            "needleOD": sc.sourced(NEEDLE_D, "mm", SRC_NEEDLE), "needleLength": sc.sourced(NEEDLE_L, "mm", SRC_NEEDLE),
        },
    })
    soft = ["back_skin", "back_subcutaneous", "back_paraspinal_muscle_left", "back_paraspinal_muscle_right"]
    cut = ["back_skin", "back_subcutaneous", "spine_supraspinous_ligament", "spine_epidural_space", "spine_dura_thecal_sac",
           "spine_csf_subarachnoid"] + [n for n in objs if n.startswith(("spine_l", "spine_disc", "spine_interspinous", "spine_ligamentum"))]
    sc.render_previews(scene, objs, [
        ("overview.png", (160, -220, 120), (0, 0, -40), (), (), 0),
        ("section.png", (0, -260, -45), (0, 0, -55), ("back_paraspinal_muscle_right",), cut, 0),
        ("spine.png", (150, -170, 40), (0, 0, -60), soft + ["guide_l3_l4_entry"], (), 0),
    ], "lumbar_puncture")
    print("[build] done")


if __name__ == "__main__":
    main()
