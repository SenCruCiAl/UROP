"""Blender headless: build a trivial PLACEHOLDER scene and export it with the SurgiFlow add-on (unchanged).

    blender --background --factory-startup --python Code/tools/e2e/make_placeholder_asset.py -- <work dir>

Writes <work dir>/placeholder.blend and <work dir>/export/pipeline-test/{pipeline-test.glb, export-info.json}.
The cube is not anatomy; it only proves the Blender -> package -> backend -> shell pipeline.
"""
import importlib.util
import os
import sys

import bmesh
import bpy

work = os.path.abspath(sys.argv[sys.argv.index("--") + 1])
addon_path = os.path.join(os.path.dirname(__file__), "..", "..", "..", "Simulations", "pipeline", "blender", "surgiflow_export.py")
spec = importlib.util.spec_from_file_location("surgiflow_export", os.path.abspath(addon_path))
addon = importlib.util.module_from_spec(spec)
sys.modules["surgiflow_export"] = addon  # Blender resolves the add-on's string annotations via sys.modules
spec.loader.exec_module(addon)
addon.register()

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = 1.0

col = bpy.data.collections.new("pipeline-test")
scene.collection.children.link(col)
col.surgiflow.is_package = True

mesh = bpy.data.meshes.new("placeholder_cube")
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=0.02)  # 2 cm, metres
bm.to_mesh(mesh)
bm.free()
obj = bpy.data.objects.new("placeholder_cube", mesh)
col.objects.link(obj)

mat = bpy.data.materials.new("placeholder_material")
if hasattr(mat, "use_nodes") and not mat.use_nodes:
    mat.use_nodes = True  # Blender 4.x; 5.x materials are always node based
mesh.materials.append(mat)

os.makedirs(work, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, "placeholder.blend"))
scene.surgiflow.export_dir = os.path.join(work, "export") + os.sep

issues = addon.validate_scene(bpy.context)
print("VALIDATION", issues)
result = bpy.ops.surgiflow.export()
print("EXPORT_RESULT", result)
sys.exit(0 if result == {"FINISHED"} else 1)
