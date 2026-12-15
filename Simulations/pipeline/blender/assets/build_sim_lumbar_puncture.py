"""Simulation 3 (complexity 3): lumbar puncture at the L3-L4 interspace.

Format: deep landmark-guided needle passage through a sequence of layers (skin, ligaments, ligamentum flavum,
epidural space, dura) to a fluid target, between bony obstacles, with neural structures to avoid.
Run: blender -b --factory-startup --python Simulations/pipeline/blender/assets/build_sim_lumbar_puncture.py
Draft, not clinically reviewed. ILLUSTRATIVE smoothed parametric spine (L2-L5) in a draped back, not imaging-derived.
Axes (mm): x cranial (+x = head), y lateral, z posterior (skin surface at z = 0, the needle goes towards -z).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix, Vector  # noqa: E402
import bmesh  # noqa: E402

import realism as rl  # noqa: E402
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

# CLINICIAN-REVIEW: see Project Info/review-queue.md (lumbar puncture)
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
# Back segment, unverified and visual
HALF_Y, BASE_Z = 80.0, -106.0
WINDOW = (37.0, 31.0)    # half size of the drape opening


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


def surf(x, y):
    """Skin height of the back: midline furrow with faint spinous bumps between the two muscle columns; z = 0 at the entry site."""
    muscle = 4.5 * (math.exp(-((abs(y) - 34) / 18) ** 2) - math.exp(-(34 / 18) ** 2))
    bumps = 0.9 * math.exp(-(y / 6) ** 2) * (0.5 + 0.5 * math.cos(2 * math.pi * (x - level_x(1)) / PITCH))
    return muscle + bumps - 38 * (abs(y) / HALF_Y) ** 3.4


def slab(name, top, bottom, xs, ys):
    """Closed layer between two height fields over a grid (mm)."""
    bm = bmesh.new()
    g = [[[bm.verts.new(Vector((x, y, f(x, y))) * sc.MM) for y in ys] for x in xs] for f in (top, bottom)]
    nx, ny = len(xs), len(ys)
    for a in g:
        for i in range(nx - 1):
            for k in range(ny - 1):
                bm.faces.new((a[i][k], a[i + 1][k], a[i + 1][k + 1], a[i][k + 1]))
    t, b = g
    for i in range(nx - 1):
        for k in (0, ny - 1):
            bm.faces.new((t[i][k], t[i + 1][k], b[i + 1][k], b[i][k]))
    for k in range(ny - 1):
        for i in (0, nx - 1):
            bm.faces.new((t[i][k], t[i][k + 1], b[i][k + 1], b[i][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return sc._mesh_from_bm(name, bm)


def span_pts(a, b, n):
    return [sc.lerp(a, b, k / n) for k in range(n + 1)]


def endplate(w, d, scale=1.0, n=48):
    """Kidney-shaped (y, z) outline, z measured down from the posterior wall, which is slightly hollow toward the canal."""
    out = []
    for k in range(n):
        th = 2 * math.pi * k / n
        y, z = w / 2 * math.copysign(abs(math.cos(th)) ** 0.85, math.cos(th)), d / 2 * math.copysign(abs(math.sin(th)) ** 0.85, math.sin(th))
        if z > 0:
            z -= 2.2 * math.exp(-(y / 9) ** 2)
        out.append((y * scale, z * scale - d / 2))
    return out


def vertebra(name, x, w, d):
    """Body with a waist, pedicles, laminae, spinous, transverse and articular processes, fused into one smooth surface."""
    half = BODY_H / 2
    prof = [(-1.0, 0.93), (-0.93, 0.99), (-0.82, 1.0), (-0.5, 0.94), (0, 0.90), (0.5, 0.94), (0.82, 1.0), (0.93, 0.99), (1.0, 0.93)]
    parts = [rl.loft("body", [[(x + half * t, y, Z_BODY_TOP + z) for y, z in endplate(w, d, k)] for t, k in prof])]
    tip_z = -SKIN - SUBCUT - 3.0
    for s in (-1, 1):
        parts += [
            sc.tube("pedicle", [(x + 4, s * 13.5, Z_BODY_TOP - 5), (x + 4, s * 14, -58), (x + 3, s * 14, -49)], [(6.5, 4.0), (6.0, 3.6), (6.5, 4.2)], 20),
            sc.tube("lamina", [(x + 2, s * 16, -51), (x, s * 9, -45.5), (x - 1, 0, -42.5)], [(8.5, 3.0), (9.5, 2.8), (9.5, 3.4)], 20),
            sc.tube("transverse", [(x + 4, s * 13, -56), (x + 3, s * 24, -56), (x + 2, s * 34, -53), (x + 2, s * 39, -51)],
                    [(5.5, 4.0), (4.5, 2.8), (4.8, 2.6), (2.5, 1.6)], 16),
            sc.tube("sup_facet", [(x + 6, s * 17, -52), (x + 12, s * 17.5, -50), (x + 15, s * 17.5, -49.5)], [(4.5, 4.0), (3.6, 3.6), (1.6, 1.8)], 16, ref=(0, 0, 1)),
            sc.tube("inf_facet", [(x - 5, s * 12, -47), (x - 12, s * 13, -46.5), (x - 15.5, s * 13, -46.5)], [(3.5, 4.2), (3.2, 3.8), (1.5, 2.0)], 16, ref=(0, 0, 1)),
        ]
    parts.append(sc.tube("spinous", [(x, 0, -45), (x - 1, 0, -38), (x - 2.5, 0, -25), (x - 3, 0, tip_z - 4), (x - 3, 0, tip_z)],
                         [(9.5, 3.6), (8.5, 2.6), (9.5, 2.6), (10.0, 4.0), (7.5, 2.6)], 24))
    return rl.organic(name, parts, 0.8, 5, 9000)


def build():
    scene, pkg, subs = sc.new_scene(PKG)
    A, I, E = subs["Anatomy"], subs["Instruments"], subs["Environment"]
    m = {
        "disc": sc.material("mat_disc", (0.80, 0.84, 0.82), roughness=0.28),
        "epi": sc.material("mat_epidural_fat", (0.98, 0.86, 0.50), roughness=0.35, alpha=0.5),
        "dura": sc.material("mat_dura", (0.82, 0.82, 0.84), roughness=0.22, alpha=0.6),
        "csf": sc.material("mat_csf", (0.70, 0.88, 1.00), roughness=0.05, alpha=0.35),
        "nerve": sc.material("mat_nerve", (0.96, 0.91, 0.76), roughness=0.3),
        "guide": sc.material("mat_guide_target", (0.20, 0.85, 0.45), roughness=0.4, alpha=0.6),
        "steel": sc.material("mat_steel", (0.82, 0.83, 0.84), metallic=1.0, roughness=0.2),
        "hub": sc.material("mat_hub_black_22g", (0.05, 0.05, 0.06), roughness=0.25),
        "clear": sc.material("mat_clear_plastic", (0.90, 0.94, 0.97), roughness=0.05, alpha=0.35),
    }
    plain = sc.material("mat_unbaked", (0.8, 0.8, 0.8))
    objs = {}
    span = PITCH * 4
    xs, ys = span_pts(-span / 2, span / 2, 60), span_pts(-HALF_Y, HALF_Y, 80)
    z_m_top = -SKIN - SUBCUT

    def under(depth):
        return lambda x, y: surf(x, y) - depth
    objs["back_skin"] = sc.obj("back_skin", slab("s", surf, under(SKIN), xs, ys), [plain], A)
    objs["back_subcutaneous"] = sc.obj("back_subcutaneous", slab("f", under(SKIN), under(SKIN + SUBCUT), xs, ys), [plain], A)
    for side, sgn in (("left", 1), ("right", -1)):   # paraspinal muscles either side of the midline channel
        n = f"back_paraspinal_muscle_{side}"
        myy = sorted(sgn * y for y in span_pts(8, HALF_Y, 36))

        def rounded(x, y):  # the column edge rolls down into the midline channel
            return surf(x, y) - SKIN - SUBCUT - 6 * math.exp(-((abs(y) - 8) / 3.5))
        objs[n] = sc.obj(n, slab(n, rounded, lambda x, y: BASE_Z, xs, myy), [plain], A)

    for i, lv in enumerate(LEVELS):
        n = f"spine_{lv}_vertebra"
        objs[n] = sc.obj(n, vertebra(n, level_x(i), *BODY[lv]), [plain], A)
    for i in range(3):
        lv = f"{LEVELS[i]}_{LEVELS[i + 1]}"
        w, d = BODY[LEVELS[i + 1]]
        xi = interspace_x(i)
        ring = lambda t, k: [(xi + DISC_H / 2 * t, y, Z_BODY_TOP + z - 0.3) for y, z in endplate(w, d, k)]  # noqa: E731,B023
        n = f"spine_disc_{lv}"
        objs[n] = sc.obj(n, rl.loft(n, [ring(-1, 0.93), ring(-0.7, 0.98), ring(0, 1.0), ring(0.7, 0.98), ring(1, 0.93)]), [m["disc"]], A)
        n = f"spine_interspinous_ligament_{lv}"
        objs[n] = sc.obj(n, sc.box(n, (PITCH - 18, 3.6, z_m_top - 3 - Z_LF_TOP - 0.5), (xi - 1.5, 0, (Z_LF_TOP + 0.5 + z_m_top - 3) / 2), bevel=1.2), [plain], A)
        n = f"spine_ligamentum_flavum_{lv}"
        objs[n] = sc.obj(n, sc.box(n, (PITCH - BODY_H + 8, 24, LF_T), (xi, 0, Z_LF_TOP - LF_T / 2), bevel=1.0), [plain], A)
    objs["spine_supraspinous_ligament"] = sc.obj("spine_supraspinous_ligament", sc.tube(
        "ssl", [(x, 0, z_m_top - 1.5) for x in span_pts(span / 2 - 4, -span / 2 + 4, 24)],
        [(1.5, 3.4 + 0.8 * math.cos(2 * math.pi * k / 6)) for k in range(25)], 16, ref=(0, 0, 1)), [plain], A)
    objs["spine_epidural_space"] = sc.obj("spine_epidural_space", sc.box("ep", (span - 10, 20, EPIDURAL), (0, 0, Z_LF_BOT - EPIDURAL / 2), bevel=1.6), [m["epi"]], A)

    sac = [(x, 0, Z_SAC) for x in (span / 2 - 5, 0, -span / 2 + 5)]
    objs["spine_dura_thecal_sac"] = sc.obj("spine_dura_thecal_sac", sc.tube("d", sac, [SAC_R] * 3, 40), [m["dura"]], A)
    objs["spine_csf_subarachnoid"] = sc.obj("spine_csf_subarachnoid", sc.tube("c", sac, [SAC_R - DURA_T] * 3, 40), [m["csf"]], A)
    conus_tip = level_x(0) - 6.0   # CLINICIAN-REVIEW: conus at ~L1-L2 in adults (unverified, not retrieved); tip drawn at upper L2
    objs["spine_conus_medullaris"] = sc.obj("spine_conus_medullaris", sc.tube(
        "cm", [(span / 2 - 5, 0, Z_SAC + 1), (conus_tip + 12, 0, Z_SAC + 1), (conus_tip + 6, 0, Z_SAC + 1), (conus_tip, 0, Z_SAC + 1)], [4.0, 3.8, 2.4, 0.3], 24), [m["nerve"]], A)
    roots = []
    for k in range(18):   # cauda equina rootlets (visual layout), gently wavy
        a = 2 * math.pi * k / 18
        rr = 4.4 if k % 3 else 2.6
        pts = []
        for q in range(15):
            t = q / 14
            f = min(1.0, t * 5)
            wob = 0.35 * math.sin(7 * t + 1.7 * k)
            pts.append((sc.lerp(conus_tip + 2, -span / 2 + 6, t), f * (rr * math.cos(a) + wob), Z_SAC + (1 - f) + f * rr * 0.8 * math.sin(a)))
        roots.append(sc.tube(f"r{k}", pts, [0.42] * 15, 8))
    objs["spine_cauda_equina"] = sc.obj("spine_cauda_equina", sc.join_meshes("spine_cauda_equina", roots), [m["nerve"]], A)
    objs["guide_l3_l4_entry"] = sc.obj("guide_l3_l4_entry", sc.cylinder("g", 2.2, 0.6, (interspace_x(1), 0, -0.3), (0, 0, 1), 32), [m["guide"]], A)

    # Needle: origin at the point, hollow Quincke bevel, shaft along +z above the L3-L4 entry; winged hub and stylet cap.
    up = Matrix.Rotation(math.radians(-90), 4, "Y")
    L = NEEDLE_L
    needle = rl.multi("instrument_spinal_needle_22g", [
        (rl.bevelled_needle(NEEDLE_D / 2, 0.2, L + 1, bevel_deg=20), m["steel"]),
        (rl.turned("hub", [(L, 0.8), (L + 0.5, 1.8), (L + 4, 2.2), (L + 4.5, 3.4), (L + 12, 3.5), (L + 12, 4.1), (L + 14, 4.1)]), m["hub"]),
        (sc.box("flat", (7, 9.5, 1.6), (L + 8, 0, 0), bevel=0.6), m["hub"]),
        (rl.turned("stylet", [(L + 14, 2.6), (L + 15.5, 2.8), (L + 16, 3.6), (L + 19, 3.6), (L + 19.6, 3.0)]), m["clear"]),
    ], I, up, (interspace_x(1), 0, 22.0))
    rl.helper("instrument_spinal_needle_22g_axis", needle, (0, 0, 20), I)
    objs["instrument_spinal_needle_22g"] = needle

    # Fenestrated drape over the patient (cloth simulation); the torso goes on beyond the modelled segment under it.
    ring = [(y, surf(0, y)) for y in span_pts(-HALF_Y, HALF_Y, 40)]
    torso = rl.loft("torso", [[(x, y * k, (z - BASE_Z) * k + BASE_Z) for y, z in ring] + [(x, HALF_Y * k, BASE_Z), (x, -HALF_Y * k, BASE_Z)]
                              for x, k in ((-190, 0.70), (-180, 0.86), (-120, 1.0), (120, 1.0), (180, 0.97), (190, 0.82))])
    wx, wy = WINDOW
    cloth = rl.drape("drape", (460, 420), (0, 0), 4.0, lambda x, y: surf(0, min(abs(y), 74.0)) + 1.2 + (1.0 if abs(y) < 12 else 0),
                     [torso, sc.box("tb", (800, 800, 10), (0, 0, BASE_Z - 5))],
                     hole=lambda x, y: abs(x) < wx - 0.1 and abs(y) < wy - 0.1, pinned=lambda x, y: abs(x) < wx + 8 and abs(y) < wy + 8)
    fab = rl.fabric("drape_fabric", (0.20, 0.47, 0.52))
    objs["environment_drape"] = sc.obj("environment_drape", cloth, [fab], E)
    objs["environment_table"] = sc.obj("environment_table", sc.box("tb", (500, 460, 10), (0, 0, BASE_Z - 5.4), bevel=3), [rl.fabric("underpad_fabric", (0.80, 0.86, 0.90))], E)
    rl.planar_uv(objs["environment_table"])

    skin = objs["back_skin"]
    rl.crisp(skin, 50)
    rl.set_mask(skin, "mask_red", lambda x, y, z: 0.30 * math.exp(-((math.hypot(x, y) - 7) / 5) ** 2))
    rl.bake_look(skin, "lp_skin", lambda n: rl.skin_look(n, red="mask_red"), 2048)
    for n, name, look, px in (("back_subcutaneous", "lp_fat", rl.fat_look, 1024), ("back_paraspinal_muscle_left", "lp_muscle_l", rl.muscle_look, 1024),
                              ("back_paraspinal_muscle_right", "lp_muscle_r", rl.muscle_look, 1024)):
        rl.crisp(objs[n], 50)
        rl.bake_look(objs[n], name, look, px)
    for lv in LEVELS:
        rl.bake_look(objs[f"spine_{lv}_vertebra"], f"lp_bone_{lv}", rl.bone_look, 1024, ao=0.5)
    for lv in ("l2_l3", "l3_l4", "l4_l5"):
        rl.crisp(objs[f"spine_interspinous_ligament_{lv}"])
        rl.crisp(objs[f"spine_ligamentum_flavum_{lv}"])
        rl.bake_look(objs[f"spine_interspinous_ligament_{lv}"], f"lp_isl_{lv}", rl.ligament_look, 512)
        rl.bake_look(objs[f"spine_ligamentum_flavum_{lv}"], f"lp_flavum_{lv}", rl.flavum_look, 256)
    rl.bake_look(objs["spine_supraspinous_ligament"], "lp_ssl", rl.ligament_look, 512)

    for n, at in (("back_skin", (20, -24, surf(20, -24))), ("back_subcutaneous", (-30, -20, surf(-30, -20) - 6)), ("environment_drape", (70, -50, surf(0, 50) + 2)),
                  ("guide_l3_l4_entry", (0, 0, 0.5))):
        rl.helper(n + "_label", objs[n], at, A if n.startswith("back") else E)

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
    assert abs(surf(interspace_x(1), 0)) < 1e-3, "skin must be at z = 0 at the entry site"
    # the L3-L4 midline path from skin to CSF must not hit bone
    x = interspace_x(1)
    for lv in ("l3", "l4"):
        blo, bhi = sc.bounds_mm(objs[f"spine_{lv}_vertebra"])
        assert x < blo[0] - 1.5 or x > bhi[0] + 1.5, ("the vertebrae (and so their convex contact hulls) must leave the midline path free", lv, blo, bhi)
    n_lo, n_hi = sc.bounds_mm(objs["instrument_spinal_needle_22g"])
    assert abs((n_hi[2] - n_lo[2]) - (NEEDLE_L + 19.6)) < 0.1
    assert -Z_SAC + SAC_R < NEEDLE_L, "CSF must be within needle reach"
    print("[check] lumbar puncture geometry OK; skin->CSF", round(-(Z_LF_BOT - EPIDURAL - DURA_T), 2), "mm")


def procedure():
    return {
        "schema": 1, "id": PKG,
        "title": "Lumbar puncture at L3-L4 (midline approach)",
        "validationStatus": "draft",
        "disclaimer": "Draft, not clinically reviewed. Illustrative parametric spine, not imaging-derived. For training research only; not for clinical use. Metrics are descriptive and do not indicate clinical competence.",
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
              "provenance": SRC_BODY if lv in ("l3", "l4") else "unverified (reuses L3/L4 values)"} for lv in LEVELS]
          + [{"id": f"muscle-{s}", "name": f"Paraspinal muscles, {s}", "node": f"back_paraspinal_muscle_{s}", "provenance": "unverified, visual"} for s in ("left", "right")]
          + [{"id": "drape", "name": "Sterile drape", "node": "environment_drape", "provenance": "Visual only"}],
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
             "source": "Descriptive measure; no reference value (Literature & Research/architecture/10 section 5)"},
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
        "geometry": "ILLUSTRATIVE parametric lumbar spine L2-L5 (smoothed processes, kidney-shaped bodies) with layered soft tissue, baked procedural textures and a cloth-simulated drape; not imaging-derived. Not for clinical use.",
        "generator": "Simulations/pipeline/blender/assets/build_sim_lumbar_puncture.py",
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
    env = ("environment_drape", "environment_table")
    soft = ["back_skin", "back_subcutaneous", "back_paraspinal_muscle_left", "back_paraspinal_muscle_right", "guide_l3_l4_entry", *env]
    sc.render_previews(scene, objs, [
        ("overview.png", (-130, -270, 190), (0, 0, -15), (), (), 0),
        ("section.png", (-60, -250, 30), (0, 0, -45), (*env, "back_paraspinal_muscle_right"), ["back_skin", "back_subcutaneous"], 0),
        ("spine.png", (-120, -190, 50), (0, 0, -55), soft, (), 0),
    ], "lumbar_puncture", env=rl.studio_env())
    print("[build] done")


if __name__ == "__main__":
    main()
