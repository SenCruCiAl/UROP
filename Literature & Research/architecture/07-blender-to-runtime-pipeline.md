# 07 Blender to runtime pipeline

Status: proposed, 2026-11-18. Matches `Code/contracts/README.md` section 2 and `Code/contracts/package-manifest.schema.json`. Blender is an authoring tool, invisible to end users. Anatomical content is never invented: every model needs a cited source and goes through clinical review before it can be called validated.

Erratum for doc 01 (5.5, open question 3): the manifest already has `minRuntime` (semver). Use it; no contract change needed.

## 1. Flow

```
Blender .blend (source, in version control)
  -> export add-on (Simulations/pipeline) -> .glb files (+ textures, animation, config)
  -> package builder: manifest.json (sha256, size, kind per file, source info, validation)
  -> verifier (re-hash, schema check, budgets, path rules)
  -> backend signs manifest bytes (Ed25519) -> manifest.sig
  -> backend stores objects by sha256 + signed manifest; catalogue entry
  -> shell downloads missing objects, verifies signature and hashes (doc 01 ADR-5.4)
  -> Unity re-checks hashes, loads entry
```

## 2. Blender authoring conventions

Values marked "proposal" are starting points to tune after profiling on target hardware (mid laptop iGPU; headset at 72+ fps), not requirements from a source.

| Topic | Convention |
|---|---|
| Units | Metric, scene unit scale 1.0, 1 Blender unit = 1 metre. Small anatomy (a tooth) is modelled at true size in metres (millimetre values as 0.00x); anatomical dimensions must come from a cited source, otherwise tag `UNVERIFIED` in the object custom properties |
| Axes | Author in Blender (Z up). Export with glTF "+Y Up" enabled (Blender default). glTF is +Y up, right-handed; Unity converts on import. Do not rotate objects to compensate |
| Transforms | Apply location/rotation/scale before export (Ctrl+A), except where an object is intentionally a pivot parent (name it `*_PIVOT`). Scale 1,1,1 on meshes |
| Origin | Origin at a meaningful anatomical or pivot point (not world origin by default) |
| Naming | `region_structure_part[_variant]` lower snake case, ASCII, unique: `tooth_46_crown`, `tooth_46_canal_mb`. Materials `mat_<name>`. Textures `<asset>_<map>_<size>.png` (e.g. `enamel_basecolor_2k`). No spaces, no `.001` suffixes |
| Collections | One collection per package; sub-collections `Anatomy`, `Instruments`, `Environment`, `Collision`, `Anim`. Only the package collection is exported |
| Collision | Separate low-poly proxy meshes with prefix `COL_`; decide convex vs mesh collider per object in the package config (not in the .blend) |
| Anatomy metadata | Custom properties on objects: `tissue_id` (matches the shader table in `Literature & Research/architecture/dst-platform-architecture.md`, 0-7 stable, new ids appended), `source_ref`, `review_status` |
| Materials | glTF PBR metallic-roughness (Principled BSDF mapped to base colour, metallic, roughness, normal, occlusion, emissive). Avoid procedural nodes that do not export; bake them. Transparent/translucent tissue effects handled in Unity shaders (`TissueRealistic`), keep export simple |
| Textures | Power-of-two; proposal: 1k for instruments and small parts, 2k for hero anatomy, 4k only by exception; PNG or JPEG source, KTX2 (Basis) compression supported by glTFast if used (verify); sRGB for base colour, linear for data maps |
| Meshes | Manifold, no n-gons in export (triangulate), no loose geometry, normals consistent. Smooth shading with split normals preserved; UV1 for textures, optional UV2 for baked AO (matches existing `TissueRealistic`: UV0.y baked AO) |
| Triangle budgets (proposal) | Hero anatomy 20-60k tris per structure; instruments 5-20k; environment props <10k; whole scene under about 300k on desktop, under about 150k for headset/tablet. LODs: LOD0 full, LOD1 about 50%, LOD2 about 25% as `name_LOD0/1/2` (Unity LODGroup built on import or by loader; verify glTFast support) |
| Deformable meshes | Tetrahedral/volume meshes for a physics solver are separate assets generated and reviewed with the biomechanics team (doc 02); not authored by hand in the export collection |
| Animation | Armature + actions named `anim_<what>`; bake NLA; no constraints that do not export; 30 fps |
| Rigging | Skinned meshes/shape keys export as skin and morph targets; keep <= 4 bone influences per vertex |

## 3. Export

| Setting | Value |
|---|---|
| Format | glTF Binary (`.glb`) |
| Include | Selected collection only; Mesh, Materials, Animation, Custom properties as glTF extras |
| Transform | +Y Up |
| Mesh | Apply modifiers, normals, UVs, tangents (if normal maps) |
| Compression | Draco optional (needs decoder support in Unity; verify glTFast/Draco setup before use) |
| Output | `models/*.glb`, `textures/*`, `animations/*`, `config/*.json`, optional `assetbundle/*` |
| Reproducibility | Export through the pipeline add-on/CLI with fixed settings; record Blender version and add-on version |

glTFast package: `com.unity.cloud.gltfast` (name per the project brief; confirm package id and Unity compatibility in Package Manager before use).

## 4. Packaging

Folder with `manifest.json` at root (schema: `Code/contracts/package-manifest.schema.json`).

| Manifest field | Source | Rule |
|---|---|---|
| `schema` | const | 1 |
| `id` | slug | lower-case, `[a-z0-9]` with `.` or `-` |
| `version` | semver | Bump per change; never reuse a version |
| `title`, `anatomicalRegion`, `procedureCategory` | catalogue | Display |
| `minRuntime` | semver | Lowest compatible Unity player build |
| `entry` | `{kind: gltf\|assetbundle, path}` | What the runtime loads first |
| `files[]` | `{path, sha256, size, kind}` | Every file listed; `kind` in model/texture/environment/animation/config/assetbundle/other |
| `validation` | `{status, reviewedBy?, date?, notes?}` | `draft`, `internal-review`, `clinician-reviewed`; "clinician-reviewed" requires reviewer and date (builder rejects otherwise) |
| `source` | `{tool, toolVersion, sourceFile, sourceCommit}` | Traceability (section 6) |

Builder/verifier checks: hashes and sizes; no unlisted files; forward-slash relative paths only, no `..`, absolute, drive letters, or backslashes; schema valid; budgets (triangles, texture sizes) within limits; names follow conventions; `.glb` loads in a headless validator (e.g. Khronos glTF-Validator, https://github.com/KhronosGroup/glTF-Validator; verify licence and use).

## 5. Signing, distribution, loading

| Step | Detail |
|---|---|
| Signing | Backend signs the exact manifest bytes with Ed25519; `manifest.sig` base64. Private key only on the backend (HSM/secret store); shell bundles the public key; plan key rotation (list of accepted public keys with ids) |
| Distribution | `GET /packages/{id}/{version}/manifest(.sig)`, `GET /packages/objects/{sha256}` (Range). Objects deduplicated across versions |
| Unity loading option 1: glTFast at runtime | Loads `.glb` from the installed package dir. Pros: no per-version Unity build, fast content iteration, small updates. Cons: runtime import cost, fewer Unity-side features baked (colliders, LODs, lightmaps), materials mapped to glTFast shaders (URP compatibility to verify), need custom material overrides for `TissueRealistic` |
| Unity loading option 2: AssetBundles built in Editor | Pros: pre-baked prefabs, colliders, shaders, fast load. Cons: bundles are tied to the Unity version and to the player build; every content change needs an Editor build; needs Unity licence for build farm |
| Decision (proposal) | Prototype and early content: glTFast at runtime (`entry.kind = gltf`). Production-heavy scenes may add AssetBundles (`entry.kind = assetbundle`) later; contract already allows both |
| Security | Load only from verified, installed package dirs; never from arbitrary paths; AssetBundles can contain scripts only if explicitly built so: ship data only, no executable code in packages (to confirm in review) |

Unity import notes for authors: FBX/glTF/USD are import formats in the editor; for runtime content we standardise on glTF. Colliders, LODs and prefabs for runtime-loaded glTF are generated by a loader script driven by `config/*.json`; to be designed in the Unity phase.

## 6. Versioning and traceability

| Item | Rule |
|---|---|
| Source of truth | `.blend` and export settings in git; `sourceFile` = repo-relative path; `sourceCommit` = full commit hash; dirty working tree builds refused for non-draft packages |
| Immutable versions | A published `id@version` never changes; fixes get a new version |
| Changelog | `config/CHANGELOG.md` (listed in `files`) states what changed anatomically and why |
| Provenance of anatomy | Each model references a source (dataset, paper, or clinician) in extras `source_ref`; absent = `UNVERIFIED` and blocks promotion above `draft` |
| Audit | Backend audit log records who published, status changes, signing key id |

## 7. Clinical review status flow

```mermaid
flowchart LR
  A[draft] -->|author submits, builder checks pass| B[internal-review]
  B -->|issues found| A
  B -->|clinician reviews anatomy and procedure content| C[clinician-reviewed]
  C -->|any content change| A
  C -->|withdrawn| W[withdrawn: not offered in catalogue]
```

Notes: `withdrawn` is a catalogue/availability state in the backend, not a manifest enum value (contract has only three). The UI shows `validation.status` verbatim; "validated" language only for `clinician-reviewed` with `reviewedBy` and `date`. A review covers specific content and version; it does not certify clinical competence of trainees or fitness for clinical use. Items needing clinician review are tracked in `Project Info/review-queue.md`.

## Open questions

1. Final triangle/texture budgets after profiling. 2. glTFast + URP + custom tissue shader compatibility. 3. Draco/KTX2 usage. 4. Who may sign (single backend key vs per-organisation). 5. Whether `withdrawn` needs a contract field.
