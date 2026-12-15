"""Simulation 2 (complexity 2): simple interrupted suturing of a linear skin laceration.

Format: open wound closure; repeated two-sided needle passes at planned bite sites (4 sutures).
Run: blender -b --factory-startup --python Simulations/pipeline/blender/assets/build_sim_suturing.py
Draft, not clinically reviewed. ILLUSTRATIVE curved, layered skin patch with a lens-shaped laceration, not imaging-derived.
Axes (mm): laceration along x, y across the wound, z up; skin surface at z = 0.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import realism as rl  # noqa: E402
import sim_common as sc  # noqa: E402

PKG = "skin.laceration-suturing"
BLEND = os.path.join(sc.HERE, "sim_suturing.blend")

SRC_EPI = "Epidermis ~100 um, 50 MHz ultrasound of anterior arm skin (search summary, PMC3897752); typical histological figure"
SRC_DERM = "Forearm dermis ~1.57-1.6 mm, very high-frequency ultrasound, Chinese adults (QIMS, qims.amegroups.org/article/view/137923)"
SRC_SUBCUT = "Arm subcutaneous tissue 10.77 +/- 5.62 mm, pooled review table (PMC6822791 Tab1); indicative only"
SRC_BITE = ("Bite 3-5 mm from the edge, spacing 6-8 mm (Queensland Ambulance CPP, simple interrupted suturing); "
            "bite ~3-4 mm, knots 5-10 mm apart (MSD Manual, simple interrupted sutures)")

# CLINICIAN-REVIEW: see Project Info/review-queue.md (suturing)
EPI, DERM, SUBCUT, FASCIA = 0.10, 1.60, 10.77, 6.0   # FASCIA: unverified non-anatomical base (deep fascia/muscle)
PAD_L, PAD_W = 80.0, 50.0
LAC_LEN, LAC_GAP, LAC_DEPTH = 30.0, 4.0, 4.7          # unverified scenario: gaping laceration into subcutaneous fat
BITE, SPACING, N_SUTURES = 4.0, 7.0, 4                # within both sourced ranges
GUIDE_R = 0.75                                        # unverified, visual target radius
NEEDLE_LEN, NEEDLE_WIRE = 19.0, 0.6                   # unverified: 3/8-circle reverse-cutting needle, length along the arc
NEEDLE_R = NEEDLE_LEN / math.radians(135)
THREAD_D = 0.18                                       # unverified: 4-0 class thread
LIMB_R = 60.0                                         # unverified, visual: curvature of the limb under the skin
# Arc centre relative to the needle point: half a bite-to-bite span across and the matching height, so one roll of the
# needle enters at the near target and leaves at the far one.
PIVOT = (0.0, 6.0, math.sqrt(NEEDLE_R ** 2 - 6.0 ** 2))


def surf(y):
    """Skin height over the limb's curvature (0 on the laceration line)."""
    return math.sqrt(LIMB_R ** 2 - y * y) - LIMB_R


def half_gap(x):
    """Laceration half-width at the skin surface (ellipse in plan view)."""
    t = 1 - (2 * x / LAC_LEN) ** 2
    return LAC_GAP / 2 * math.sqrt(max(0.0, t))


def suture_xs():
    return [(i - (N_SUTURES - 1) / 2) * SPACING for i in range(N_SUTURES)]


def wound_w(x, d, side):
    """Wound half-width at depth d, with slightly ragged edges (visual only; bite sites use the nominal half_gap)."""
    t = 1 - (2 * x / LAC_LEN) ** 2 - (d / LAC_DEPTH) ** 2
    if t <= 1e-6:
        return 0.0
    w = LAC_GAP / 2 * math.sqrt(t)
    rag = 0.10 * math.sin(2.1 * x + side) + 0.06 * math.sin(5.3 * x + 2 * side)
    if d > EPI + DERM:
        rag -= 0.16 * (1 + math.sin(2.6 * x + 3 * side) * math.sin(3.1 * d + side))  # fat lobules bulge into the wound
    return max(0.05, w + rag * min(1.0, 2 * t))


def edge_dist(x, y):
    """Distance (mm) from the laceration edge, 0 at the edge."""
    if abs(x) >= LAC_LEN / 2:
        return math.hypot(abs(x) - LAC_LEN / 2, y)
    return max(0.0, abs(y) - half_gap(x))


def layer(name, d0, d1, xs, nv, wall_rows=2, wound=True):
    """Closed curved tissue layer between depths d0 and d1 with the laceration cut into it."""
    bm = bmesh.new()

    def vert(x, y, d):
        lip = 0.22 * math.exp(-(edge_dist(x, y) / 1.4) ** 2) if wound and abs(x) < LAC_LEN / 2 else 0.0  # everted edge
        return bm.verts.new(Vector((x, y, surf(y) + lip * max(0.0, 1 - d / LAC_DEPTH) - d)) * sc.MM)
    depths = [sc.lerp(d0, d1, k / wall_rows) for k in range(wall_rows + 1)]
    for side in (-1, 1):
        def w(x, d):
            return wound_w(x, d, side) if wound else 0.0

        def row(x, d):
            return [vert(x, side * sc.lerp(w(x, d), PAD_W / 2, (j / nv) ** 1.8), d) for j in range(nv + 1)]
        top, bot = [row(x, d0) for x in xs], [row(x, d1) for x in xs]
        wall = [[t[0], *[vert(x, side * w(x, d), d) for d in depths[1:-1]], b[0]] for x, t, b in zip(xs, top, bot)]
        for i in range(len(xs) - 1):
            for g in (top, bot):
                for j in range(nv):
                    bm.faces.new((g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]))
            bm.faces.new((top[i][-1], top[i + 1][-1], bot[i + 1][-1], bot[i][-1]))
            for k in range(wall_rows):
                if any(w(x, d) > 0 for x in xs[i:i + 2] for d in depths[k:k + 2]):  # closed wound: no inner wall
                    bm.faces.new((wall[i][k], wall[i + 1][k], wall[i + 1][k + 1], wall[i][k + 1]))
        for i in (0, -1):
            for j in range(nv):
                bm.faces.new((top[i][j], top[i][j + 1], bot[i][j + 1], bot[i][j]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return sc._mesh_from_bm(name, bm)


def needle_holder(grip, axis, opening):
    """Mayo-Hegar type needle holder (generic shape, visual only), jaws closed on `grip`, handles along `axis`."""
    def section(x, y0, y1, hz, n=20):
        cy, hy = (y0 + y1) / 2, (y1 - y0) / 2
        out = []
        for k in range(n):
            c, s = math.cos(2 * math.pi * k / n), math.sin(2 * math.pi * k / n)
            out.append((x, cy + hy * math.copysign(abs(c) ** 0.55, c), hz * math.copysign(abs(s) ** 0.55, s)))
        return out
    steel, gold = [], []
    for s in (1, -1):
        def half(prof):
            return [section(x, *sorted((s * a, s * b)), hz) for x, a, b, hz in prof]
        steel.append(rl.loft("jaw", half([(-2, 0.55, 1.3, 0.9), (-1.2, 0.55, 1.7, 1.2), (6, 0.55, 2.5, 1.6), (17, 0.55, 3.6, 2.1)])))
        gold.append(rl.loft("insert", half([(-1.9, 0.12, 0.6, 0.95), (15, 0.12, 0.6, 1.5)])))
        path = [(24, -1.6), (34, -2.6), (60, -4.6), (88, -6.2), (100, -8.2), (107, -10.5)]
        steel.append(sc.tube("shank", [(x, s * y, 0.35 * s) for x, y in path],
                             [(2.3, 1.9), (2.2, 1.8), (2.0, 1.6), (2.0, 1.6), (2.1, 1.7), (2.0, 1.8)], 18, ref=(0, 1, 0)))
        ring = [(118 + 12.5 * math.cos(a), -s * 13.5 + 9.5 * math.sin(a), 0.35 * s) for a in (2 * math.pi * j / 40 for j in range(41))]
        steel.append(sc.tube("ring", ring, [(1.9, 2.3)] * 41, 12, ref=(0, 0, 1), caps=False))
        steel.append(sc.box("ratchet", (5.5, 5.0, 1.3), (90, -s * 3.3, 0.9 * s), bevel=0.25))
        steel += [sc.box("tooth", (0.7, 1.0, 1.3), (88.2 + 1.2 * k, -s * 0.7, 0.9 * s), bevel=0.15) for k in range(4)]
    steel.append(rl.loft("lock", [section(x, -h, h, hz) for x, h, hz in ((15, 3.4, 2.1), (17, 4.0, 2.7), (24, 4.0, 2.7), (27, 2.9, 2.1))]))
    steel.append(sc.cylinder("screw", 1.7, 6.2, (20.5, 0, -3.1), segs=20))
    frame = Matrix((axis, opening, axis.cross(opening))).transposed().to_4x4()
    meshes = [sc.join_meshes("holder_steel", steel), sc.join_meshes("holder_gold", gold)]
    n_steel = len(meshes[0].polygons)
    me = sc.join_meshes("holder", meshes)
    for p in me.polygons:
        p.material_index = 0 if p.index < n_steel else 1
    me.transform(frame)
    return me, grip


def build():
    scene, pkg, subs = sc.new_scene(PKG)
    A, I, E = subs["Anatomy"], subs["Instruments"], subs["Environment"]
    m = {
        "fluid": sc.material("mat_wound_fluid", (0.55, 0.05, 0.05), roughness=0.08, alpha=0.20),
        "blood": sc.material("mat_wound_blood_pool", (0.30, 0.01, 0.02), roughness=0.06, alpha=0.88),
        "guide": sc.material("mat_guide_target", (0.20, 0.85, 0.45), roughness=0.4, alpha=0.6),
        "steel": sc.material("mat_steel", (0.80, 0.81, 0.82), metallic=1.0, roughness=0.24),
        "gold": sc.material("mat_carbide_insert", (0.86, 0.68, 0.36), metallic=1.0, roughness=0.38),
        "thread": sc.material("mat_suture_thread", (0.10, 0.16, 0.50), roughness=0.35),
    }
    plain = sc.material("mat_unbaked", (0.8, 0.8, 0.8))
    objs = {}
    half = LAC_LEN / 2 + 1
    xs = [sc.lerp(-PAD_L / 2, -half, k / 20) for k in range(20)] + [sc.lerp(-half, half, k / 64) for k in range(64)] \
        + [sc.lerp(half, PAD_L / 2, k / 20) for k in range(21)]
    z = [0.0, EPI, EPI + DERM, EPI + DERM + SUBCUT, EPI + DERM + SUBCUT + FASCIA]
    objs["skin_epidermis"] = sc.obj("skin_epidermis", layer("epi", z[0], z[1], xs, 26), [plain], A)
    objs["skin_dermis"] = sc.obj("skin_dermis", layer("derm", z[1], z[2], xs, 18, 4), [plain], A)
    objs["skin_subcutaneous"] = sc.obj("skin_subcutaneous", layer("fat", z[2], z[3], xs, 18, 24), [plain], A)
    objs["skin_deep_fascia_layer"] = sc.obj("skin_deep_fascia_layer", layer("fascia", z[3], z[4], xs[::4] + xs[-1:], 10, wound=False), [plain], A)

    # Wound contents: a wet film on the walls (its hull is also the wound zone) and pooled blood at the bottom.
    film = sc.ellipsoid("film", (LAC_LEN / 2 * 0.97, LAC_GAP / 2 * 0.86, LAC_DEPTH * 0.97), nu=72, nv=36)
    bm = bmesh.new()
    bm.from_mesh(film)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z > 1e-6], context="VERTS")
    n_film = len(bm.faces)
    pool_d = 3.1
    f = math.sqrt(1 - (pool_d / LAC_DEPTH) ** 2)
    pool = [bm.verts.new(Vector((LAC_LEN / 2 * f * math.cos(a), LAC_GAP / 2 * f * math.sin(a), -pool_d)) * sc.MM)
            for a in (2 * math.pi * k / 48 for k in range(48))]
    bm.faces.new(pool)
    bm.to_mesh(film)
    bm.free()
    for p in film.polygons:
        p.material_index = 0 if p.index < n_film else 1
    objs["skin_wound_gap"] = sc.obj("skin_wound_gap", film, [m["fluid"], m["blood"]], A)

    # Planned bite sites: entry on the -y side, exit on the +y side, BITE mm from the local wound edge.
    depth = EPI + DERM
    for i, x in enumerate(suture_xs(), 1):
        for side, sgn in (("entry", -1), ("exit", 1)):
            y = sgn * (half_gap(x) + BITE)
            name = f"guide_bite_{i}_{side}"
            objs[name] = sc.obj(name, sc.cylinder(name, GUIDE_R, depth + 0.2, (x, y, surf(y) - depth), (0, 0, 1), 24), [m["guide"]], A)

    # Needle in the plane across the wound, origin at its point; holder and thread are children, so they move with it.
    c = Vector(PIVOT)
    a0 = math.atan2(-c.z, -c.y)

    def on_arc(t):  # t = 0 point, 1 swage
        a = a0 - math.radians(135) * t
        return c + Vector((0, NEEDLE_R * math.cos(a), NEEDLE_R * math.sin(a)))
    needle = sc.obj("instrument_suture_needle_3_8", sc.tube("nd", [on_arc(k / 48) for k in range(49)], [
        (NEEDLE_WIRE / 2 * min(1.0, 0.04 + k / 9), NEEDLE_WIRE / 2 * min(1.0, 0.04 + k / 11)) for k in range(49)], 14), [m["steel"]], I)
    needle.location = Vector((-10.5, -16.0, 9.0)) * sc.MM
    t = 0.64                                              # unverified, commonly taught: grip about 2/3 back from the point
    a = a0 - math.radians(135) * t
    radial, tangent = Vector((0, math.cos(a), math.sin(a))), Vector((0, math.sin(a), -math.cos(a)))
    tilt = math.radians(35)
    hm, grip = needle_holder(on_arc(t), (Vector((math.cos(tilt), 0, 0)) + tangent * math.sin(tilt)).normalized(), radial)
    holder = sc.obj("instrument_needle_holder", hm, [m["steel"], m["gold"]], I)
    rl.crisp(holder)
    tail = on_arc(1.0)
    pts = [Vector((46 * s ** 1.4 + 3 * math.sin(7 * s), 24 * math.sin(math.pi / 2 * s) + 4 * math.sin(6 * s),
                   11 * math.sin(math.pi * s) - 5 * s)) for s in (k / 60 for k in range(61))]
    thread = sc.obj("instrument_suture_thread", sc.tube("th", pts, [THREAD_D / 2] * 61, 8, ref=(0, 0, 1)), [m["thread"]], I)
    for child, at in ((holder, grip), (thread, tail)):
        child.parent, child.location = needle, at * sc.MM
    rl.helper("instrument_suture_needle_3_8_pivot", needle, PIVOT, I)
    objs.update({"instrument_suture_needle_3_8": needle, "instrument_suture_thread": thread, "instrument_needle_holder": holder})

    # Fenestrated sterile drape over the limb (cloth simulation), window around the pad.
    table_z = -46.0
    win = (36.0, 21.0)
    limb = sc.tube("limb", [(x, 0, -LIMB_R) for x in (-150, -140, -120, 120, 140, 150)], [12, 40, LIMB_R, LIMB_R, 40, 12], 64)
    cloth = rl.drape("drape", (360, 300), (0, 0), 3.0, lambda x, y: surf(min(abs(y), 45.0)) + 0.9,
                     [limb, sc.box("table", (600, 600, 10), (0, 0, table_z - 5))],
                     hole=lambda x, y: abs(x) < win[0] - 0.1 and abs(y) < win[1] - 0.1,
                     pinned=lambda x, y: abs(x) < win[0] + 6.1 and abs(y) < win[1] + 6.1)
    fabric = rl.fabric("drape_fabric", (0.20, 0.47, 0.52))
    objs["environment_drape"] = sc.obj("environment_drape", cloth, [fabric], E)
    objs["environment_table"] = sc.obj("environment_table", sc.box("tb", (460, 400, 10), (0, 0, table_z - 5.5), bevel=3), [fabric], E)
    rl.planar_uv(objs["environment_table"])

    for n, o in objs.items():
        if n.startswith(("guide_", "skin_")) and n != "skin_wound_gap":
            o.data.validate()  # doubled sliver faces at the two wound corners
            rl.crisp(o, 50)
    epi = objs["skin_epidermis"]
    rl.set_mask(epi, "mask_red", lambda x, y, z: math.exp(-(edge_dist(x, y) / 2.6) ** 2))
    rl.set_mask(epi, "mask_blood", lambda x, y, z: 0.72 * math.exp(-(edge_dist(x, y) / 1.5) ** 2))
    rl.bake_look(epi, "suture_epidermis", lambda n: rl.skin_look(n, red="mask_red", blood="mask_blood"))
    rl.bake_look(objs["skin_dermis"], "suture_dermis", rl.dermis_look, 1024)
    rl.bake_look(objs["skin_subcutaneous"], "suture_fat", rl.fat_look, 2048, ao=0.3)
    rl.bake_look(objs["skin_deep_fascia_layer"], "suture_muscle", rl.muscle_look, 1024)

    far = half_gap(-4)  # names point at what is visible: the far wound wall shows dermis above fat
    for name, at in (("skin_epidermis", (22, -13, surf(13))), ("skin_dermis", (-7, half_gap(-7), -0.9)), ("skin_subcutaneous", (4, far * 0.8, -2.6)),
                     ("skin_wound_gap", (0, 0, -3.1)), ("skin_deep_fascia_layer", (-24, -12, z[3] * -1)), ("environment_drape", (58, -30, surf(30) + 1))):
        rl.helper(name + "_label", objs[name], at, A if name.startswith("skin") else E)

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
        # One roll of the needle about its pivot, starting with the point resting on the entry target, must cross the
        # wound and come up through the exit target (the runtime's W key does exactly this).
        y0 = -(half_gap(x) + BITE)
        c = Vector((0, y0, surf(y0) + 0.6)) + Vector(PIVOT)
        a0 = math.atan2(-PIVOT[2], -PIVOT[1])
        path = [(c.y + NEEDLE_R * math.cos(a0 + q), c.z + NEEDLE_R * math.sin(a0 + q)) for q in (math.radians(k / 4) for k in range(400))]
        assert any(abs(y + y0) < GUIDE_R and surf(y) - EPI - DERM < z < surf(y) + 0.2 for y, z in path), f"bite {i} misses its exit"
        assert any(abs(y) < half_gap(x) and z > -LAC_DEPTH for y, z in path), f"bite {i} does not cross the wound"
        assert min(z - surf(y) for y, z in path) > -(EPI + DERM + SUBCUT), f"bite {i} reaches the fascia"
    xs = suture_xs()
    assert all(abs((b - a) - SPACING) < 1e-6 for a, b in zip(xs, xs[1:]))
    assert abs(xs[-1]) + GUIDE_R < LAC_LEN / 2, "sutures must lie along the laceration"
    lo, hi = sc.bounds_mm(objs["skin_wound_gap"])
    assert hi[2] <= 1e-3 and abs(lo[2] + LAC_DEPTH) < 0.2, (lo, hi)
    # Thickness along the pad's end columns (away from the wound lip): the curvature drops out, only the layer remains.
    zs = [v.co.z / sc.MM for v in objs["skin_dermis"].data.vertices if abs(v.co.x / sc.MM + PAD_L / 2) < 1e-3 and abs(v.co.y) < 1e-7]
    assert abs(max(zs) - min(zs) - DERM) < 0.01, zs
    print("[check] suturing geometry OK")


def procedure():
    steps = [
        {"id": "inspect", "title": "Inspect and prepare wound", "goal": "Inspect the laceration and prepare the field before closure.", "completeOn": "manual"},
    ]
    tools = ["suture-needle", "needle-holder"]
    for i in range(1, N_SUTURES + 1):
        steps += [
            {"id": f"suture-{i}-enter", "title": f"Suture {i}: enter", "instruments": tools, "completeOn": {"event": f"bite_{i}_entry"},
             "goal": f"Place the needle point on the green entry dot {i} on the near side and push it into the skin."},
            {"id": f"suture-{i}-exit", "title": f"Suture {i}: cross and exit", "instruments": tools, "completeOn": {"event": f"bite_{i}_exit"},
             "goal": f"Keep rolling the needle along its curve, through the wound, until it comes out at the green exit dot {i} on the far side; tie the knot."},
        ]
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
        "disclaimer": "Draft, not clinically reviewed. Illustrative layered skin patch, not imaging-derived. For training research only; not for clinical use. Metrics are descriptive and do not indicate clinical competence.",
        "anatomy": [
            {"id": "epidermis", "name": "Epidermis", "node": "skin_epidermis", "provenance": SRC_EPI},
            {"id": "dermis", "name": "Dermis", "node": "skin_dermis", "provenance": SRC_DERM},
            {"id": "subcutaneous", "name": "Subcutaneous tissue", "node": "skin_subcutaneous", "provenance": SRC_SUBCUT},
            {"id": "deep-fascia", "name": "Deep fascia / muscle (non-anatomical base)", "node": "skin_deep_fascia_layer", "provenance": "unverified, visual"},
            {"id": "wound", "name": "Laceration (wound gap)", "node": "skin_wound_gap", "provenance": "Scenario geometry, unverified"},
        ] + [{"id": f"bite-{i}-{s}", "name": f"Planned bite {i} ({s})", "node": f"guide_bite_{i}_{s}", "provenance": SRC_BITE}
             for i in range(1, N_SUTURES + 1) for s in ("entry", "exit")]
        + [{"id": "drape", "name": "Sterile drape", "node": "environment_drape", "provenance": "Visual only"}],
        "instruments": [
            {"id": "suture-needle", "name": "Curved needle, 3/8 circle", "node": "instrument_suture_needle_3_8",
             "dimensions": {"arcLength": sc.sourced(NEEDLE_LEN, "mm"), "wireDiameter": sc.sourced(NEEDLE_WIRE, "mm")}},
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
            {"id": "step-duration", "name": "Time per step", "unit": "s", "definition": "Time from step start to completion, per step.",
             "source": "Descriptive measure; no reference value (Literature & Research/architecture/10 section 5)"},
            {"id": "skin-entries", "name": "Skin entries", "unit": "count",
             "definition": "Number of times the needle point entered the skin_epidermis contact hull, which spans the wound (one per clean bite).",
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
        "geometry": "ILLUSTRATIVE curved skin layers with a lens-shaped laceration, procedural baked textures and a cloth-simulated drape; not imaging-derived. Not for clinical use.",
        "generator": "Simulations/pipeline/blender/assets/build_sim_suturing.py",
        "units": "metres in the glb (+Y up, glTF); values below in mm",
        "dimensions": {
            "epidermis": sc.sourced(EPI, "mm", SRC_EPI), "dermis": sc.sourced(DERM, "mm", SRC_DERM),
            "subcutaneous": sc.sourced(SUBCUT, "mm", SRC_SUBCUT), "deepBase": sc.sourced(FASCIA, "mm"),
            "lacerationLength": sc.sourced(LAC_LEN, "mm"), "lacerationGap": sc.sourced(LAC_GAP, "mm"),
            "lacerationDepth": sc.sourced(LAC_DEPTH, "mm"),
            "biteFromEdge": sc.sourced(BITE, "mm", SRC_BITE), "sutureSpacing": sc.sourced(SPACING, "mm", SRC_BITE),
            "needleArcLength": sc.sourced(NEEDLE_LEN, "mm"), "needleWire": sc.sourced(NEEDLE_WIRE, "mm"),
            "threadDiameter": sc.sourced(THREAD_D, "mm"), "limbRadius": sc.sourced(LIMB_R, "mm"),
        },
    })
    tools = ("instrument_suture_needle_3_8", "instrument_suture_thread", "instrument_needle_holder")
    sc.render_previews(scene, objs, [
        ("overview.png", (95, -130, 120), (8, 0, -4), (), (), 0),
        ("closeup.png", (24, -42, 40), (0, 0, -2), tools, (), 0),
        ("section.png", (62, -78, 34), (2, 0, -8), (*tools, "environment_drape", "environment_table"), (), 0),
    ], "suturing", env=rl.studio_env())
    print("[build] done")


if __name__ == "__main__":
    main()
