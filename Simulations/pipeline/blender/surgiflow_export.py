"""SurgiFlow export add-on for Blender 4.x.

Install: Edit > Preferences > Add-ons > Install from Disk > this file. Panel: 3D Viewport sidebar (N) > SurgiFlow.
Mark collections as packages in Properties > Collection > SurgiFlow Package.

Validate checks the whole scene; Export validates first, then writes for every marked collection:
  <export dir>/<collection name>/<collection name>.glb   (glTF binary, +Y up, modifiers applied)
  <export dir>/<collection name>/export-info.json        (blender version, source .blend, timestamp)
That folder is the input of Simulations/pipeline/packager/build_package.py.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone

import bpy
from bpy.props import BoolProperty, IntProperty, PointerProperty, StringProperty

bl_info = {
    "name": "SurgiFlow Export",
    "author": "SurgiFlow",
    "version": (0, 1, 0),
    "blender": (4, 0, 0),
    "location": "View3D > Sidebar > SurgiFlow",
    "description": "Validate and export package collections to glTF (.glb) for SurgiFlow",
    "category": "Import-Export",
}

_EPS = 1e-5
_SAFE_DIR_RE = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*$")


# ---------------------------------------------------------------- settings

class SurgiFlowSceneSettings(bpy.types.PropertyGroup):
    export_dir: StringProperty(name="Export folder", subtype="DIR_PATH", default="//surgiflow_export/")
    name_pattern: StringProperty(
        name="Name pattern", default=r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$",
        description="Regex every exported object and material name must match (lower_snake_case by default)")
    max_tris_object: IntProperty(name="Max tris / object", default=100_000, min=1)
    max_tris_collection: IntProperty(name="Max tris / collection", default=500_000, min=1)
    max_image_px: IntProperty(name="Max image size (px)", default=4096, min=1)


class SurgiFlowCollectionSettings(bpy.types.PropertyGroup):
    is_package: BoolProperty(name="Export as SurgiFlow package", default=False)


# ---------------------------------------------------------------- validation

def package_collections(scene):
    in_scene = set(scene.collection.children_recursive)
    return [c for c in bpy.data.collections if c.surgiflow.is_package and c in in_scene]


def _image_nodes(mat):
    if not mat.use_nodes or not mat.node_tree:
        return []
    return [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]


def _check_material(mat, issues, where):
    if not mat.use_nodes or not mat.node_tree:
        issues.append(("ERROR", f"{where}: material '{mat.name}' does not use nodes"))
        return
    nodes = mat.node_tree.nodes
    shaders = [n for n in nodes if n.type.startswith("BSDF_") or n.type in {"EMISSION", "SUBSURFACE_SCATTERING", "HOLDOUT", "MIX_SHADER", "ADD_SHADER"}]
    if not any(n.type == "BSDF_PRINCIPLED" for n in shaders):
        issues.append(("ERROR", f"{where}: material '{mat.name}' has no Principled BSDF"))
    for n in shaders:
        if n.type != "BSDF_PRINCIPLED":
            issues.append(("ERROR", f"{where}: material '{mat.name}' uses non-PBR shader node '{n.name}' ({n.type})"))
    out = next((n for n in nodes if n.type == "OUTPUT_MATERIAL" and n.is_active_output), None)
    if out is None or not out.inputs["Surface"].is_linked:
        issues.append(("ERROR", f"{where}: material '{mat.name}' output Surface is not connected"))
    elif out.inputs["Surface"].links[0].from_node.type != "BSDF_PRINCIPLED":
        issues.append(("ERROR", f"{where}: material '{mat.name}' output is not driven by a Principled BSDF"))


def _check_image(img, settings, issues, where):
    if img is None:
        issues.append(("ERROR", f"{where}: image texture node with no image"))
        return
    if img.source not in {"FILE", "GENERATED"}:
        issues.append(("ERROR", f"{where}: image '{img.name}' source {img.source} is not supported"))
    if img.source == "FILE" and not img.packed_file:
        path = bpy.path.abspath(img.filepath, library=img.library)
        if not img.filepath or not os.path.isfile(path):
            issues.append(("ERROR", f"{where}: image '{img.name}' file is missing ({img.filepath or 'no path'})"))
            return
    w, h = img.size[0], img.size[1]
    if w == 0 or h == 0:
        issues.append(("ERROR", f"{where}: image '{img.name}' could not be loaded"))
    elif max(w, h) > settings.max_image_px:
        issues.append(("ERROR", f"{where}: image '{img.name}' is {w}x{h}, limit {settings.max_image_px}px"))


def _tri_count(obj, depsgraph):
    """Triangles after modifiers (what the glTF exporter writes with export_apply=True)."""
    ev = obj.evaluated_get(depsgraph)
    mesh = ev.to_mesh()
    try:
        mesh.calc_loop_triangles()
        return len(mesh.loop_triangles)
    finally:
        ev.to_mesh_clear()


def validate_scene(context):
    """Returns list of (level, message); level is 'ERROR' or 'WARNING'."""
    scene = context.scene
    settings = scene.surgiflow
    issues = []
    us = scene.unit_settings
    if us.system != "METRIC" or abs(us.scale_length - 1.0) > _EPS:
        issues.append(("ERROR", f"Scene units must be Metric with Unit Scale 1.0 (metres); got {us.system}, scale {us.scale_length}"))

    try:
        name_re = re.compile(settings.name_pattern)
    except re.error as e:
        return [("ERROR", f"Name pattern is not a valid regex: {e}")]

    cols = package_collections(scene)
    if not cols:
        issues.append(("ERROR", "No collection is marked as a SurgiFlow package"))
    depsgraph = context.evaluated_depsgraph_get()
    checked_mats, checked_imgs = set(), set()

    for col in cols:
        if not _SAFE_DIR_RE.match(col.name):
            issues.append(("ERROR", f"Collection '{col.name}': name must be lowercase letters/digits with . _ - (used as folder/file name)"))
        col_tris = 0
        for obj in col.all_objects:
            where = f"{col.name}/{obj.name}"
            if not name_re.match(obj.name):
                issues.append(("ERROR", f"{where}: object name does not match pattern {settings.name_pattern}"))
            if obj.type not in {"MESH", "EMPTY", "ARMATURE", "CAMERA", "LIGHT"}:
                issues.append(("WARNING", f"{where}: {obj.type} objects are not exported as meshes; convert or remove"))
            if obj.type != "MESH":
                continue
            rot = obj.rotation_quaternion if obj.rotation_mode == "QUATERNION" else None
            rot_ok = (abs(rot.w - 1) < _EPS and all(abs(v) < _EPS for v in rot[1:])) if rot is not None \
                else all(abs(v) < _EPS for v in obj.rotation_euler)
            if not rot_ok or any(abs(s - 1.0) > _EPS for s in obj.scale):
                issues.append(("ERROR", f"{where}: rotation/scale not applied (Ctrl+A > Rotation & Scale)"))
            if any(abs(s - 1.0) > _EPS for s in obj.delta_scale) or any(abs(v) > _EPS for v in obj.delta_rotation_euler):
                issues.append(("ERROR", f"{where}: delta transforms must be cleared"))
            tris = _tri_count(obj, depsgraph)
            col_tris += tris
            if tris > settings.max_tris_object:
                issues.append(("ERROR", f"{where}: {tris:,} triangles exceeds {settings.max_tris_object:,} per object"))
            if not obj.material_slots:
                issues.append(("ERROR", f"{where}: no material"))
            for slot in obj.material_slots:
                mat = slot.material
                if mat is None:
                    issues.append(("ERROR", f"{where}: empty material slot"))
                    continue
                if mat.name in checked_mats:
                    continue
                checked_mats.add(mat.name)
                if not name_re.match(mat.name):
                    issues.append(("ERROR", f"material '{mat.name}': name does not match pattern"))
                _check_material(mat, issues, where)
                for node in _image_nodes(mat):
                    key = node.image.name if node.image else f"{mat.name}:{node.name}"
                    if key in checked_imgs:
                        continue
                    checked_imgs.add(key)
                    _check_image(node.image, settings, issues, f"material '{mat.name}'")
        if col_tris > settings.max_tris_collection:
            issues.append(("ERROR", f"Collection '{col.name}': {col_tris:,} triangles exceeds {settings.max_tris_collection:,}"))
    return issues


def _report(op, issues):
    errors = [m for lvl, m in issues if lvl == "ERROR"]
    for lvl, msg in issues:
        print(f"[SurgiFlow] {lvl}: {msg}")
    for msg in errors[:10]:
        op.report({"ERROR"}, msg)
    if len(errors) > 10:
        op.report({"ERROR"}, f"... and {len(errors) - 10} more errors (see system console)")
    return errors


# ---------------------------------------------------------------- operators

class SURGIFLOW_OT_validate(bpy.types.Operator):
    bl_idname = "surgiflow.validate"
    bl_label = "Validate"
    bl_description = "Check units, transforms, names, triangle budgets, images and materials"

    def execute(self, context):
        issues = validate_scene(context)
        errors = _report(self, issues)
        context.scene["surgiflow_last_validation"] = json.dumps(
            {"errors": len(errors), "warnings": len(issues) - len(errors), "at": datetime.now(timezone.utc).isoformat()})
        if not errors:
            self.report({"INFO"}, f"Validation passed ({len(issues)} warning(s))")
        return {"FINISHED"}


class SURGIFLOW_OT_export(bpy.types.Operator):
    bl_idname = "surgiflow.export"
    bl_label = "Validate & Export"
    bl_description = "Validate, then export each package collection to .glb with export-info.json"

    def execute(self, context):
        if not bpy.data.filepath:
            self.report({"ERROR"}, "Save the .blend file first (its path is recorded in export-info.json)")
            return {"CANCELLED"}
        issues = validate_scene(context)
        if _report(self, issues):
            self.report({"ERROR"}, "Export blocked: fix validation errors first")
            return {"CANCELLED"}
        if context.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")

        scene = context.scene
        root = bpy.path.abspath(scene.surgiflow.export_dir)
        view_layer = context.view_layer
        prev_selected = [o for o in view_layer.objects if o.select_get()]
        prev_active = view_layer.objects.active
        exported = []
        try:
            for col in package_collections(scene):
                out_dir = os.path.join(root, col.name)
                os.makedirs(out_dir, exist_ok=True)
                glb = os.path.join(out_dir, f"{col.name}.glb")
                for o in view_layer.objects:
                    o.select_set(False)
                objs = [o for o in col.all_objects if o.name in view_layer.objects]
                hidden = [o for o in objs if not o.visible_get()]
                if hidden:
                    self.report({"ERROR"}, f"{col.name}: hidden/excluded objects would be skipped: {', '.join(o.name for o in hidden[:5])}")
                    return {"CANCELLED"}
                for o in objs:
                    o.select_set(True)
                bpy.ops.export_scene.gltf(
                    filepath=glb,
                    export_format="GLB",
                    use_selection=True,
                    export_yup=True,
                    export_apply=True,
                    export_cameras=False,
                    export_lights=False,
                    export_extras=False,
                )
                info = {
                    "tool": "blender",
                    "toolVersion": bpy.app.version_string,
                    "sourceFile": os.path.basename(bpy.data.filepath),  # no absolute path (user name) in shipped files
                    "collection": col.name,
                    "exportedAt": datetime.now(timezone.utc).isoformat(),
                    "addonVersion": ".".join(map(str, bl_info["version"])),
                    "settings": {"format": "GLB", "yUp": True, "applyModifiers": True, "units": "metres"},
                    "validation": {"errors": 0, "warnings": len(issues)},
                }
                with open(os.path.join(out_dir, "export-info.json"), "w", encoding="utf-8", newline="\n") as f:
                    json.dump(info, f, indent=2)
                exported.append(col.name)
        finally:
            for o in view_layer.objects:
                o.select_set(o in prev_selected)
            view_layer.objects.active = prev_active
        self.report({"INFO"}, f"Exported {len(exported)} package(s) to {root}")
        return {"FINISHED"}


# ---------------------------------------------------------------- UI

class SURGIFLOW_PT_panel(bpy.types.Panel):
    bl_label = "SurgiFlow"
    bl_idname = "SURGIFLOW_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "SurgiFlow"

    def draw(self, context):
        s = context.scene.surgiflow
        col = self.layout.column()
        col.prop(s, "export_dir")
        col.prop(s, "name_pattern")
        col.prop(s, "max_tris_object")
        col.prop(s, "max_tris_collection")
        col.prop(s, "max_image_px")
        col.separator()
        cols = package_collections(context.scene)
        col.label(text=f"Package collections: {', '.join(c.name for c in cols) or 'none'}")
        last = context.scene.get("surgiflow_last_validation")
        if last:
            d = json.loads(last)
            col.label(text=f"Last validation: {d['errors']} error(s), {d['warnings']} warning(s)",
                      icon="CHECKMARK" if d["errors"] == 0 else "ERROR")
        col.operator(SURGIFLOW_OT_validate.bl_idname, icon="CHECKMARK")
        col.operator(SURGIFLOW_OT_export.bl_idname, icon="EXPORT")


class SURGIFLOW_PT_collection(bpy.types.Panel):
    bl_label = "SurgiFlow Package"
    bl_space_type = "PROPERTIES"
    bl_region_type = "WINDOW"
    bl_context = "collection"

    def draw(self, context):
        self.layout.prop(context.collection.surgiflow, "is_package")


_classes = (SurgiFlowSceneSettings, SurgiFlowCollectionSettings, SURGIFLOW_OT_validate, SURGIFLOW_OT_export,
            SURGIFLOW_PT_panel, SURGIFLOW_PT_collection)


def register():
    for c in _classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.surgiflow = PointerProperty(type=SurgiFlowSceneSettings)
    bpy.types.Collection.surgiflow = PointerProperty(type=SurgiFlowCollectionSettings)


def unregister():
    del bpy.types.Collection.surgiflow
    del bpy.types.Scene.surgiflow
    for c in reversed(_classes):
        bpy.utils.unregister_class(c)


if __name__ == "__main__":
    register()
