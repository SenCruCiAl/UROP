# Export -> package -> sign -> load

*2026-11-18, status: active*

1. **Export:** `.blend` (in git) -> pipeline add-on -> `.glb` + textures/animations/config, fixed settings, Blender version recorded.
2. **Package:** builder writes `manifest.json` (sha256, size, kind per file; `source {tool, toolVersion, sourceFile,
   sourceCommit}`; validation). Dirty trees refused for non-draft.
3. **Verify:** re-hash, schema, path rules, budgets, naming, optional Khronos glTF-Validator.
4. **Sign:** backend signs manifest bytes (Ed25519) -> `manifest.sig`; stores objects by sha256.
5. **Distribute:** shell downloads missing objects, verifies signature + hashes.
6. **Load:** Unity re-checks hashes, loads `entry` via glTFast at runtime (prototype); AssetBundles optional later.

Versions are immutable (`id@version` never changes). Review flow: draft -> internal-review -> clinician-reviewed; any
content change returns to draft.

See [package-format-and-signing](../architecture/package-format-and-signing.md), [blender-authoring-conventions](blender-authoring-conventions.md), BUG 003 no signing public key.
