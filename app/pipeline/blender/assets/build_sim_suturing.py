"""Simulation 2 (complexity 2): simple interrupted suturing of a linear skin laceration.

Format: open wound closure; repeated two-sided needle passes at planned bite sites (4 sutures).
Run: blender -b --factory-startup --python app/pipeline/blender/assets/build_sim_suturing.py
Draft, not clinically reviewed. ILLUSTRATIVE layered skin pad with a lens-shaped laceration, not imaging-derived.
Axes (mm): laceration along x, y across the wound, z up; skin surface at z = 0.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mathutils import Matrix, Vector  # noqa: E402

import sim_common as sc  # noqa: E402

PKG = "skin.laceration-suturing"
BLEND = os.path.join(sc.HERE, "sim_suturing.blend")

SRC_EPI = "Epidermis ~100 um, 50 MHz ultrasound of anterior arm skin (search summary, PMC3897752); typical histological figure"
SRC_DERM = "Forearm dermis ~1.57-1.6 mm, very high-frequency ultrasound, Chinese adults (QIMS, qims.amegroups.org/article/view/137923)"
SRC_SUBCUT = "Arm subcutaneous tissue 10.77 +/- 5.62 mm, pooled review table (PMC6822791 Tab1); indicative only"
SRC_BITE = ("Bite 3-5 mm from the edge, spacing 6-8 mm (Queensland Ambulance CPP, simple interrupted suturing); "
            "bite ~3-4 mm, knots 5-10 mm apart (MSD Manual, simple interrupted sutures)")

# CLINICIAN-REVIEW: see docs/review-queue.md (suturing)
EPI, DERM, SUBCUT, FASCIA = 0.10, 1.60, 10.77, 6.0   # FASCIA: unverified non-anatomical base (deep fascia/muscle)
PAD_L, PAD_W = 80.0, 50.0
LAC_LEN, LAC_GAP, LAC_DEPTH = 30.0, 4.0, 4.7          # unverified scenario: gaping laceration into subcutaneous fat
BITE, SPACING, N_SUTURES = 4.0, 7.0, 4                # within both sourced ranges
GUIDE_R = 0.75                                        # unverified, visual target radius
NEEDLE_CHORD, NEEDLE_WIRE = 19.0, 0.6                 # unverified: 3/8-circle reverse-cutting needle, typical size
THREAD_D = 0.18                                       # unverified: 4-0 class thread


def half_gap(x):
    """Laceration half-width at the skin surface (ellipse in plan view)."""
    t = 1 - (2 * x / LAC_LEN) ** 2
    return LAC_GAP / 2 * math.sqrt(max(0.0, t))


def suture_xs():
    return [(i - (N_SUTURES - 1) / 2) * SPACING for i in range(N_SUTURES)]


def build():
    scene, pkg, subs = sc.new_scene(PKG)
    A, I = subs["Anatomy"], subs["Instruments"]
    m = {
        "epi": sc.material("mat_epidermis", (0.88, 0.70, 0.60), roughness=0.5),
        "derm": sc.material("mat_dermis", (0.93, 0.62, 0.58), roughness=0.55),
        "fat": sc.material("mat_subcutaneous_fat", (0.98, 0.88, 0.55), roughness=0.6),
        "fascia": sc.material("mat_fascia_muscle", (0.70, 0.30, 0.28), roughness=0.5),
        "bed": sc.material("mat_wound_bed_zone", (0.80, 0.15, 0.15), roughness=0.3, alpha=0.25),
        "guide": sc.material("mat_guide_target", (0.20, 0.85, 0.45), roughness=0.4, alpha=0.6),
        "steel": sc.material("mat_steel", (0.78, 0.79, 0.80), metallic=1.0, roughness=0.3),
        "thread": sc.material("mat_suture_thread", (0.15, 0.20, 0.45), roughness=0.6),
    }
    objs = {}
    z0 = 0.0
    for name, th, mat in (("skin_epidermis", EPI, "epi"), ("skin_dermis", DERM, "derm"),
                          ("skin_subcutaneous", SUBCUT, "fat"), ("skin_deep_fascia_layer", FASCIA, "fascia")):
        objs[name] = sc.obj(name, sc.box(name, (PAD_L, PAD_W, th), (0, 0, z0 - th / 2)), [m[mat]], A, smooth_shade=False)
        z0 -= th

    # Laceration: lens-shaped cutter (half ellipsoid below the surface) removed from the three upper layers.
    cutter = sc.scratch_obj(sc.ellipsoid("lac_cutter", (LAC_LEN / 2, LAC_GAP / 2, LAC_DEPTH), (0, 0, 0), 64, 32))
    for n in ("skin_epidermis", "skin_dermis", "skin_subcutaneous"):
        sc.boolean(objs[n], cutter)
        objs[n].data.shade_flat()  # flat layers: smooth shading streaks across the big boolean triangles
    gap = sc.obj("skin_wound_gap", sc.ellipsoid("gap", (LAC_LEN / 2, LAC_GAP / 2, LAC_DEPTH), (0, 0, 0), 64, 32), [m["bed"]], A)
    clip = sc.scratch_obj(sc.box("clip", (PAD_L, PAD_W, 50), (0, 0, 25)))
    sc.boolean(gap, clip)                    # keep only the part below the skin surface
    sc.drop(clip)
    sc.drop(cutter)
    objs["skin_wound_gap"] = gap

    # Planned bite sites: entry on the -y side, exit on the +y side, BITE mm from the local wound edge.
    depth = EPI + DERM
    for i, x in enumerate(suture_xs(), 1):
        for side, sgn in (("entry", -1), ("exit", 1)):
            y = sgn * (half_gap(x) + BITE)
            name = f"guide_bite_{i}_{side}"
            objs[name] = sc.obj(name, sc.cylinder(name, GUIDE_R, depth + 0.2, (x, y, -depth), (0, 0, 1), 16), [m["guide"]], A)

    # Instruments (origin at the needle point; rotation baked into the mesh).
    r_arc = NEEDLE_CHORD / (2 * math.sin(math.radians(67.5)))      # 3/8 circle = 135 deg arc
    arc = [(r_arc * math.cos(a), 0.0, r_arc * math.sin(a))
           for a in (math.radians(-67.5 + 135 * k / 30) for k in range(31))]
    tip = Vector(arc[0])
    arc = [Vector(p) - tip for p in arc]
    radii = [NEEDLE_WIRE / 2 * min(1.0, 0.15 + k / 4) for k in range(31)]
    needle = sc.obj("instrument_suture_needle_3_8", sc.tube("nd", arc, radii, 10, ref=(0, 1, 0)), [m["steel"]], I)
    needle.location = Vector((-32.0, 6.0, 8.0)) * sc.MM
    tail = arc[-1]
    thread_pts = [tail + Vector((-2.0 * k, -1.5 * k, 2.0 * math.sin(k / 3.0))) for k in range(31)]
    thread = sc.obj("instrument_suture_thread", sc.tube("th", thread_pts, [THREAD_D / 2] * 31, 8, ref=(0, 0, 1)), [m["thread"]], I)
    thread.location = needle.location
    # Needle holder: two jaw-shafts + finger rings (visual only, not a specific product).
    holder_parts = [sc.tube("j", [(0, 0, 0), (3, 0, 0), (60, 4, 0), (95, 8, 0)], [0.6, 1.2, 1.8, 2.0], 12),
                    sc.tube("k", [(3, 0, 0.3), (60, -4, 0.3), (95, -8, 0.3)], [1.2, 1.8, 2.0], 12)]
    for k, (cx, cy) in enumerate(((104, 10), (104, -10))):
        ring = [(cx + 9 * math.cos(a), cy + 9 * math.sin(a), 0) for a in (2 * math.pi * j / 24 for j in range(25))]
        holder_parts.append(sc.tube(f"r{k}", ring, [1.6] * 25, 10, ref=(0, 0, 1), caps=False))
    hm = sc.join_meshes("holder", holder_parts)
    hm.transform(Matrix.Rotation(math.radians(25), 4, "Z"))
    holder = sc.obj("instrument_needle_holder", hm, [m["steel"]], I)
    holder.location = Vector((-32.0, 6.0, 14.0)) * sc.MM
    objs.update({"instrument_suture_needle_3_8": needle, "instrument_suture_thread": thread, "instrument_needle_holder": holder})

    sources = {"skin_epidermis": SRC_EPI, "skin_dermis": SRC_DERM, "skin_subcutaneous": SRC_SUBCUT}
    sources.update({n: SRC_BITE for n in objs if n.startswith("guide_")})
    sc.tag(objs, sources)
    return scene, pkg, objs


def self_check(objs):
    for i, x in enumerate(suture_xs(), 1):
        e, f = (sc.bounds_mm(objs[f"guide_bite_{i}_{s}"]) for s in ("entry", "exit"))
        edge_to_entry = -half_gap(x) - (e[0][1] + e[1][1]) / 2
        assert abs(edge_to_entry - BITE) < 0.05, edge_to_entry
        assert f[0][1] > 0 > e[1][1]
    xs = suture_xs()
    assert all(abs((b - a) - SPACING) < 1e-6 for a, b in zip(xs, xs[1:]))
    assert abs(xs[-1]) + GUIDE_R < LAC_LEN / 2, "sutures must lie along the laceration"
    lo, hi = sc.bounds_mm(objs["skin_wound_gap"])
    assert hi[2] <= 1e-3 and abs(lo[2] + LAC_DEPTH) < 0.1, (lo, hi)
    assert abs(sc.dims_mm(objs["skin_dermis"])[2] - DERM) < 0.01
    print("[check] suturing geometry OK")


def procedure():
    steps = [
        {"id": "inspect", "title": "Inspect and prepare wound", "goal": "Inspect the laceration and prepare the field before closure.", "completeOn": "manual"},
    ]
    for i in range(1, N_SUTURES + 1):
        steps.append({"id": f"suture-{i}", "title": f"Suture {i}",
                      "goal": f"Enter at target {i} on the near side, pass through the wound, and exit at target {i} on the far side; tie the knot.",
                      "instruments": ["needle-holder", "suture-needle"], "completeOn": {"event": f"bite_{i}_exit"}})
    steps.append({"id": "check-closure", "title": "Check closure", "goal": "Confirm edges are apposed and everted along the whole laceration.", "completeOn": "manual"})
    zones = [{"node": "skin_epidermis", "enterEvent": "skin_entered"},
             {"node": "skin_wound_gap", "enterEvent": "wound_crossed"},
             {"node": "skin_deep_fascia_layer", "enterEvent": "fascia_entered"}]
    for i in range(1, N_SUTURES + 1):
        zones += [{"node": f"guide_bite_{i}_entry", "enterEvent": f"bite_{i}_entry"},
                  {"node": f"guide_bite_{i}_exit", "enterEvent": f"bite_{i}_exit"}]
    return {
        "schema": 1, "id": PKG,
        "title": "Simple interrupted suturing of a linear skin laceration",
        "validationStatus": "draft",
        "disclaimer": "Draft, not clinically reviewed. Illustrative layered skin pad, not imaging-derived. For training research only; not for clinical use. Metrics are descriptive and do not indicate clinical competence.",
        "anatomy": [
            {"id": "epidermis", "name": "Epidermis", "node": "skin_epidermis", "provenance": SRC_EPI},
            {"id": "dermis", "name": "Dermis", "node": "skin_dermis", "provenance": SRC_DERM},
            {"id": "subcutaneous", "name": "Subcutaneous tissue", "node": "skin_subcutaneous", "provenance": SRC_SUBCUT},
            {"id": "deep-fascia", "name": "Deep fascia / muscle (non-anatomical base)", "node": "skin_deep_fascia_layer", "provenance": "unverified, visual"},
            {"id": "wound", "name": "Laceration (wound gap)", "node": "skin_wound_gap", "provenance": "Scenario geometry, unverified"},
        ] + [{"id": f"bite-{i}-{s}", "name": f"Planned bite {i} ({s})", "node": f"guide_bite_{i}_{s}", "provenance": SRC_BITE}
             for i in range(1, N_SUTURES + 1) for s in ("entry", "exit")],
        "instruments": [
            {"id": "suture-needle", "name": "Curved needle, 3/8 circle", "node": "instrument_suture_needle_3_8",
             "dimensions": {"chord": sc.sourced(NEEDLE_CHORD, "mm"), "wireDiameter": sc.sourced(NEEDLE_WIRE, "mm")}},
            {"id": "suture-thread", "name": "Suture thread", "node": "instrument_suture_thread",
             "dimensions": {"diameter": sc.sourced(THREAD_D, "mm")}},
            {"id": "needle-holder", "name": "Needle holder", "node": "instrument_needle_holder"},
        ],
        "steps": steps,
        "errors": [
            {"id": "too-deep", "name": "Bite too deep",
             "definition": "The needle point enters skin_deep_fascia_layer (geometric contact event, no force model).", "event": "fascia_entered"},
        ],
        "metrics": [
            {"id": "step-duration", "name": "Time per suture", "unit": "s", "definition": "Time from step start to completion, per step.",
             "source": "Descriptive measure; no reference value (docs/app/10 section 5)"},
            {"id": "skin-entries", "name": "Skin entries", "unit": "count",
             "definition": "Number of times the needle point entered skin_epidermis (each bite should need two).",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "count", "event": "skin_entered"}},
            {"id": "too-deep-count", "name": "Too-deep bites", "unit": "count", "definition": "Number of fascia_entered events.",
             "source": "Descriptive measure; no reference value", "compute": {"kind": "count", "event": "fascia_entered"}},
        ],
        "zones": zones,
    }


def main():
    scene, pkg, objs = build()
    self_check(objs)
    sc.export(scene, pkg, PKG, BLEND)
    sc.write_json(PKG, "procedure.json", procedure())
    sc.write_provenance(PKG, objs, {
        "geometry": "ILLUSTRATIVE flat skin layers with a lens-shaped laceration (boolean), not imaging-derived. Not for clinical use.",
        "generator": "app/pipeline/blender/assets/build_sim_suturing.py",
        "units": "metres in the glb (+Y up, glTF); values below in mm",
        "dimensions": {
            "epidermis": sc.sourced(EPI, "mm", SRC_EPI), "dermis": sc.sourced(DERM, "mm", SRC_DERM),
            "subcutaneous": sc.sourced(SUBCUT, "mm", SRC_SUBCUT), "deepBase": sc.sourced(FASCIA, "mm"),
            "lacerationLength": sc.sourced(LAC_LEN, "mm"), "lacerationGap": sc.sourced(LAC_GAP, "mm"),
            "lacerationDepth": sc.sourced(LAC_DEPTH, "mm"),
            "biteFromEdge": sc.sourced(BITE, "mm", SRC_BITE), "sutureSpacing": sc.sourced(SPACING, "mm", SRC_BITE),
            "needleChord": sc.sourced(NEEDLE_CHORD, "mm"), "needleWire": sc.sourced(NEEDLE_WIRE, "mm"),
            "threadDiameter": sc.sourced(THREAD_D, "mm"),
        },
    })
    layers = ["skin_epidermis", "skin_dermis", "skin_subcutaneous", "skin_deep_fascia_layer", "skin_wound_gap"]
    sc.render_previews(scene, objs, [
        ("overview.png", (55, -75, 60), (0, 0, -3), ("skin_wound_gap",), (), 0),
        ("section.png", (0, -60, -3), (0, 0, -4),
         ("instrument_suture_needle_3_8", "instrument_suture_thread", "instrument_needle_holder"), layers, 0),
    ], "suturing")
    print("[build] done")


if __name__ == "__main__":
    main()
