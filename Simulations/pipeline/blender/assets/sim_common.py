"""Shared helpers for the headless SurgiFlow simulation builders (build_sim_*.py).

Every builder: builds meshes in millimetres (converted to metres, doc 07), exports the package collection through
Simulations/pipeline/blender/surgiflow_export.py, writes procedure.json + provenance.json next to the .glb and renders previews.
Run any builder with:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" -b --factory-startup --python <builder.py>
Then build manifest.json with Simulations/pipeline/packager/build_package.py (outside Blender).
"""
from __future__ import annotations

import json
import math
import os
import sys

import bmesh
import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
CONTENT = os.path.join(ROOT, "Simulations", "packages")
IMG_DIR = os.path.join(ROOT, "Project Info", "images", "assets")
MM = 0.001
UNVERIFIED = "unverified"
REVIEW = "draft, not clinically reviewed"


def sourced(value, unit, source=UNVERIFIED):
    return {"value": value, "unit": unit, "source": source}


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# ---------------------------------------------------------------- scene
def new_scene(pkg_id):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    pkg = bpy.data.collections.new(pkg_id)
    scene.collection.children.link(pkg)
    subs = {}
    for n in ("Anatomy", "Instruments", "Environment"):
        subs[n] = bpy.data.collections.new(n)
        pkg.children.link(subs[n])
    return scene, pkg, subs


def material(name, rgb, metallic=0.0, roughness=0.5, alpha=1.0):
    """glTF-exportable Principled material. rgb is sRGB 0-1 (visual choice unless stated)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*[srgb_to_linear(c) for c in rgb], 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
    return m


# ---------------------------------------------------------------- mesh builders (all inputs in mm)
def _mesh_from_bm(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


def box(name, size, center=(0, 0, 0), bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector(((v.co.x * size[0] + center[0]) * MM, (v.co.y * size[1] + center[1]) * MM,
                       (v.co.z * size[2] + center[2]) * MM))
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel * MM, segments=3, affect="EDGES", profile=0.5)
    return _mesh_from_bm(name, bm)


def blob(name, pos, nu=48, nv=32):
    """Closed surface from pos(theta, s) -> (x, y, z) mm; s=0 top pole, s=1 bottom pole."""
    bm = bmesh.new()
    top = bm.verts.new(Vector(pos(0.0, 0.0)) * MM)
    rings = []
    for i in range(1, nv):
        s = i / nv
        rings.append([bm.verts.new(Vector(pos(2 * math.pi * j / nu, s)) * MM) for j in range(nu)])
    bot = bm.verts.new(Vector(pos(0.0, 1.0)) * MM)
    for j in range(nu):
        k = (j + 1) % nu
        bm.faces.new((top, rings[0][k], rings[0][j]))
        bm.faces.new((bot, rings[-1][j], rings[-1][k]))
        for a, b in zip(rings, rings[1:]):
            bm.faces.new((a[j], a[k], b[k], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _mesh_from_bm(name, bm)


def ellipsoid(name, radii, center=(0, 0, 0), nu=40, nv=24, deform=None):
    """deform(x, y, z) -> (x, y, z), applied in mm to the unit-sphere point scaled by radii."""
    def pos(th, s):
        ph = math.pi * s
        p = (radii[0] * math.sin(ph) * math.cos(th), radii[1] * math.sin(ph) * math.sin(th), radii[2] * math.cos(ph))
        if deform:
            p = deform(*p)
        return (p[0] + center[0], p[1] + center[1], p[2] + center[2])
    return blob(name, pos, nu, nv)


def tube(name, pts, radii, segs=24, ref=(1, 0, 0), caps=True):
    """Sweep along a polyline pts [(x,y,z) mm]. radii: r or (r_n, r_b) per point (ellipse in the frame
    n = ref made perpendicular to the tangent, b = t x n). Closed with pole caps unless caps=False."""
    P = [Vector(p) for p in pts]
    last = len(P) - 1
    bm = bmesh.new()
    rings = []
    prev_n = Vector(ref)
    for i, p in enumerate(P):
        t = (P[min(i + 1, last)] - P[max(i - 1, 0)]).normalized()
        n = prev_n - t * prev_n.dot(t)
        if n.length < 1e-6:
            n = Vector((0, 0, 1)) - t * t.z
        n.normalize()
        prev_n = n
        b = t.cross(n)
        r = radii[i]
        rn, rb = (r, r) if not isinstance(r, (tuple, list)) else r
        rings.append([bm.verts.new((p + n * (rn * math.cos(a)) + b * (rb * math.sin(a))) * MM)
                      for a in (2 * math.pi * j / segs for j in range(segs))])
    for a, b in zip(rings, rings[1:]):
        for j in range(segs):
            k = (j + 1) % segs
            bm.faces.new((a[j], a[k], b[k], b[j]))
    if caps:
        for ring, p in ((rings[0], P[0]), (rings[-1], P[-1])):
            c = bm.verts.new(p * MM)
            for j in range(segs):
                bm.faces.new((c, ring[j], ring[(j + 1) % segs]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _mesh_from_bm(name, bm)


def cylinder(name, r, length, start=(0, 0, 0), direction=(0, 0, 1), segs=24, r_end=None):
    d = Vector(direction).normalized()
    s = Vector(start)
    ref = (1, 0, 0) if abs(d.x) < 0.9 else (0, 1, 0)
    return tube(name, [s, s + d * length], [r, r if r_end is None else r_end], segs, ref)


def join_meshes(name, meshes):
    """Merge closed part meshes into one mesh (parts may overlap; one object per anatomical structure)."""
    bm = bmesh.new()
    for me in meshes:
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    return _mesh_from_bm(name, bm)


def obj(name, mesh, mats, col, smooth_shade=True, mat_index=None):
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.triangulate(bm, faces=bm.faces)  # doc 07: no n-gons
    bm.to_mesh(mesh)
    bm.free()
    if smooth_shade:
        mesh.shade_smooth()
    o = bpy.data.objects.new(name, mesh)
    for m in mats:
        o.data.materials.append(m)
    if mat_index:
        for p in mesh.polygons:
            p.material_index = mat_index(p)
    col.objects.link(o)
    return o


def boolean(target, other, op="DIFFERENCE"):
    """Apply an exact boolean on target (other is left untouched)."""
    mod = target.modifiers.new("bool", "BOOLEAN")
    mod.operation, mod.object, mod.solver = op, other, "EXACT"
    mod.material_mode = "INDEX"  # cut faces take the target's materials; no empty slot from the operand
    bpy.context.view_layer.objects.active = target
    with bpy.context.temp_override(object=target, active_object=target, selected_objects=[target]):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    me = target.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    keep =[i for i, m in enumerate(me.materials) if m is not None]
    if len(keep) < len(me.materials):  # exact solver may add the operand's empty slot: fold its faces into slot 0
        remap = {old: new for new, old in enumerate(keep)}
        for p in me.polygons:
            p.material_index = remap.get(p.material_index, 0)
        for i in reversed(range(len(me.materials))):
            if me.materials[i] is None:
                me.materials.pop(index=i)


def scratch_obj(mesh):
    """Temporary object (boolean operand or cutter); remove with drop()."""
    o = bpy.data.objects.new(mesh.name + "_tmp", mesh)
    bpy.context.scene.collection.objects.link(o)
    return o


def drop(o):
    me = o.data
    bpy.data.objects.remove(o)
    bpy.data.meshes.remove(me)


def tri_count(o):
    o.data.calc_loop_triangles()
    return len(o.data.loop_triangles)


def bounds_mm(o):
    xs = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return (tuple(min(v[i] for v in xs) / MM for i in range(3)), tuple(max(v[i] for v in xs) / MM for i in range(3)))


def dims_mm(o):
    lo, hi = bounds_mm(o)
    return tuple(round(h - l, 3) for l, h in zip(lo, hi))


def tag(objs, sources):
    """doc 07 metadata: source_ref + review_status on every object."""
    for n, o in objs.items():
        o["review_status"] = REVIEW
        o["source_ref"] = sources.get(n, UNVERIFIED)


# ---------------------------------------------------------------- export + files
def export(scene, pkg, pkg_id, blend_path, max_tris_object=60_000, max_tris_collection=150_000):
    sys.path.insert(0, os.path.join(ROOT, "Simulations", "pipeline", "blender"))
    import surgiflow_export

    surgiflow_export.register()
    pkg.surgiflow.is_package = True
    scene.surgiflow.export_dir = CONTENT
    scene.surgiflow.max_tris_object = max_tris_object          # doc 07: hero anatomy 20-60k
    scene.surgiflow.max_tris_collection = max_tris_collection  # doc 07: headset/tablet scene
    os.makedirs(os.path.join(CONTENT, pkg_id), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    issues = surgiflow_export.validate_scene(bpy.context)
    for lvl, msg in issues:
        print(f"[build] {lvl}: {msg}")
    if any(lvl == "ERROR" for lvl, _ in issues):
        raise SystemExit("validation failed")
    if bpy.ops.surgiflow.export() != {"FINISHED"}:
        raise SystemExit("export failed")


def write_json(pkg_id, fname, data):
    with open(os.path.join(CONTENT, pkg_id, fname), "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def write_provenance(pkg_id, objs, prov):
    tris = {n: tri_count(o) for n, o in sorted(objs.items())}
    prov = {"package": pkg_id, "status": REVIEW, **prov, "triangles": {**tris, "total": sum(tris.values())},
            "blender": bpy.app.version_string}
    write_json(pkg_id, "provenance.json", prov)
    print("[build] triangles:", json.dumps(prov["triangles"]))


# ---------------------------------------------------------------- previews
def render_previews(scene, objs, shots, prefix, env=None):
    """shots: [(fname, cam_mm, target_mm, hide_names, cut_names, cut_y_mm)]; cut removes y < cut_y (render only).
    env: optional equirectangular image that lights and reflects in the scene."""
    os.makedirs(IMG_DIR, exist_ok=True)
    try:
        scene.render.engine = "BLENDER_EEVEE"
    except TypeError:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x, scene.render.resolution_y = 1280, 800
    world = bpy.data.worlds.new("preview_world")
    world.color = (0.18, 0.19, 0.21)
    scene.world = world
    if env:
        world.use_nodes = True
        tex = world.node_tree.nodes.new("ShaderNodeTexEnvironment")
        tex.image = env
        bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
        world.node_tree.links.new(tex.outputs[0], bg.inputs["Color"])
        bg.inputs["Strength"].default_value = 0.35
    scene.view_settings.view_transform = "Standard"
    cam = bpy.data.objects.new("preview_cam", bpy.data.cameras.new("preview_cam"))
    cam.data.clip_start, cam.data.clip_end, cam.data.lens = 0.005, 1.5, 50  # tight range: 0.1 mm layers z-fight otherwise
    scene.collection.objects.link(cam)
    scene.camera = cam
    lights = []
    for nm, e in (("key", 1.0), ("fill", 0.4), ("rim", 0.5)):
        lo = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "AREA"))
        scene.collection.objects.link(lo)
        lights.append((lo, e))

    def aim(o, target):
        o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()

    for fname, cam_mm, tgt_mm, hide, cut, cut_y in shots:
        tgt, cl = Vector(tgt_mm) * MM, Vector(cam_mm) * MM
        dist = (cl - tgt).length
        for (lo, e), off in zip(lights, ((0.6, -0.8, 0.6), (-0.8, -0.4, 0.2), (0.0, 0.8, 0.5))):
            lo.location = tgt + Vector(off) * dist
            lo.data.size, lo.data.energy = dist * 0.5, (6 if env else 15) * e * dist * dist  # ~0.15 W at 0.1 m, as the endo build
            aim(lo, tgt)
        for n, o in objs.items():
            o.hide_render = n in hide
        cutter = None
        if cut:
            cutter = scratch_obj(box("section_cutter", (2000, 2000, 2000), (0, cut_y - 1000, 0)))
            cutter.hide_render = True
            cutter.data.materials.append(material("mat_cut_face", (0.86, 0.76, 0.56), roughness=0.6))
            for n in cut:
                m = objs[n].modifiers.new("section", "BOOLEAN")
                m.operation, m.object, m.solver = "DIFFERENCE", cutter, "EXACT"
                if any(x.type == "TEX_IMAGE" for x in objs[n].active_material.node_tree.nodes):
                    m.material_mode = "TRANSFER"  # a baked texture has no pixels for the cut face
                m.use_self = True  # joined structures (e.g. vertebra parts) overlap themselves
        cam.location = cl
        aim(cam, tgt)
        scene.render.filepath = os.path.join(IMG_DIR, f"{prefix}_{fname}")
        bpy.ops.render.render(write_still=True)
        if cut:
            for n in cut:
                objs[n].modifiers.remove(objs[n].modifiers["section"])
            drop(cutter)
