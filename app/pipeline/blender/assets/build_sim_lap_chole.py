"""Simulation 4 (complexity 4): laparoscopic cholecystectomy (critical view of safety, clipping).

Format: minimally invasive, multi-port, multi-instrument; several organs, ducts and vessels; structures that must be
identified before division and structures that must not be injured.
Run: blender -b --factory-startup --python app/pipeline/blender/assets/build_sim_lap_chole.py
Draft, not clinically reviewed. ILLUSTRATIVE organ shapes and layout (not imaging-derived); key calibres/lengths sourced.
Axes (mm): x cranial (+x = head), y patient left (+y), z anterior (up, patient supine). Origin ~ centre of the abdomen.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix, Vector  # noqa: E402

import sim_common as sc  # noqa: E402

PKG = "gi.lap-cholecystectomy"
BLEND = os.path.join(sc.HERE, "sim_lap_chole.blend")

SRC_GB = "Gallbladder ~7-10 cm long, ~4 cm wide (StatPearls NBK459288); length < 10 cm, transverse < 4-5 cm (radiology reference)"
SRC_CD = "Cystic duct ~2-3 cm long (older description cited in Ultrasound of Bile Ducts review, PMC11988351); diameter upper limit 5 mm (radiology reference)"
SRC_CBD = "Common bile duct ~6 mm (4-7 mm; 95% < 6 mm, PMC6977745), length ~7 cm (anatomy references; reported 5-15 cm)"
SRC_CA = "Cystic artery mean diameter 1.6 mm (82 cadavers, Dandekar 2016, PMC5086348); mean length 15.90 +/- 7.36 mm (60 specimens, Rev Fac Med UNAL)"
SRC_PORTS = "12 mm umbilical, 12 mm epigastric, 2 x 5 mm right flank trocars (laparoscopic cholecystectomy protocol, search summary)"
SRC_CVS = "Critical view of safety, Strasberg 1995: hepatocystic triangle cleared, lower gallbladder off the cystic plate, two structures entering the gallbladder"

# CLINICIAN-REVIEW: see docs/review-queue.md (lap chole)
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


# Layout (visual, unverified): liver in the right upper quadrant, gallbladder under its inferior surface.
FUNDUS, NECK = Vector((45, -85, -14)), Vector((125, -50, -26))
GB_AXIS = (NECK - FUNDUS).normalized()
NECK = FUNDUS + GB_AXIS * GB_LEN
CD_PTS = scaled_to(curve(NECK, (156, -22, -50), (4, 6, -6)), CD_LEN)
JUNCTION = Vector(CD_PTS[-1])
CHD_PTS = [(185, -18, -36), tuple(JUNCTION)]
CBD_PTS = scaled_to(curve(JUNCTION, (100, 6, -72), (-6, -6, -4)), CBD_LEN)
RHA_PTS = curve((185, 30, -58), (205, -55, -30), (0, 0, -6))
CA_START = Vector(RHA_PTS[7])


def build():
    scene, pkg, subs = sc.new_scene(PKG)
    A, I, E = subs["Anatomy"], subs["Instruments"], subs["Environment"]
    m = {
        "wall": sc.material("mat_abdominal_wall", (0.88, 0.66, 0.58), roughness=0.55, alpha=0.35),
        "liver": sc.material("mat_liver", (0.48, 0.16, 0.13), roughness=0.35),
        "gb": sc.material("mat_gallbladder", (0.45, 0.60, 0.35), roughness=0.3),
        "duct": sc.material("mat_bile_duct", (0.55, 0.75, 0.45), roughness=0.35),
        "artery": sc.material("mat_artery", (0.80, 0.10, 0.10), roughness=0.35),
        "bowel": sc.material("mat_duodenum", (0.90, 0.68, 0.62), roughness=0.4),
        "fat": sc.material("mat_omental_fat", (0.98, 0.88, 0.55), roughness=0.5),
        "guide": sc.material("mat_guide_target", (0.20, 0.85, 0.45), roughness=0.4, alpha=0.35),
        "steel": sc.material("mat_steel", (0.78, 0.79, 0.80), metallic=1.0, roughness=0.3),
        "black": sc.material("mat_instrument_black", (0.08, 0.08, 0.09), roughness=0.5),
        "port": sc.material("mat_trocar", (0.85, 0.85, 0.88), roughness=0.3, alpha=0.7),
    }
    objs = {}

    # Abdominal wall (insufflated dome): outer minus inner ellipsoid, top half, with port holes.
    wall = sc.obj("abdomen_wall", sc.ellipsoid("w", (230, 170, 140), (0, 0, 0), 64, 40), [m["wall"]], A)
    for op_mesh in (sc.ellipsoid("wi", (230 - WALL_T, 170 - WALL_T, 140 - WALL_T), (0, 0, 0), 64, 40),
                    sc.box("wb", (600, 600, 300), (0, 0, -150))):
        o = sc.scratch_obj(op_mesh)
        sc.boolean(wall, o)
        sc.drop(o)
    objs["abdomen_wall"] = wall

    def wall_point(x, y, inset=0.0):
        """Point on the outer dome above (x, y), moved inwards by inset along z."""
        z = 140 * math.sqrt(max(0.0, 1 - (x / 230) ** 2 - (y / 170) ** 2))
        return Vector((x, y, z - inset))

    for name, (d, (x, y)) in PORTS.items():
        top, bottom = wall_point(x, y, -15), wall_point(x, y, WALL_T + 25)
        hole = sc.scratch_obj(sc.tube("h", [top, bottom], [d / 2 + 0.5] * 2, 24))
        sc.boolean(wall, hole)
        sc.drop(hole)
        n = f"port_trocar_{name}"
        objs[n] = sc.obj(n, sc.join_meshes(n, [sc.tube("t", [wall_point(x, y, -12), bottom], [d / 2 + 1.0] * 2, 24),
                                                sc.tube("c", [wall_point(x, y, -30), wall_point(x, y, -12)], [d / 2 + 6] * 2, 24)]),
                         [m["port"]], E)

    # Liver right lobe: ellipsoid with a flattened inferior surface (visual).
    def liver_deform(x, y, z):
        return (x, y, z * (0.4 if z < 0 else 1.0))   # flattened inferior (visceral) surface
    objs["liver_right_lobe"] = sc.obj("liver_right_lobe", sc.ellipsoid("lv", (80, 100, 55), (130, -45, 20), 64, 40, liver_deform), [m["liver"]], A)

    # Gallbladder: pear-shaped sweep from fundus to neck.
    n_gb = 24
    gb_pts = [tuple(FUNDUS + GB_AXIS * (GB_LEN * k / n_gb)) for k in range(n_gb + 1)]
    def gb_r(t):  # visual pear: round fundus, widest at 1/4, tapering to the neck
        if t >= 1:
            return 0.6
        if t < 0.25:
            return max(0.6, GB_W / 2 * math.sqrt(max(0.0, 1 - ((t - 0.25) / 0.25) ** 2)))
        return sc.lerp(GB_W / 2, 3.5, sc.smooth((t - 0.25) / 0.75) ** 1.6)
    radii = [gb_r(k / n_gb) for k in range(n_gb + 1)]
    objs["gallbladder"] = sc.obj("gallbladder", sc.tube("gb", gb_pts, radii, 40, ref=(0, 0, 1)), [m["gb"]], A)
    objs["gallbladder_cystic_duct"] = sc.obj("gallbladder_cystic_duct", sc.tube("cd", CD_PTS, [CD_D / 2] * len(CD_PTS), 16), [m["duct"]], A)
    objs["biliary_common_hepatic_duct"] = sc.obj("biliary_common_hepatic_duct", sc.tube("chd", CHD_PTS, [CHD_D / 2] * 2, 20), [m["duct"]], A)
    objs["biliary_common_bile_duct"] = sc.obj("biliary_common_bile_duct", sc.tube("cbd", CBD_PTS, [CBD_D / 2] * len(CBD_PTS), 20), [m["duct"]], A)
    objs["artery_right_hepatic"] = sc.obj("artery_right_hepatic", sc.tube("rha", RHA_PTS, [RHA_D / 2] * len(RHA_PTS), 16), [m["artery"]], A)
    ca_dir = (NECK + Vector((-6, 0, 8)) - CA_START).normalized()
    ca_pts = curve(CA_START, CA_START + ca_dir * CA_LEN, (0, 0, 2), 8)
    ca_pts = scaled_to(ca_pts, CA_LEN)
    objs["artery_cystic"] = sc.obj("artery_cystic", sc.tube("ca", ca_pts, [CA_D / 2] * len(ca_pts), 12), [m["artery"]], A)
    duo = curve(Vector(CBD_PTS[-1]) + Vector((10, -30, -5)), Vector(CBD_PTS[-1]) + Vector((-40, 50, -10)), (-30, -10, 0), 16)
    objs["bowel_duodenum"] = sc.obj("bowel_duodenum", sc.tube("du", duo, [15.0] * len(duo), 32), [m["bowel"]], A)

    # Guides: hepatocystic triangle (cystic duct, common hepatic duct, liver edge), fundus grasp site, clip sites.
    tri = [NECK + Vector((0, 0, 4)), JUNCTION + Vector((0, 0, 4)), Vector(CHD_PTS[0]) + Vector((-10, -10, 6))]
    c = sum(tri, Vector()) / 3
    objs["guide_hepatocystic_triangle"] = sc.obj("guide_hepatocystic_triangle", sc.tube(
        "tri", [c + (p - c) * 0.7 for p in tri] + [c + (tri[0] - c) * 0.7], [3.0] * 4, 6, ref=(0, 0, 1)), [m["guide"]], A)
    objs["guide_gallbladder_fundus"] = sc.obj("guide_gallbladder_fundus", sc.ellipsoid("gf", (8, 8, 8), tuple(FUNDUS + Vector((0, -4, 12)))), [m["guide"]], A)
    cd_mid = Vector(CD_PTS[len(CD_PTS) // 3])
    ca_mid = Vector(ca_pts[len(ca_pts) // 2])
    objs["guide_clip_cystic_duct"] = sc.obj("guide_clip_cystic_duct", sc.ellipsoid("cc", (4, 4, 4), tuple(cd_mid)), [m["guide"]], A)
    objs["guide_clip_cystic_artery"] = sc.obj("guide_clip_cystic_artery", sc.ellipsoid("ac", (3, 3, 3), tuple(ca_mid)), [m["guide"]], A)

    # Instruments through ports: origin at the tip, shaft back out through the port (rotation baked into the mesh).
    def through_port(name, port, tip, shaft_r, jaw, mats):
        d, (x, y) = PORTS[port]
        axis = (wall_point(x, y) - Vector(tip)).normalized()
        parts = [sc.tube("s", [(0, 0, jaw), (0, 0, SHAFT_LEN)], [shaft_r, shaft_r], 16, ref=(1, 0, 0)),
                 sc.cylinder("hd", 9.0, 40.0, (0, 0, SHAFT_LEN), (0, 0, 1), 16)]
        if jaw:
            parts += [sc.tube("j1", [(0, 0.6, 0), (0, shaft_r * 0.6, jaw)], [0.5, shaft_r * 0.45], 8),
                      sc.tube("j2", [(0, -0.6, 0), (0, -shaft_r * 0.6, jaw)], [0.5, shaft_r * 0.45], 8)]
        me = sc.join_meshes(name, parts)
        me.transform(axis.to_track_quat("Z", "Y").to_matrix().to_4x4())
        o = sc.obj(name, me, mats, I, mat_index=lambda p: 1 if p.center.length > (SHAFT_LEN - 1) * sc.MM else 0)
        o.location = Vector(tip) * sc.MM
        return o
    objs["instrument_laparoscope_10mm"] = through_port("instrument_laparoscope_10mm", "umbilical", (95, -40, 15), 5.0, 0, [m["steel"], m["black"]])
    objs["instrument_grasper_fundus_5mm"] = through_port("instrument_grasper_fundus_5mm", "right_flank_lower",
                                                         tuple(FUNDUS + Vector((0, -4, 14))), 2.5, 16, [m["steel"], m["black"]])
    objs["instrument_dissector_5mm"] = through_port("instrument_dissector_5mm", "right_flank_upper", tuple(c + Vector((0, 0, 14))), 2.5, 14,
                                                    [m["steel"], m["black"]])
    objs["instrument_clip_applier_10mm"] = through_port("instrument_clip_applier_10mm", "epigastric", tuple(cd_mid + Vector((0, 0, 16))), 5.0, 18,
                                                        [m["steel"], m["black"]])

    sources = {"gallbladder": SRC_GB, "gallbladder_cystic_duct": SRC_CD, "biliary_common_bile_duct": SRC_CBD,
               "artery_cystic": SRC_CA, "guide_hepatocystic_triangle": SRC_CVS}
    sources.update({n: SRC_PORTS for n in objs if n.startswith("port_")})
    sc.tag(objs, sources)
    return scene, pkg, objs, ca_pts


def self_check(objs, ca_pts):
    assert abs(poly_len(CD_PTS) - CD_LEN) < 0.05
    assert abs(poly_len(CBD_PTS) - CBD_LEN) < 0.05
    assert abs(poly_len(ca_pts) - CA_LEN) < 0.05
    assert abs((NECK - FUNDUS).length - GB_LEN) < 1e-3
    gb = sc.dims_mm(objs["gallbladder"])
    assert max(gb) >= GB_LEN * 0.8, gb  # bounding box of a tilted pear: sanity only
    for name, (d, _) in PORTS.items():
        lo, hi = sc.bounds_mm(objs[f"port_trocar_{name}"])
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
            {"id": "abdominal-wall", "name": "Abdominal wall (insufflated)", "node": "abdomen_wall", "provenance": "unverified, visual"},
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
             "source": "Descriptive measure; no reference value (docs/app/10 section 5)"},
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
        "geometry": "ILLUSTRATIVE organ shapes and layout (swept ducts/vessels, ellipsoid liver), not imaging-derived. Not for clinical use.",
        "generator": "app/pipeline/blender/assets/build_sim_lap_chole.py",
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
    inside_hide = ["abdomen_wall"] + [n for n in objs if n.startswith("port_")]
    sc.render_previews(scene, objs, [
        ("overview.png", (-150, -520, 330), (60, -30, 0), (), (), -1000),
        ("operative_field.png", (-90, -170, 30), (110, -40, -20), inside_hide + ["instrument_laparoscope_10mm"], (), -1000),
        ("biliary_anatomy.png", (150, -40, 110), (150, -30, -40), inside_hide + ["liver_right_lobe"] +
         [n for n in objs if n.startswith("instrument_")], (), -1000),
    ], "lap_chole")
    print("[build] done")


if __name__ == "__main__":
    main()
