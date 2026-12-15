# Simulation package format and signing

*2026-11-18, status: active*

- A package is a folder (or zip) with `manifest.json` at its root (schema `package-manifest.schema.json`): id, semver
  version, `minRuntime`, `entry {kind: gltf|assetbundle, path}`, `files[] {path, sha256, size, kind}`, `validation`, `source`.
- Loader rejects on any hash/size mismatch, unlisted file, or path escaping the folder (`..`, absolute, drive letters).
- Backend signs the exact manifest bytes with **Ed25519** -> `manifest.sig` (base64). Shell verifies against the bundled
  public key; Unity re-checks hashes before loading. Plan key rotation (accepted keys with ids).
- Cache is content-addressed: `<cache>/objects/<sha256>`; installs at `<cache>/packages/<id>/<version>/`. Incremental
  update = download only missing sha256 objects (HTTP Range for resume). Keep the previous version until the new one verifies.
- `validation.status`: `draft | internal-review | clinician-reviewed` shown verbatim.

See [export-package-sign-load-pipeline](../assets/export-package-sign-load-pipeline.md), BUG 003 no signing public key, [never-fabricate-competence-scores](../decisions/never-fabricate-competence-scores.md).

- 2026-11-18 security pass changed this contract: see security review 2026 11 18.
