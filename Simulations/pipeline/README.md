# SurgiFlow content pipeline

Blender scene -> validated `.glb` export -> package folder with `manifest.json` (schema:
`../contracts/package-manifest.schema.json`) -> signed by the backend -> installed by the desktop cache.

```
blender/surgiflow_export.py   Blender 4.x add-on: validate + export package collections to .glb + export-info.json
packager/build_package.py     export folder + metadata -> manifest.json (stdlib)
packager/verify_package.py    package folder vs manifest (+ Ed25519 signature if `cryptography` is installed)
packager/diff_packages.py     added / changed / removed files and objects to download between two versions
packager/common.py            shared path-safety, hashing, kind and schema rules (mirrors desktop/src/package-cache.mjs)
tests/                        pytest
```

## Blender add-on

Install from disk (Edit > Preferences > Add-ons). Mark collections in Properties > Collection > *SurgiFlow Package*;
use the 3D Viewport sidebar > SurgiFlow panel. Validation (export is blocked on any error):

- Scene units Metric, Unit Scale 1.0 (metres).
- Mesh rotation and scale applied, no delta transforms (location is allowed: it is real placement).
- Object and material names match the configurable regex (default `lower_snake_case`); collection names are
  folder-safe (`a-z0-9 . _ -`).
- Triangle budget per object and per collection, counted after modifiers.
- Materials use nodes, the output is driven by a Principled BSDF and no other shader nodes are used.
- Image textures exist on disk (or are packed), load, and are within the max size.

Export writes `<export dir>/<collection>/<collection>.glb` (GLB, +Y up, modifiers applied, no cameras/lights)
and `export-info.json` (Blender version, source `.blend`, UTC timestamp). The add-on was written for Blender 4.x
but has **not been run in Blender** here (only syntax-checked by the tests).

## Build, verify, diff

```
python packager/build_package.py EXPORT/molar-access --id endo.molar-access --version 1.0.0 \
    --title "Molar access cavity" --min-runtime 0.5.0 --entry molar-access.glb \
    --region "Mandible" --category "Endodontics" --validation-status draft
python packager/verify_package.py EXPORT/molar-access [--public-key backend.pub.pem]
python packager/diff_packages.py OLD_DIR NEW_DIR [--json]
```

- Files sorted by path, forward slashes, sha256 + size, kind from extension. `manifest.json` / `manifest.sig` are never listed.
- Refuses symlinks/junctions, unsafe or non-portable paths, an entry that is not a listed file, and
  `clinician-reviewed` without `--reviewed-by` and `--review-date` (contract: nothing is shown as validated otherwise).
- Signing is the backend's job (`manifest.sig`, Ed25519 over the exact manifest bytes). `verify_package.py` says
  "signature NOT checked" when `cryptography` is not installed rather than pretending.

## Tests

```
python -m pytest Simulations/pipeline -q
```
