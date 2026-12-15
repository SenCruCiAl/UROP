# Blender authoring conventions

*2026-11-18, status: active*

- Units: metric, 1 Blender unit = 1 metre; anatomy at true size. Dimensions need a cited source, else tag `UNVERIFIED`.
- Axes: author Z-up, export glTF "+Y Up"; never rotate objects to compensate.
- Apply transforms (scale 1,1,1) except intentional pivots named `*_PIVOT`; origin at a meaningful anatomical point.
- Naming: `region_structure_part[_variant]` lower snake case (`tooth_46_crown`); materials `mat_<name>`; textures
  `<asset>_<map>_<size>.png`; no spaces or `.001`.
- One collection per package (`Anatomy`, `Instruments`, `Environment`, `Collision`, `Anim`); collision proxies `COL_`.
- Custom props: `tissue_id` (0-7 stable, append new), `source_ref`, `review_status`.
- glTF PBR metallic-roughness; bake procedural nodes; power-of-two textures (1k/2k, 4k by exception).
- Budgets (proposal): hero anatomy 20-60k tris, instruments 5-20k, scene < ~300k desktop / ~150k headset; LOD0/1/2.
- Tet meshes for physics are separate assets made with the biomechanics team.

See [export-package-sign-load-pipeline](export-package-sign-load-pipeline.md), [blender-dev-only](blender-dev-only.md).
