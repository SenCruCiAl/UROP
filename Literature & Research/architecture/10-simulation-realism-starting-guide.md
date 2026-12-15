# 10 How simulations should work and be made realistic (starting guide)

Status: proposal, 2026-11-19. This is a plan, not an implementation. It contains **no surgical simulation algorithms**
and no clinical values; those wait for the user's procedure specs and clinician review.
Builds on: [02-biomechanics-evaluation.md](02-biomechanics-evaluation.md) (solvers, haptics),
[07-blender-to-runtime-pipeline.md](07-blender-to-runtime-pipeline.md) (assets),
[../research/realism-and-academic-rigour-methods.md](../research/realism-and-academic-rigour-methods.md) (sources, validity).

## 1. What one simulation is

One simulation = one signed package (contract section 2) + one procedure module in the Unity runtime.

```
package (data, per procedure/version)          Unity runtime (code, shared by all packages)
  anatomy .glb (Blender, from CT/micro-CT)  -> ContentLoaders -> rendering
  tissue parameters (json, cited)           -> IBiomechanicsSolver   (SOFA / XPBD, chosen by the doc 02 spike)
  instrument definitions (json)             -> IRigidInteraction + IHapticDevice
  procedure definition (json: steps,        -> IProcedureModule      (generic step/state engine, reads data)
    allowed actions, measured events)
  metric definitions (json: name, unit,     -> ISessionRecorder -> IPC `event` frames -> shell outbox -> backend
    how measured, source)
```

Rule: **procedures are data, the engine is code.** A new procedure should normally mean a new package, not new runtime
code. The runtime only gains code when a procedure needs a new kind of interaction (for example cutting, suturing).

## 2. Realism is built in layers, each checked on its own

| Layer | What "realistic" means | How to get it | How to check it |
|---|---|---|---|
| Anatomy (geometry) | Real shapes and sizes, in millimetres | Segment CT / CBCT / micro-CT in 3D Slicer -> clean up in Blender -> `.glb`. Record scan ID, voxel size, licence, segmentation method in the manifest | Measure landmarks in the runtime against the source scan |
| Appearance | Looks like the clinical view | PBR materials per tissue, wet vs dry roughness, baked AO; reference photos from a clinician | Side-by-side with reference images, clinician face-validity rating |
| Rigid interaction | Instruments collide with hard tissue correctly | Unity physics / colliders (fine for bone, teeth, instruments) | Penetration and collision tests in EditMode |
| Soft tissue | Deforms plausibly with cited parameters | **Not Unity physics.** SOFA (SofaUnity) or custom XPBD, decided by the doc 02 spike; FEBio offline as the reference | Compare real-time deformation against FEBio for the same load; parameters cite a paper or measurement |
| Touch (haptics) | Forces feel like the real instrument | Haptic device on its own ~1 kHz thread (device datasheet to confirm), local force model | Expert rating; without a device, the app must not claim tactile realism |
| Procedure | Steps, choices and errors match real practice | Clinician writes the step list (template below); runtime runs it as data | Content validity: clinician panel reviews the step list and metrics |
| Measurement | Outputs are real measures, not game points | Named metrics with units (time, path length, error in mm, forces, events) logged per session | Construct validity: novices vs experts differ on the metrics |

Each layer can be "placeholder" while others mature, but the UI must say so (package `validation.status`, never
"validated" without a clinician review).

## 3. Recipe for the first realistic simulation (vertical slice)

1. **Spec (user + clinician).** Fill in the template in section 4 for one short procedure segment, not a whole operation.
2. **Anatomy.** Get one CT/micro-CT-derived model under a licence that allows this use; record provenance.
3. **Solver spike.** Run the doc 02 evaluation on that model (SOFA vs XPBD), pick one, record the decision as an ADR.
4. **Instruments.** Model 1-2 instruments in Blender with real dimensions from the manufacturer's sheet.
5. **Package.** Export -> `Simulations/pipeline` packager -> backend signs -> shell installs (already proven by the E2E run).
6. **Runtime.** Implement the generic step engine behind `IProcedureModule`, reading the spec's json. Metrics are emitted
   as IPC `event` frames, so session recording already works.
7. **Review.** Status `draft` -> `internal-review` -> `clinician-reviewed` (with reviewer + date) only after face and
   content review. Every unverified number carries `// CLINICIAN-REVIEW` and goes into `Project Info/review-queue.md`.
8. **Validity pilot.** Face/content survey first; construct validity (novice vs expert) only later.

## 4. Procedure spec template (what the user needs to provide)

```
Procedure: <name>, segment: <which part>
Target trainee level: <e.g. year-2 resident>
Anatomy: <structures needed, side, any variant/pathology>
Instruments: <name, manufacturer/model, key dimensions>
Steps (in order): <step - goal - allowed actions - what counts as complete>
Errors to detect: <name - definition - how it could be measured>
Metrics to report: <name - unit - definition - source>
Hardware: <mouse+keyboard | haptic device model | VR headset>
Out of scope: <what this simulation does not teach>
Reviewer: <clinician name/role>
```

## 5. Rules that keep it honest

- No number without a source; no source = "unverified" in the UI.
- Metrics are descriptive. No score implies clinical competence (decision: never fabricate competence scores).
- Unity physics is not a tissue model; visual plausibility is not validation.
- Keyboard/mouse builds are visual and decision-making trainers only.
- Blender stays a dev tool; nothing in a package requires it.

## 6. Open questions for the user

1. Which procedure comes first (specialty and segment)?
2. Target hardware: mouse/keyboard, a haptic device (which), or VR?
3. Who is the clinical reviewer?
4. Training product, research study, or both? It decides how much validation is needed before release.
