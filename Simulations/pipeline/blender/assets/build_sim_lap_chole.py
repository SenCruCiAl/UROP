"""Simulation 4 (complexity 4): laparoscopic cholecystectomy (critical view of safety, clipping).

Format: minimally invasive, multi-port, multi-instrument; several organs, ducts and vessels; structures that must be
identified before division and structures that must not be injured.
Run: blender -b --factory-startup --python Simulations/pipeline/blender/assets/build_sim_lap_chole.py
Draft, not clinically reviewed. ILLUSTRATIVE organ shapes and layout (not imaging-derived); key calibres/lengths sourced.
The liver is drawn already lifted, so the gallbladder bed, ducts and arteries face the camera and the ports.
Axes (mm): x cranial (+x = head), y patient left (+y), z anterior (up, patient supine). Origin ~ centre of the abdomen.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import realism as rl  # noqa: E402
import sim_common as sc  # noqa: E402

PKG = "gi.lap-cholecystectomy"
BLEND = os.path.join(sc.HERE, "sim_lap_chole.blend")

SRC_GB = "Gallbladder ~7-10 cm long, ~4 cm wide (StatPearls NBK459288); length < 10 cm, transverse < 4-5 cm (radiology reference)"
SRC_CD = "Cystic duct ~2-3 cm long (older description cited in Ultrasound of Bile Ducts review, PMC11988351); diameter upper limit 5 mm (radiology reference)"
SRC_CBD = "Common bile duct ~6 mm (4-7 mm; 95% < 6 mm, PMC6977745), length ~7 cm (anatomy references; reported 5-15 cm)"
SRC_CA = "Cystic artery mean diameter 1.6 mm (82 cadavers, Dandekar 2016, PMC5086348); mean length 15.90 +/- 7.36 mm (60 specimens, Rev Fac Med UNAL)"
SRC_PORTS = "12 mm umbilical, 12 mm epigastric, 2 x 5 mm right flank trocars (laparoscopic cholecystectomy protocol, search summary)"
SRC_CVS = "Critical view of safety, Strasberg 1995: hepatocystic triangle cleared, lower gallbladder off the cystic plate, two structures entering the gallbladder"

# CLINICIAN-REVIEW: see Project Info/review-queue.md (lap chole)
GB_LEN, GB_W = 85.0, 40.0        # within sourced ranges
CD_LEN, CD_D = 25.0, 3.0         # length sourced range midpoint; diameter unverified (below the 5 mm upper limit)
CBD_D, CBD_LEN = 6.0, 70.0
CHD_D = 5.0                      # unverified
CA_D, CA_LEN = 1.6, 15.9
RHA_D = 3.0                      # unverified
WALL_T = 20.0                    # unverified abdominal wall thickness
PORTS = {"umbilical": (12.0, (0, 0)), "epigastric": (12.0, (150, 5)), "right_flank_upper": (5.0, (110, -125)),
         "right_flank_lower": (5.0, (40, -135))}
SHAFT_LEN = 330.0                # unverified, typical instrument shaft


def poly_len(pts):
    return sum((Vector(b) - Vector(a)).length for a, b in zip(pts, pts[1:]))


def curve(a, b, bulge=(0, 0, 0), n=12):
    """Quadratic curve from a to b bowed by bulge at the middle (mm)."""
    a, b, c = Vector(a), Vector(b), (Vector(a) + Vector(b)) / 2 + Vector(bulge)
    return [tuple((1 - t) ** 2 * a + 2 * (1 - t) * t * c + t * t * b) for t in (k / n for k in range(n + 1))]


def scaled_to(pts, length):
    """Shift the end point along the last direction so the polyline has the given length (keeps the start)."""
    pts = [Vector(p) for p in pts]
    s = length / poly_len(pts)
    base = pts[0]
    return [tuple(base + (p - base) * s) for p in pts]


# Layout (visual, unverified): everything hangs on the lifted liver's under-surface, a plane through O. Local axes (mm):
# u = medial (patient left), v = up the surface toward the liver edge, w = out of the surface toward the instruments.
O = Vector((112, -34, -16))
W = Vector((-0.66, -0.26, 0.70)).normalized()
V = (Vector((0, 0, 1)) - W * W.z).normalized()
U = V.cross(W)
if U.y < 0:
    U = -U


def at(u, v, w):
    return O + U * u + V * v + W * w


NECK, GB_AXIS = at(-13, 1, 9), None
FUNDUS = at(-30, 84, 15)
GB_AXIS = (NECK - FUNDUS).normalized()
FUNDUS = NECK - GB_AXIS * GB_LEN
CD_PTS = scaled_to(curve(NECK, at(8, -12, 8), (0, 0, -5)), CD_LEN)
JUNCTION = Vector(CD_PTS[-1])
CHD_PTS = curve(JUNCTION, at(17, 38, -7), tuple(W * 5), 12)
CBD_PTS = scaled_to(curve(JUNCTION, at(12, -70, -14), tuple(W * 3), 16), CBD_LEN)
RHA_PTS = curve(at(56, -6, -6), at(-9, 34, -3.0), tuple(W * 7), 60)
CA_END = NECK - GB_AXIS * 15 + U * 2.0     # on the gallbladder wall near the neck
CA_START = min((Vector(p) for p in RHA_PTS), key=lambda p: abs((p - CA_END).length - CA_LEN * 0.97))
DOME, FLOOR_Z = (230, 170, 140), -78.0


def build():
    scene, pkg, subs = sc.new_scene(PKG)
    A, I, E = subs["Anatomy"], subs["Instruments"], subs["Environment"]
    m = {
        "artery": sc.material("mat_artery", (0.74, 0.08, 0.09), roughness=0.22),
        "guide": sc.material("mat_guide_target", (0.20, 0.85, 0.45), roughness=0.4, alpha=0.35),
        "steel": sc.material("mat_steel", (0.82, 0.83, 0.84), metallic=1.0, roughness=0.22),
        "black": sc.material("mat_instrument_black", (0.05, 0.05, 0.06), roughness=0.38),
        "handle": sc.material("mat_handle_blue", (0.12, 0.28, 0.50), roughness=0.4),
        "lens": sc.material("mat_lens", (0.35, 0.50, 0.65), metallic=0.4, roughness=0.05),
        "port": sc.material("mat_trocar", (0.86, 0.88, 0.90), roughness=0.15, alpha=0.6),
        "valve": sc.material("mat_trocar_head", (0.20, 0.42, 0.62), roughness=0.35),
    }
    plain = sc.material("mat_unbaked", (0.8, 0.8, 0.8))
    objs = {}

    def wall_point(x, y, inset=0.0):
        """Point on the outer dome above (x, y), moved inwards by inset along z."""
        z = DOME[2] * math.sqrt(max(0.0, 1 - (x / DOME[0]) ** 2 - (y / DOME[1]) ** 2))
        return Vector((x, y, z - inset))

    # Instruments: origin at the tip, shaft out through the port. The long shaft and handle are a carried child part, so
    # the view frames the operative field and only the working end glows.
    c = (NECK + JUNCTION + at(15, 26, 2) + at(-12, 22, 4)) / 4
    cd_mid = Vector(CD_PTS[len(CD_PTS) // 2])
    tips = {"umbilical": at(-2, 22, 75), "right_flank_lower": FUNDUS - GB_AXIS * 2 + W * 32,
            "right_flank_upper": c + W * 26, "epigastric": cd_mid + W * 34 + V * 4}
    axes = {p: (wall_point(*PORTS[p][1]) - t).normalized() for p, t in tips.items()}

    # Abdominal wall (insufflated dome), cut away on the patient's right so the field is visible; the two flank
    # trocars stay in place where the wall was. Cut edges show skin, fat, muscle and peritoneum.
    wall = sc.scratch_obj(sc.ellipsoid("w", DOME, (0, 0, 0), 128, 80))
    for me in (sc.ellipsoid("wi", tuple(d - WALL_T for d in DOME), (0, 0, 0), 96, 60), sc.box("wb", (600, 600, 300), (0, 0, FLOOR_Z - 150)), sc.tube("window", [(30, -400, 0), (30, -32, 12)], [(165, 190)] * 2, 64, ref=(1, 0, 0))):
        o = sc.scratch_obj(me)
        sc.boolean(wall, o)
        sc.drop(o)
    for p, (d, xy) in PORTS.items():
        hole = sc.scratch_obj(sc.tube("h", [wall_point(*xy) + axes[p] * k for k in (50, -30)], [d / 2 + 1.0] * 2, 24))
        sc.boolean(wall, hole)
        sc.drop(hole)
    wall_mesh = wall.data.copy()
    sc.drop(wall)
    objs["environment_abdomen_wall"] = wall = sc.obj("environment_abdomen_wall", wall_mesh, [plain], E)
    for p, (d, xy) in PORTS.items():
        n = f"environment_port_trocar_{p}"
        ax = Matrix.Translation(wall_point(*xy) * sc.MM) @ axes[p].to_track_quat("X", "Z").to_matrix().to_4x4()
        r = d / 2
        o = rl.multi(n, [
            (sc.tube("t", [(x, 0, 0) for x in (-WALL_T - 28, -WALL_T - 22, 14)], [r + 0.5, r + 1.0, r + 1.0], 32), m["port"]),
            (sc.join_meshes("ribs", [sc.tube("rib", [(x, 0, 0), (x + 0.9, 0, 0)], [r + 1.5, r + 1.1], 32) for x in range(-32, 4, 4)]), m["port"]),
            (rl.turned("head", [(8, r + 2), (12, r + 6.5), (28, r + 7), (31, r + 5.5), (33, r + 5.5)], 40), m["valve"]),
            (sc.cylinder("tap", 2.2, 13.0, (20, 0, r + 5), (0, 0, 1), 16), m["valve"]),
            (sc.box("lever", (3.0, 12, 2.4), (20, 0, r + 17), bevel=0.8), m["port"]),
        ], E, ax)
        objs[n] = o

    # Liver: the lobe behind the under-surface plane, with a rounded free edge at the top.
    frame = Matrix((U, V, W)).transposed().to_4x4()
    frame.translation = O

    def local(me):
        me.transform(Matrix.Scale(sc.MM, 4) @ frame @ Matrix.Scale(1 / sc.MM, 4))
        return me

    def liver_deform(x, y, z):
        lump = 2.5 * math.sin(x / 17.0) * math.cos(y / 21.0)
        return (x, y + 0.10 * x, (0.05 * z + 0.5 * lump * max(0.0, 1 - z / 20) * 0.4) if z > 0 else z * (1 + 0.15 * math.sin(x / 40.0)))
    liver = rl.organic("liver_right_lobe", [local(sc.ellipsoid("lv", (92, 74, 58), (-8, 44, -5.5), 96, 64, liver_deform))], 1.6, 8, 26000)
    objs["liver_right_lobe"] = sc.obj("liver_right_lobe", liver, [plain], A)

    # Gallbladder: pear-shaped sweep from fundus to neck.
    n_gb = 40

    def gb_r(t):  # visual pear: round fundus, widest at 1/4, tapering to the neck
        if t >= 1:
            return 0.6
        if t < 0.25:
            return max(0.6, GB_W / 2 * math.sqrt(max(0.0, 1 - ((t - 0.25) / 0.25) ** 2)))
        return sc.lerp(sc.lerp(GB_W / 2, 3.2, sc.smooth((t - 0.25) / 0.75) ** 1.25), CD_D / 2, sc.smooth((t - 0.85) / 0.15))
    ts = [1 - math.cos(math.pi / 2 * k / 12) for k in range(12)]           # dense rings at the round fundus
    ts = [0.25 * t for t in ts] + [sc.lerp(0.25, 1.0, k / n_gb) for k in range(n_gb + 1)]
    gb_pts = [tuple(FUNDUS + GB_AXIS * (GB_LEN * t)) for t in ts]
    objs["gallbladder"] = sc.obj("gallbladder", sc.tube("gb", gb_pts, [gb_r(t) for t in ts], 56, ref=tuple(W)), [plain], A)
    folds = [CD_D / 2 * (1 + 0.14 * math.cos(2 * math.pi * k / 4)) for k in range(41)]  # faint spiral-fold beading
    cd = [Vector(a).lerp(Vector(b), f) for a, b in zip(CD_PTS, CD_PTS[1:]) for f in (0, 1 / 3, 2 / 3)] + [Vector(CD_PTS[-1])]
    objs["gallbladder_cystic_duct"] = sc.obj("gallbladder_cystic_duct", sc.tube("cd", cd, folds[:len(cd)], 20), [plain], A)
    objs["biliary_common_hepatic_duct"] = sc.obj("biliary_common_hepatic_duct", sc.tube("chd", CHD_PTS, [CHD_D / 2] * len(CHD_PTS), 24), [plain], A)
    objs["biliary_common_bile_duct"] = sc.obj("biliary_common_bile_duct", sc.tube("cbd", CBD_PTS, [CBD_D / 2] * len(CBD_PTS), 24), [plain], A)
    objs["artery_right_hepatic"] = sc.obj("artery_right_hepatic", sc.tube("rha", RHA_PTS, [RHA_D / 2] * len(RHA_PTS), 20), [m["artery"]], A)
    ca_pts = scaled_to(curve(CA_START, CA_END, tuple(W * 2.5), 12), CA_LEN)
    objs["artery_cystic"] = sc.obj("artery_cystic", sc.tube("ca", ca_pts, [CA_D / 2] * len(ca_pts), 16), [m["artery"]], A)

    # Duodenum and a bed of omental fat with bowel loops behind the field.
    def gut(name, pts, r, fold):
        pts = [Vector(a).lerp(Vector(b), f / 4) for a, b in zip(pts, pts[1:]) for f in range(4)] + [Vector(pts[-1])]
        k_end = len(pts) - 1
        return sc.tube(name, pts, [r * (1 + fold * math.sin(1.35 * k)) * min(1.0, 0.35 + 0.2 * min(k, k_end - k)) for k in range(k_end + 1)], 36, ref=(0, 0, 1))
    end = Vector(CBD_PTS[-1])
    duo = curve(end + Vector((26, -44, -4)), end + Vector((-34, 52, -8)), (-38, -14, -4), 16)
    objs["bowel_duodenum"] = sc.obj("bowel_duodenum", gut("du", duo, 14.0, 0.05), [plain], A)
    loops = [gut("l1", curve((-70, -120, -60), (-40, 110, -56), (60, 10, 14), 16), 17, 0.07),
             gut("l2", curve((-150, -70, -60), (-95, 100, -58), (40, 0, 10), 16), 18, 0.07),
             gut("l3", curve((-10, 120, -58), (120, 110, -56), (10, -30, 8), 14), 16, 0.07)]
    objs["environment_bowel_loops"] = sc.obj("environment_bowel_loops", sc.join_meshes("loops", loops), [plain], E)

    def bed(th, s):
        rr = math.sin(math.pi * s) ** 0.5 if s < 0.5 else math.sin(math.pi * s) ** 0.5
        x, y = 184 * rr * math.cos(th), 135 * rr * math.sin(th)
        lump = 5 * math.sin(x / 13.0) * math.cos(y / 11.0) + 3 * math.sin(x / 6.0 + y / 8.0)
        return (x, y, FLOOR_Z + (13 + lump if s < 0.5 else 0.5))
    objs["environment_omentum"] = sc.obj("environment_omentum", sc.blob("om", bed, 120, 80), [plain], E)

    # Guides: hepatocystic triangle (cystic duct, common hepatic duct, liver edge), fundus grasp site, clip sites.
    tri = [NECK + V * 3 + U * 3, JUNCTION + V * 6, at(11, 20, 5)]
    g = sum(tri, Vector()) / 3
    objs["guide_hepatocystic_triangle"] = sc.obj("guide_hepatocystic_triangle", rl.loft(
        "tri", [[tuple(g + (p - g) * 0.8 + W * h) for p in tri] for h in (2.0, 5.5)]), [m["guide"]], A)
    objs["guide_gallbladder_fundus"] = sc.obj("guide_gallbladder_fundus", sc.ellipsoid("gf", (8, 8, 8), tuple(FUNDUS + GB_AXIS * 12 + W * 17)), [m["guide"]], A)
    ca_mid = Vector(ca_pts[len(ca_pts) // 2])
    objs["guide_clip_cystic_duct"] = sc.obj("guide_clip_cystic_duct", sc.ellipsoid("cc", (3.6, 3.6, 3.6), tuple(cd_mid)), [m["guide"]], A)
    objs["guide_clip_cystic_artery"] = sc.obj("guide_clip_cystic_artery", sc.ellipsoid("ac", (3, 3, 3), tuple(ca_mid)), [m["guide"]], A)

    def instrument(name, port, r, head, handle):
        """head: [(mesh, material)] along +x with the tip at 0. handle: None for the laparoscope."""
        rot = axes[port].to_track_quat("X", "Z").to_matrix().to_4x4()
        o = rl.multi(name, head + [(sc.tube("s", [(26, 0, 0), (70, 0, 0)], [r, r], 24), m["steel"] if handle is None else m["black"])], I, rot, tips[port])
        L = SHAFT_LEN
        parts = [(sc.tube("s", [(70, 0, 0), (L, 0, 0)], [r, r], 24), m["steel"] if handle is None else m["black"])]
        if handle is None:  # eyepiece, light post, camera head
            parts += [(rl.turned("ocular", [(L, 6), (L + 10, 9), (L + 30, 9), (L + 34, 15), (L + 42, 15)]), m["steel"]),
                      (sc.cylinder("post", 3.5, 26.0, (L + 18, 0, 6), (0, 0, 1), 20), m["steel"]),
                      (rl.turned("camera", [(L + 42, 16), (L + 46, 18), (L + 92, 18), (L + 98, 13), (L + 106, 5)]), m["black"])]
        else:
            grip = [(L + 18, 0, -4), (L + 22, 0, -30), (L + 30, 0, -62)]
            lever = [(L + 6, 0, -5), (L - 4, 0, -30), (L - 12, 0, -56)]

            def ring(cx, cz, a, b):
                pts = [(cx + a * math.cos(q), 0, cz + b * math.sin(q)) for q in (2 * math.pi * k / 28 for k in range(29))]
                return sc.tube("ring", pts, [2.6] * 29, 12, ref=(0, 1, 0), caps=False)
            parts += [(rl.turned("knob", [(L - 6, r + 1), (L - 5, 9), (L + 5, 9), (L + 6, 7)], 12), m["black"]),
                      (rl.turned("body", [(L + 6, 7), (L + 10, 8.5), (L + 24, 8.5), (L + 30, 5)]), m[handle]),
                      (sc.tube("grip", grip, [(6, 4), (5, 3.5), (4, 3)], 16, ref=(1, 0, 0)), m[handle]),
                      (sc.tube("lever", lever, [(5, 3.5), (4.2, 3), (3.6, 2.8)], 16, ref=(1, 0, 0)), m[handle]),
                      (ring(L + 36, -78, 12, 17), m[handle]), (ring(L - 17, -70, 11, 14), m[handle])]
        tail = rl.multi(name + "_shaft", parts, I, rot)
        tail.parent = o
        rl.helper(name + "_axis", o, tuple(axes[port] * 40), I)
        objs[name], objs[name + "_shaft"] = o, tail

    def jaws(r, length, bend=0.0, teeth=True):
        out = []
        for s in (-1, 1):
            path = [(0, 0.25 * s), (length * 0.25, 0.9 * s), (length * 0.6, r * 0.62 * s), (length, r * 0.45 * s)]
            out.append(sc.tube("jaw", [(x, y, bend * (1 - x / length) ** 2) for x, y in path],
                               [(0.35, 0.6), (0.6, r * 0.5), (0.75, r * 0.62), (r * 0.5, r * 0.6)], 14, ref=(0, 1, 0)))
            if teeth:
                out += [sc.box("t", (0.5, 0.5, r * 0.8), (length * (0.28 + 0.06 * k), 0.45 * s, bend * 0.3), bevel=0.1) for k in range(6)]
        return out

    def working_end(r, length, **kw):
        return [(sc.join_meshes("jaws", jaws(r, length, **kw)), m["steel"]),
                (sc.tube("clevis", [(length - 2, 0, 0), (length + 3, 0, 0), (26, 0, 0)], [r * 0.75, r * 0.96, r * 0.98], 24), m["steel"])]
    instrument("instrument_laparoscope_10mm", "umbilical", 5.0, [
        (rl.turned("tip", [(0, 3.6), (0.2, 4.6), (0.8, 5.0), (26, 5.0)]), m["steel"]), (rl.turned("glass", [(-0.15, 3.4), (0.3, 3.4)]), m["lens"])], None)
    instrument("instrument_grasper_fundus_5mm", "right_flank_lower", 2.5, working_end(2.5, 18), "handle")
    instrument("instrument_dissector_5mm", "right_flank_upper", 2.5, working_end(2.5, 16, bend=2.0), "handle")
    instrument("instrument_clip_applier_10mm", "epigastric", 5.0, working_end(5.0, 20, teeth=False), "black")

    rl.crisp(wall, 40)
    rl.set_mask(wall, "mask_depth", lambda x, y, z: min(1.0, max(0.0, (1 - math.sqrt((x / DOME[0]) ** 2 + (y / DOME[1]) ** 2 + (z / DOME[2]) ** 2)) / (WALL_T / 165))))
    for n, name, look, px, ao in (("environment_abdomen_wall", "chole_wall", rl.wall_look, 2048, 0), ("liver_right_lobe", "chole_liver", rl.liver_look, 2048, 0.2),
                                  ("gallbladder", "chole_gallbladder", rl.gallbladder_look, 1024, 0), ("gallbladder_cystic_duct", "chole_cystic_duct", rl.duct_look, 512, 0),
                                  ("biliary_common_hepatic_duct", "chole_chd", rl.duct_look, 512, 0), ("biliary_common_bile_duct", "chole_cbd", rl.duct_look, 512, 0),
                                  ("bowel_duodenum", "chole_duodenum", rl.bowel_look, 1024, 0), ("environment_bowel_loops", "chole_bowel", rl.bowel_look, 1024, 0.3),
                                  ("environment_omentum", "chole_omentum", rl.omentum_look, 1024, 0.3)):
        rl.bake_look(objs[n], name, look, px, ao=ao)
    objs["environment_table"] = sc.obj("environment_table", sc.box("tb", (620, 500, 10), (0, 0, FLOOR_Z - 5.4), bevel=3), [rl.fabric("drape_fabric", (0.20, 0.47, 0.52))], E)
    rl.planar_uv(objs["environment_table"])

    for n, p in (("environment_abdomen_wall", wall_point(-60, -10)), ("liver_right_lobe", at(40, 60, 1)), ("gallbladder", FUNDUS + GB_AXIS * 45 + W * 15),
                 ("biliary_common_hepatic_duct", Vector(CHD_PTS[7])), ("biliary_common_bile_duct", Vector(CBD_PTS[5])),
                 ("artery_right_hepatic", Vector(RHA_PTS[26])), ("bowel_duodenum", Vector(duo[8]) + Vector((0, 0, 13)))):
        rl.helper(n + "_label", objs[n], tuple(p), A if not n.startswith("env") else E)

    sources = {"gallbladder": SRC_GB, "gallbladder_cystic_duct": SRC_CD, "biliary_common_bile_duct": SRC_CBD,
               "artery_cystic": SRC_CA, "guide_hepatocystic_triangle": SRC_CVS}
    sources.update({n: SRC_PORTS for n in objs if n.startswith("environment_port_")})
    sc.tag(objs, sources)
    self_check_targets(objs, {"guide_gallbladder_fundus": tips["right_flank_lower"], "guide_hepatocystic_triangle": tips["right_flank_upper"],
                              "guide_clip_cystic_duct": tips["epigastric"], "guide_clip_cystic_artery": tips["epigastric"]})
    return scene, pkg, objs, ca_pts


def self_check_targets(objs, starts):
    """Going straight from each tool's start to its target must not pass through an organ's convex contact hull first."""
    from mathutils.bvhtree import BVHTree

    def hull(n):
        bm = bmesh.new()
        bm.from_mesh(objs[n].data)
        res = bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=res["geom_interior"] + res["geom_unused"], context="VERTS")
        t = BVHTree.FromBMesh(bm)
        bm.free()
        return t
    hazards = {n: hull(n) for n in ("liver_right_lobe", "gallbladder", "biliary_common_bile_duct", "biliary_common_hepatic_duct", "artery_right_hepatic", "bowel_duodenum")}
    for guide, start in starts.items():
        lo, hi = sc.bounds_mm(objs[guide])
        goal = (Vector(lo) + Vector(hi)) / 2
        d = (goal - start)
        entry = hull(guide).ray_cast(start * sc.MM, d.normalized())[3]
        assert entry is not None, guide
        for n, t in hazards.items():
            hit = t.ray_cast(start * sc.MM, d.normalized())[3]
            assert hit is None or hit > entry, f"{guide}: {n} is in the way ({hit} < {entry})"


def self_check(objs, ca_pts):
    assert abs(poly_len(CD_PTS) - CD_LEN) < 0.05
    assert abs(poly_len(CBD_PTS) - CBD_LEN) < 0.05
    assert abs(poly_len(ca_pts) - CA_LEN) < 0.05
    assert abs((NECK - FUNDUS).length - GB_LEN) < 1e-3
    gb = sc.dims_mm(objs["gallbladder"])
    assert max(gb) >= GB_LEN * 0.8, gb  # bounding box of a tilted pear: sanity only
    for name, (d, _) in PORTS.items():
        lo, hi = sc.bounds_mm(objs[f"environment_port_trocar_{name}"])
        assert min(hi[0] - lo[0], hi[1] - lo[1]) >= d, name
    # the cystic duct must leave the gallbladder neck and end on the bile duct junction
    assert (Vector(CD_PTS[0]) - NECK).length < 1e-3 and (Vector(CBD_PTS[0]) - JUNCTION).length < 1e-3
    print("[check] lap chole geometry OK")


def procedure():
    err = lambda i, n, node, ev, extra="": {"id": i, "name": n, "event": ev,  # noqa: E731
                                            "definition": f"An instrument tip enters {node}{extra}. Geometric contact, no force model."}
    return {
        "schema": 1, "id": PKG,
        "title": "Laparoscopic cholecystectomy: critical view of safety, clipping and division",
        "validationStatus": "draft",
        "disclaimer": "Draft, not clinically reviewed. Illustrative organ shapes and layout, not imaging-derived. For training research only; not for clinical use. Metrics are descriptive and do not indicate clinical competence.",
        "anatomy": [
            {"id": "abdominal-wall", "name": "Abdominal wall (insufflated)", "node": "environment_abdomen_wall", "provenance": "unverified, visual"},
            {"id": "liver", "name": "Liver, right lobe", "node": "liver_right_lobe", "provenance": "unverified, visual shape and size"},
            {"id": "gallbladder", "name": "Gallbladder", "node": "gallbladder", "provenance": SRC_GB},
            {"id": "cystic-duct", "name": "Cystic duct", "node": "gallbladder_cystic_duct", "provenance": SRC_CD},
            {"id": "common-hepatic-duct", "name": "Common hepatic duct", "node": "biliary_common_hepatic_duct", "provenance": "unverified diameter"},
            {"id": "common-bile-duct", "name": "Common bile duct", "node": "biliary_common_bile_duct", "provenance": SRC_CBD},
            {"id": "cystic-artery", "name": "Cystic artery", "node": "artery_cystic", "provenance": SRC_CA},
            {"id": "right-hepatic-artery", "name": "Right hepatic artery", "node": "artery_right_hepatic", "provenance": "unverified diameter and course"},
            {"id": "duodenum", "name": "Duodenum", "node": "bowel_duodenum", "provenance": "unverified, visual"},
            {"id": "hepatocystic-triangle", "name": "Hepatocystic triangle (dissection target)", "node": "guide_hepatocystic_triangle", "provenance": SRC_CVS},
            {"id": "fundus-grasp", "name": "Fundus grasp site", "node": "guide_gallbladder_fundus", "provenance": "unverified guide"},
            {"id": "clip-duct", "name": "Cystic duct clip site", "node": "guide_clip_cystic_duct", "provenance": "unverified guide"},
            {"id": "clip-artery", "name": "Cystic artery clip site", "node": "guide_clip_cystic_artery", "provenance": "unverified guide"},
        ],
        "instruments": [
            {"id": "laparoscope-10mm", "name": "Laparoscope 10 mm", "node": "instrument_laparoscope_10mm",
             "dimensions": {"diameter": sc.sourced(10.0, "mm"), "shaftLength": sc.sourced(SHAFT_LEN, "mm")}},
            {"id": "grasper-5mm", "name": "Fundus grasper 5 mm", "node": "instrument_grasper_fundus_5mm",
             "dimensions": {"diameter": sc.sourced(5.0, "mm", SRC_PORTS + " (fits the 5 mm port)"), "shaftLength": sc.sourced(SHAFT_LEN, "mm")}},
            {"id": "dissector-5mm", "name": "Dissector 5 mm", "node": "instrument_dissector_5mm",
             "dimensions": {"diameter": sc.sourced(5.0, "mm", SRC_PORTS + " (fits the 5 mm port)"), "shaftLength": sc.sourced(SHAFT_LEN, "mm")}},
            {"id": "clip-applier-10mm", "name": "Clip applier 10 mm", "node": "instrument_clip_applier_10mm",
             "dimensions": {"diameter": sc.sourced(10.0, "mm"), "shaftLength": sc.sourced(SHAFT_LEN, "mm")}},
        ],
        "steps": [
            {"id": "ports", "title": "Ports and pneumoperitoneum", "goal": "Place the four ports and establish the pneumoperitoneum.",
             "instruments": ["laparoscope-10mm"], "completeOn": "manual"},
            {"id": "retract-fundus", "title": "Retract the fundus", "goal": "Grasp the gallbladder fundus and retract it cranially over the liver.",
             "instruments": ["grasper-5mm"], "completeOn": {"event": "fundus_grasped"}},
            {"id": "dissect-triangle", "title": "Dissect the hepatocystic triangle", "goal": "Clear fat and fibrous tissue from the hepatocystic triangle.",
             "instruments": ["dissector-5mm"], "completeOn": {"event": "triangle_dissected"}},
            {"id": "critical-view", "title": "Confirm the critical view of safety", "goal": "Confirm the three criteria: triangle cleared, lower gallbladder off the cystic plate, only two structures entering the gallbladder.",
             "completeOn": "manual"},
            {"id": "clip-artery", "title": "Clip the cystic artery", "goal": "Apply clips to the cystic artery at the marked site.",
             "instruments": ["clip-applier-10mm"], "completeOn": {"event": "artery_clipped"}},
            {"id": "clip-duct", "title": "Clip the cystic duct", "goal": "Apply clips to the cystic duct at the marked site, close to the gallbladder.",
             "instruments": ["clip-applier-10mm"], "completeOn": {"event": "duct_clipped"}},
            {"id": "divide-dissect", "title": "Divide and dissect from the liver bed", "goal": "Divide the clipped structures and separate the gallbladder from the liver bed.",
             "instruments": ["dissector-5mm"], "completeOn": "manual"},
            {"id": "extract", "title": "Extract and close", "goal": "Remove the gallbladder through a port site and close.", "completeOn": "manual"},
        ],
        "errors": [
            err("cbd-contact", "Common bile duct contact", "biliary_common_bile_duct", "cbd_contact", " (bile duct injury risk)"),
            err("chd-contact", "Common hepatic duct contact", "biliary_common_hepatic_duct", "chd_contact"),
            err("rha-contact", "Right hepatic artery contact", "artery_right_hepatic", "rha_contact"),
            err("liver-entered", "Liver parenchyma entered", "liver_right_lobe", "liver_entered"),
            err("duodenum-contact", "Duodenum contact", "bowel_duodenum", "duodenum_contact"),
            err("gallbladder-perforation", "Gallbladder entered", "gallbladder", "gallbladder_entered", " (perforation risk)"),
        ],
        "metrics": [
            {"id": "step-duration", "name": "Time per step", "unit": "s", "definition": "Time from step start to completion, per step.",
             "source": "Descriptive measure; no reference value (Literature & Research/architecture/10 section 5)"},
            {"id": "cbd-contacts", "name": "Common bile duct contacts", "unit": "count", "definition": "Number of cbd_contact events.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "count", "event": "cbd_contact"}},
            {"id": "liver-contacts", "name": "Liver entries", "unit": "count", "definition": "Number of liver_entered events.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "count", "event": "liver_entered"}},
            {"id": "cvs-time", "name": "Time to critical view of safety", "unit": "s", "definition": "Duration of the dissect-triangle step.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "stepDuration", "step": "dissect-triangle"}},
        ],
        "zones": [
            {"node": "guide_gallbladder_fundus", "enterEvent": "fundus_grasped"},
            {"node": "guide_hepatocystic_triangle", "enterEvent": "triangle_dissected"},
            {"node": "guide_clip_cystic_artery", "enterEvent": "artery_clipped"},
            {"node": "guide_clip_cystic_duct", "enterEvent": "duct_clipped"},
            {"node": "biliary_common_bile_duct", "enterEvent": "cbd_contact"},
            {"node": "biliary_common_hepatic_duct", "enterEvent": "chd_contact"},
            {"node": "artery_right_hepatic", "enterEvent": "rha_contact"},
            {"node": "liver_right_lobe", "enterEvent": "liver_entered"},
            {"node": "bowel_duodenum", "enterEvent": "duodenum_contact"},
            {"node": "gallbladder", "enterEvent": "gallbladder_entered"},
        ],
    }


def main():
    scene, pkg, objs, ca_pts = build()
    self_check(objs, ca_pts)
    sc.export(scene, pkg, PKG, BLEND)
    sc.write_json(PKG, "procedure.json", procedure())
    sc.write_provenance(PKG, objs, {
        "geometry": "ILLUSTRATIVE organ shapes and layout (swept ducts/vessels, smoothed lobe-shaped liver drawn lifted, cut-away abdominal wall, baked procedural textures), not imaging-derived. Not for clinical use.",
        "generator": "Simulations/pipeline/blender/assets/build_sim_lap_chole.py",
        "units": "metres in the glb (+Y up, glTF); values below in mm",
        "dimensions": {
            "gallbladderLength": sc.sourced(GB_LEN, "mm", SRC_GB), "gallbladderWidth": sc.sourced(GB_W, "mm", SRC_GB),
            "cysticDuctLength": sc.sourced(CD_LEN, "mm", SRC_CD), "cysticDuctDiameter": sc.sourced(CD_D, "mm"),
            "commonBileDuctDiameter": sc.sourced(CBD_D, "mm", SRC_CBD), "commonBileDuctLength": sc.sourced(CBD_LEN, "mm", SRC_CBD),
            "commonHepaticDuctDiameter": sc.sourced(CHD_D, "mm"),
            "cysticArteryDiameter": sc.sourced(CA_D, "mm", SRC_CA), "cysticArteryLength": sc.sourced(CA_LEN, "mm", SRC_CA),
            "rightHepaticArteryDiameter": sc.sourced(RHA_D, "mm"), "abdominalWall": sc.sourced(WALL_T, "mm"),
            "portDiameters": {n: sc.sourced(d, "mm", SRC_PORTS) for n, (d, _) in PORTS.items()},
            "instrumentShaftLength": sc.sourced(SHAFT_LEN, "mm"),
            "insufflationPressure": sc.sourced(12.0, "mmHg", "12-15 mmHg reported; low-pressure 10-12 mmHg studied (search summary, NBK448145 and others)"),
        },
    })
    tools = [n for n in objs if n.startswith("instrument_")]
    outside = ["environment_abdomen_wall"] + [n for n in objs if n.startswith("environment_port_")]
    f = O + V * 22
    sc.render_previews(scene, objs, [
        ("overview.png", (-260, -620, 430), (40, -20, 20), (), (), -1000),
        ("operative_field.png", tuple(f + Vector((-95, -175, 150))), tuple(f), outside + ["instrument_laparoscope_10mm", "instrument_laparoscope_10mm_shaft"], (), -1000),
        ("biliary_anatomy.png", tuple(O + W * 120 + V * 20), tuple(O + V * 6), outside + tools, (), -1000),
    ], "lap_chole", env=rl.studio_env())
    print("[build] done")


if __name__ == "__main__":
    main()
