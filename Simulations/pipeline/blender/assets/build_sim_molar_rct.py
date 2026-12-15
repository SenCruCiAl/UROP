"""Root canal track: mandibular first molar (FDI 46), three canals (MB, ML, D), two roots.

Format: endodontic access + multi-canal negotiation; adds the mesial-root 'danger zone' (thin furcal dentin).
Run: blender -b --factory-startup --python Simulations/pipeline/blender/assets/build_sim_molar_rct.py
Draft, not clinically reviewed. ILLUSTRATIVE parametric tooth (superellipse crown, swept elliptical roots), not CT-derived.
Axes (mm): x mesio-distal (+x = distal), y bucco-lingual (+y = lingual), z up; origin at the centre of the CEJ.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix, Vector  # noqa: E402

import build_endo_root_canal as endo  # noqa: E402  (instrument builders + materials of the incisor package)
import realism as rl  # noqa: E402
import sim_common as sc  # noqa: E402

PKG = "endo.mandibular-molar-rct"
BLEND = os.path.join(sc.HERE, "sim_molar_rct.blend")

SRC_JOHN = ("John et al. 2025, J Dent Sci 21(1):265-273, doi:10.1016/j.jds.2025.08.026 (CBCT, Malay M1): crown height 6.75 (0.86) mm, "
            "mesial root length 12.69 (1.77) mm, anatomical (CEJ) landmarks")
SRC_MD = "Max mesiodistal crown diameter 11.13 +/- 0.40 mm, Taiwanese casts, molars without distolingual root (PMC6395370, search summary)"
SRC_BL = "Mesiodistal crown measure exceeds buccolingual by ~1 mm (IntechOpen chapter 86255, dental anatomy); BL derived as MD - 1.0"
SRC_CURV_M = "Mesial canals mean Schneider angle 25.3 deg, micro-CT of mandibular first/second molars (Tang et al., BMC Oral Health 2025;25:297)"
SRC_CURV_D = "Distobuccal/distolingual canals ~13.8 deg in three-rooted mandibular first molars (J Endod, Part II curvature study); applied to the single distal canal: unverified"
SRC_APICAL = "Median canal diameter 1 mm from the apex: MB 0.40, ML 0.38, D 0.46 mm (Wu et al., cited in Int J Oral Sci 2017, ijos201729; secondary)"
SRC_DANGER = "Mesial-root distal wall ~1.18 mm, 0-4 mm below the furcation, before preparation (Shi et al. 2023, CBCT, doaj 0c5b5dcf43114a78ae9249a903933ec2)"
SRC_TRUNK = "Derived: mesial root length 12.69 (John 2025) minus interradicular-bone-to-apex 9.94 mm (Theye et al., micro-CT review PMC10228077); different landmarks, unverified"

# CLINICIAN-REVIEW: see Project Info/review-queue.md (mandibular molar)
CROWN_H, ROOT_L = 6.75, 12.69
MD, BL = 11.13, 10.13
TRUNK = 2.75
CURV_M, CURV_D = 25.3, 13.8
APICAL_D = {"mb": 0.40, "ml": 0.38, "d": 0.46}
DANGER_WALL = 1.18
# Unverified visual choices
CUSP_H, N_SUPER = 2.2, 2.6           # cusp height above the central fossa; superellipse exponent of the crown outline
CERV, Z_HOC = 0.78, 3.0              # CEJ outline as a fraction of the height-of-contour outline; height of contour
ROOT_X = {"m": -2.5, "d": 2.5}
ROOT_HALF = {"m": (1.70, 3.4), "d": (1.85, 3.0)}  # (MD, BL) half widths at the furcation (inside the trunk outline)
APEX_HALF = {"m": (0.5, 1.0), "d": (0.6, 0.8)}
ORIFICE_R = 0.45
CH_FLOOR, CH_ROOF, CH_HALF = -1.0, 3.2, (3.3, 2.4)
CANAL_SHORT = 0.5                    # canal ends 0.5 mm short of the root tip (prototype convention, review-queue #2)
CUSPS = [(-0.55, -0.55, 2.0), (0.05, -0.62, 2.0), (0.60, -0.35, 1.8), (-0.50, 0.55, 2.2), (0.35, 0.55, 2.2)]  # MB DB D ML DL


def superellipse(th, a, b, n=N_SUPER):
    c, s = math.cos(th), math.sin(th)
    return (a * math.copysign(abs(c) ** (2 / n), c), b * math.copysign(abs(s) ** (2 / n), s))


def fissure(x, y):
    """0..1 depth of the groove pattern between the five cusps (visual): central groove plus buccal, distobuccal and lingual."""
    a, b = MD / 2, BL / 2
    cy = 0.10 * b * math.sin(4.2 * x / a)
    g = math.exp(-((y - cy) / 0.20) ** 2) * sc.smooth((0.66 * a - abs(x)) / 0.8)
    for gx, side, slant in ((-0.24 * a, -1, 0.05), (0.34 * a, -1, 0.10), (-0.08 * a, 1, 0.12)):
        if side * y > 0:
            g = max(g, 0.9 * math.exp(-((x - gx - slant * y) / 0.20) ** 2) * sc.smooth((0.80 * b - abs(y)) / 0.8))
    return g


def occlusal_h(x, y):
    a, b = MD / 2, BL / 2
    raw = lambda px, py: sum(h * math.exp(-((px - cx * a) ** 2 + (py - cy * b) ** 2) / (2 * 1.7 ** 2)) for cx, cy, h in CUSPS)  # noqa: E731
    peak = max(raw(cx * a, cy * b) for cx, cy, _ in CUSPS)
    return CROWN_H - CUSP_H + CUSP_H * raw(x, y) / peak - 0.45 * fissure(x, y)


def crown_pos(th, s):
    """Crown + root trunk surface; s = 0 occlusal centre, s = 1 bottom of the trunk."""
    a, b = MD / 2, BL / 2
    s1 = 0.35
    if s <= s1:
        q = s / s1
        x, y = superellipse(th, a * 0.7 * q, b * 0.7 * q)
        return (x, y, occlusal_h(x, y))
    t = (s - s1) / (1 - s1)
    rx, ry = superellipse(th, a * 0.7, b * 0.7)
    z_rim, z_bot = occlusal_h(rx, ry), -TRUNK - 0.3
    z = sc.lerp(z_rim, z_bot, min(1.0, t / 0.92))
    if z >= Z_HOC:
        k = sc.lerp(1.0, 0.7, sc.smooth((z - Z_HOC) / max(0.01, z_rim - Z_HOC)))
    elif z >= 0:
        k = sc.lerp(CERV, 1.0, sc.smooth(z / Z_HOC))
    else:
        k = CERV * (1 - 0.06 * (-z) / TRUNK)
    if t > 0.92:
        k *= max(0.0, 1 - (t - 0.92) / 0.08)
    x, y = superellipse(th, a * k, b * k)
    return (x, y, z)


def root_center_x(root, z):
    """Root/canal centreline x at height z: straight to 55% of the root, then a parabolic distal bend."""
    curve_start = -TRUNK - 0.55 * (ROOT_L - TRUNK)
    if z >= curve_start:
        return ROOT_X[root]
    span = ROOT_L + curve_start
    k = math.tan(math.radians(CURV_M if root == "m" else CURV_D)) / (2 * span)
    return ROOT_X[root] + k * (curve_start - z) ** 2


def root_half(root, z):
    """(MD, BL) half widths: constant above the furcation, then a smooth taper to the apex."""
    top = -TRUNK
    if z >= top:
        return ROOT_HALF[root]
    t = (top - z) / (ROOT_L + top)
    return tuple(sc.lerp(f, p, t ** 1.3) for f, p in zip(ROOT_HALF[root], APEX_HALF[root]))


def zs(z0, z1, step=0.4):
    n = max(2, round(abs(z1 - z0) / step))
    return [z0 + (z1 - z0) * i / n for i in range(n + 1)]


def root_mesh(root):
    z_list = zs(0.5, -ROOT_L + 0.3)
    pts = [(root_center_x(root, z), 0, z) for z in z_list] + [(root_center_x(root, -ROOT_L), 0, -ROOT_L)]
    radii = [root_half(root, z) for z in z_list] + [(0.05, 0.05)]
    return sc.tube(f"root_{root}", pts, radii, 32, ref=(1, 0, 0))


def canal_y(canal, z):
    if canal == "d":
        return 0.0
    bl = root_half("m", z)[1] / ROOT_HALF["m"][1]
    return (-1.8 if canal == "mb" else 1.8) * bl ** 0.7


CANAL_TOP = (CH_FLOOR + CH_ROOF) / 2   # canals start inside the chamber so the orifices open into it


def canal_r(canal, z):
    t = (CANAL_TOP - z) / (CANAL_TOP + ROOT_L - CANAL_SHORT)
    r = sc.lerp(ORIFICE_R, APICAL_D[canal] / 2, min(1.0, max(0.0, t)))
    return (r, r * (2.0 if canal == "d" else 1.0))  # distal canal is wider bucco-lingually (visual)


def canal_pts(canal):
    root = "d" if canal == "d" else "m"
    z_list = zs(CANAL_TOP, -ROOT_L + CANAL_SHORT, 0.3)
    return [(root_center_x(root, z), canal_y(canal, z), z) for z in z_list], [canal_r(canal, z) for z in z_list]


def chamber_pos(th, s):
    hx, hy = CH_HALF
    x, y = superellipse(th, hx * math.sin(math.pi * s), hy * math.sin(math.pi * s), 3.0)
    roof = CH_ROOF + sum(0.7 * math.exp(-((x - cx * hx) ** 2 + (y - cy * hy) ** 2) / 1.2) for cx, cy, _ in CUSPS)
    z = sc.lerp(roof, CH_FLOOR, sc.smooth(s * 1.15 - 0.075))
    return (x, y, z)


def crest(x):
    """Gum height along the ridge: scalloped, with a papilla between the teeth."""
    return 1.1 + 1.5 * math.exp(-((abs(x) - MD / 2) / 1.0) ** 2)


def solid_tooth(tris):
    """Crown and both roots fused into one smooth surface, without the pulp space."""
    return rl.organic("tooth", [sc.blob("crown", crown_pos, 160, 130), root_mesh("m"), root_mesh("d")], 0.10, 2, tris)


def build():
    scene, pkg, subs = sc.new_scene(PKG)
    A, I, E = subs["Anatomy"], subs["Instruments"], subs["Environment"]
    m = {n: endo.make_material(n) for n in endo.MATERIALS}
    plain = sc.material("mat_unbaked", (0.8, 0.8, 0.8))
    tooth = sc.obj("tooth_46_body", solid_tooth(30000), [plain], A)
    body = solid_tooth(9000)  # lighter copy for the sockets and the neighbouring teeth
    objs = {"tooth_46_body": tooth}
    objs["tooth_46_pulp_chamber"] = sc.obj("tooth_46_pulp_chamber", sc.blob("ch", chamber_pos, 40, 24), [m["mat_pulp"]], A)
    for c in ("mb", "ml", "d"):
        pts, radii = canal_pts(c)
        objs[f"tooth_46_canal_{c}"] = sc.obj(f"tooth_46_canal_{c}", sc.tube(c, pts, radii, 16, ref=(1, 0, 0)), [m["mat_pulp"]], A)
    for n in ("tooth_46_pulp_chamber", "tooth_46_canal_mb", "tooth_46_canal_ml", "tooth_46_canal_d"):
        sc.boolean(tooth, objs[n])           # hollow pulp space so the section shows the canals

    # Gum ridge with sockets, second premolar and second molar (visual only: scaled copies of the same parametric tooth).
    mates = []
    for x, sx, sy, flip in ((-MD / 2 - 3.55, 0.63, 0.80, 1), (MD / 2 + 5.15, 0.92, 0.96, 1)):
        me = body.copy()
        me.transform(Matrix.Translation(Vector((x, 0, -0.2)) * sc.MM) @ Matrix.Diagonal((sx * flip, sy, 0.94, 1)))
        mates.append(me)
    gum = sc.obj("holder_training_block", rl.gum_ridge("gum", 40.0, 8.0, ROOT_L + 3.5, crest), [plain], E)
    for me in (*mates, body):
        o = sc.scratch_obj(me.copy())
        sc.boolean(gum, o)
        sc.drop(o)
    objs["holder_training_block"] = gum
    objs["environment_adjacent_teeth"] = sc.obj("environment_adjacent_teeth", sc.join_meshes("adjacent", mates), [plain], E)

    objs["instrument_access_bur"] = endo.build_bur([m["mat_steel"], m["mat_bur_head"]], I, (9 * sc.MM, 0, 13 * sc.MM))
    objs["instrument_kfile_15"] = endo.build_kfile([m["mat_steel"], m["mat_handle_iso_15"]], I, (16 * sc.MM, 0, 13 * sc.MM))
    objs["instrument_gutta_percha_30"] = endo.build_gp(m["mat_gutta_percha"], I, (21 * sc.MM, 0, 13 * sc.MM))
    objs["instrument_handpiece"] = scene.objects["instrument_handpiece"]

    rl.set_mask(tooth, "mask_fissure", lambda x, y, z: fissure(x, y) ** 2 if z > 3.8 else 0.0)
    rl.bake_look(tooth, "molar_tooth", rl.tooth_look(0.0, CROWN_H), 2048)
    rl.bake_look(objs["environment_adjacent_teeth"], "molar_neighbours", rl.tooth_look(0.0, CROWN_H), 1024)
    rl.crisp(gum, 50)
    rl.bake_look(gum, "molar_gum", rl.gum_look, 2048, ao=0.25)
    for n, at in (("tooth_46_body", (0, -5.0, 3.0)), ("holder_training_block", (-4, -7.5, -7)), ("environment_adjacent_teeth", (-9.1, -3.8, 3.0))):
        rl.helper(n + "_label", objs[n], at, A if n.startswith("tooth") else E)
    sc.tag(objs, {"tooth_46_body": "; ".join([SRC_JOHN, SRC_MD, SRC_BL, SRC_TRUNK, SRC_DANGER]),
                  "tooth_46_canal_mb": SRC_CURV_M + "; " + SRC_APICAL, "tooth_46_canal_ml": SRC_CURV_M + "; " + SRC_APICAL,
                  "tooth_46_canal_d": SRC_CURV_D + "; " + SRC_APICAL})
    return scene, pkg, objs


def self_check(objs):
    lo, hi = sc.bounds_mm(objs["tooth_46_body"])
    assert abs(hi[2] - CROWN_H) < 0.05, hi                  # cusp tips at the sourced crown height above the CEJ
    assert abs(lo[2] + ROOT_L) < 0.1, lo                    # apex at the sourced root length below the CEJ
    assert abs((hi[0] - lo[0]) - MD) < 0.15 and abs((hi[1] - lo[1]) - BL) < 0.15, (lo, hi)
    for c in ("mb", "ml", "d"):
        pts, radii = canal_pts(c)
        assert abs(2 * radii[-1][0] - APICAL_D[c]) < 1e-6
        root = "d" if c == "d" else "m"
        for p, r in zip(pts, radii):                         # canal stays inside its root with dentin around it
            hx, hy = root_half(root, p[2]) if p[2] < -TRUNK else (9, 9)
            assert abs(p[0] - root_center_x(root, p[2])) + r[0] < hx and abs(p[1]) + r[1] < hy, (c, p)
    z = -TRUNK - 2.0                                         # danger zone: distal (furcal) wall of the mesial canals
    wall = root_half("m", z)[0] - canal_r("mb", z)[0]
    assert abs(wall - DANGER_WALL) < 0.15, wall
    print(f"[check] molar geometry OK; danger-zone wall {wall:.2f} mm (source {DANGER_WALL})")


def procedure():
    canals = {"mb": "mesiobuccal", "ml": "mesiolingual", "d": "distal"}
    return {
        "schema": 1, "id": PKG,
        "title": "Root canal treatment: mandibular first molar (three canals)",
        "validationStatus": "draft",
        "disclaimer": "Draft, not clinically reviewed. Illustrative parametric tooth, not CT-derived; one canal configuration (2 mesial, 1 distal) of several that occur. For training research only; not for clinical use. Metrics are descriptive and do not indicate clinical competence.",
        "anatomy": [
            {"id": "tooth", "name": "Tooth (enamel crown, dentin, roots)", "node": "tooth_46_body", "provenance": SRC_JOHN},
            {"id": "pulp-chamber", "name": "Pulp chamber", "node": "tooth_46_pulp_chamber", "provenance": "unverified, visual"},
        ] + [{"id": f"canal-{c}", "name": f"Canal, {n}", "node": f"tooth_46_canal_{c}",
              "provenance": (SRC_CURV_D if c == "d" else SRC_CURV_M) + "; " + SRC_APICAL} for c, n in canals.items()]
          + [{"id": "holder", "name": "Gum and jaw (visual only)", "node": "holder_training_block", "provenance": "Visual only, not anatomical"},
             {"id": "adjacent-teeth", "name": "Neighbouring teeth (visual only)", "node": "environment_adjacent_teeth", "provenance": "Visual only: scaled copies of the parametric tooth"}],
        "instruments": [
            {"id": "access-bur", "name": "Access bur", "node": "instrument_access_bur",
             "dimensions": {"headDiameter": sc.sourced(endo.BUR_HEAD_D, "mm"), "overallLength": sc.sourced(endo.BUR_LEN, "mm")}},
            {"id": "k-file-15", "name": "K-file ISO 15", "node": "instrument_kfile_15",
             "dimensions": {"tipDiameter": sc.sourced(endo.KFILE_TIP_D, "mm"), "taper": sc.sourced(endo.KFILE_TAPER, "mm/mm"),
                            "lengthTipToHandle": sc.sourced(endo.KFILE_LEN, "mm")}},
            {"id": "gutta-percha-30", "name": "Gutta-percha point ISO 30", "node": "instrument_gutta_percha_30",
             "dimensions": {"tipDiameter": sc.sourced(endo.GP_TIP_D, "mm"), "length": sc.sourced(endo.GP_LEN, "mm")}},
        ],
        "steps": [
            {"id": "access-opening", "title": "Access opening", "goal": "Open the occlusal surface with the bur until the pulp chamber is reached.",
             "instruments": ["access-bur"], "completeOn": {"event": "chamber_reached"}},
        ] + [{"id": f"locate-{c}", "title": f"Locate the {n} canal", "goal": f"Find the {n} orifice and enter the canal with the file.",
              "instruments": ["k-file-15"], "completeOn": {"event": f"canal_{c}_entered"}} for c, n in canals.items()] + [
            {"id": "working-length", "title": "Working length (all canals)", "goal": "Record a working length for each canal.", "instruments": ["k-file-15"], "completeOn": "manual"},
            {"id": "cleaning-shaping", "title": "Cleaning and shaping", "goal": "Shape each canal to its working length; keep the mesial canals away from the furcal (distal) wall.",
             "instruments": ["k-file-15"], "completeOn": "manual"},
            {"id": "obturation", "title": "Obturation", "goal": "Fill each canal to its working length.", "instruments": ["gutta-percha-30"], "completeOn": "manual"},
        ],
        "errors": [
            {"id": "perforation", "name": "Perforation", "event": "perforation",
             "definition": "An instrument tip passes from inside the pulp space through the outer surface of tooth_46_body (includes strip perforation of the mesial root's furcal wall). Geometric contact event, no force model."},
            {"id": "over-instrumentation", "name": "Over-instrumentation", "event": "apex_overshoot",
             "definition": "A file or gutta-percha tip is advanced past the apical end of any tooth_46_canal_* (the modelled apex)."},
        ],
        "metrics": [
            {"id": "step-duration", "name": "Time per step", "unit": "s", "definition": "Time from step start to completion, per step.",
             "source": "Descriptive measure; no reference value (Literature & Research/architecture/10 section 5)"},
            {"id": "error-event-count", "name": "Perforations", "unit": "count", "definition": "Number of perforation events.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "count", "event": "perforation"}},
            {"id": "max-canal-depth", "name": "Maximum instrument depth into any canal", "unit": "mm",
             "definition": "Largest distance an instrument tip travelled from where it entered a canal, in model millimetres.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "max", "event": "canal_exited", "field": "maxDepthMm"}},
            {"id": "time-to-find-ml", "name": "Time to locate the mesiolingual canal", "unit": "s", "definition": "Duration of the locate-ml step.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "stepDuration", "step": "locate-ml"}},
        ],
        "zones": [{"node": "tooth_46_pulp_chamber", "enterEvent": "chamber_reached"}] +
                 [{"node": f"tooth_46_canal_{c}", "enterEvent": f"canal_{c}_entered", "exitEvent": "canal_exited"} for c in canals],
    }


def main():
    scene, pkg, objs = build()
    self_check(objs)
    sc.export(scene, pkg, PKG, BLEND)
    sc.write_json(PKG, "procedure.json", procedure())
    sc.write_provenance(PKG, objs, {
        "geometry": "ILLUSTRATIVE parametric mandibular first molar (5-cusp superellipse crown with grooves, two swept elliptical roots, 3 canals, baked procedural textures), not CT-derived. Gum ridge and neighbouring teeth are visual only. "
                    "Enamel is a material on the crown surface, not a separate layer. Not for clinical use.",
        "generator": "Simulations/pipeline/blender/assets/build_sim_molar_rct.py",
        "units": "metres in the glb (+Y up, glTF); values below in mm",
        "tooth": {
            "type": "Mandibular first molar (FDI 46 used as a label)",
            "crownHeight": sc.sourced(CROWN_H, "mm", SRC_JOHN), "mesialRootLength": sc.sourced(ROOT_L, "mm", SRC_JOHN),
            "distalRootLength": sc.sourced(ROOT_L, "mm", "unverified: set equal to the mesial root (no distal value in the source)"),
            "crownMesioDistal": sc.sourced(MD, "mm", SRC_MD), "crownBuccoLingual": sc.sourced(BL, "mm", SRC_BL),
            "rootTrunk": sc.sourced(TRUNK, "mm", SRC_TRUNK),
            "mesialCanalCurvature": sc.sourced(CURV_M, "deg", SRC_CURV_M), "distalCanalCurvature": sc.sourced(CURV_D, "deg", SRC_CURV_D),
            **{f"apicalDiameter_{c}": sc.sourced(d, "mm", SRC_APICAL) for c, d in APICAL_D.items()},
            "mesialRootFurcalWall": sc.sourced(DANGER_WALL, "mm", SRC_DANGER),
            "cuspHeight": sc.sourced(CUSP_H, "mm"), "cejOutlineFraction": sc.sourced(CERV, "ratio"),
            "canalOrificeRadius": sc.sourced(ORIFICE_R, "mm"), "chamberFloor": sc.sourced(CH_FLOOR, "mm above CEJ"),
            "chamberRoof": sc.sourced(CH_ROOF, "mm above CEJ"), "canalShortOfRootTip": sc.sourced(CANAL_SHORT, "mm", endo.PROTO_SRC),
        },
    })
    hide = ("instrument_access_bur", "instrument_handpiece", "instrument_kfile_15", "instrument_gutta_percha_30", "holder_training_block", "environment_adjacent_teeth")
    sc.render_previews(scene, objs, [
        ("overview.png", (-24, -52, 34), (4, 0, 3), (), (), -1000),
        ("tooth.png", (-22, -32, 12), (0, 0, -3), hide, (), -1000),
        ("section_mesial_root.png", (-2.5, -45, -4), (-2.5, 0, -4), hide, ["tooth_46_body", "tooth_46_canal_mb", "tooth_46_pulp_chamber"], -1.8),
        ("section_mid.png", (0, -45, -3), (0, 0, -3), hide, ["tooth_46_body", "tooth_46_pulp_chamber", "tooth_46_canal_mb", "tooth_46_canal_ml", "tooth_46_canal_d"], 0.0),
    ], "molar_rct", env=rl.studio_env())
    print("[build] done")


if __name__ == "__main__":
    main()
