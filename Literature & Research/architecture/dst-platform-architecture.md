# SurgiFlow DST platform: architecture

How the root-canal prototype is split so that future AR digital surgical twins (other teeth, knee, spine, ...)
can be added as modules of one app instead of separate games.

## Layers

```
Assets/SurgiFlow/
  Core/                       shared by every procedure module (asmdef SurgiFlow.Core, no module dependencies)
    Scripts/ClinicalTheme.cs    one palette for the whole product (dark, low-glare, surgical-monitor style)
    Scripts/HudKit.cs           IMGUI widgets: panels, meters, key-caps, step chips, checkboxes, lines
    Scripts/ProcedureBriefing.cs data a module fills in: briefing (patient, end goal, steps + why) and OutcomeReport
    Scripts/ProcedureScreens.cs  shared full-screen BRIEFING and DEBRIEF screens drawn from that data
    Shaders/TissueRealistic     texture-free tissue shading driven by a tissue-id table (UV0.x) + baked AO (UV0.y)
    Shaders/InstrumentMetal     polished-steel / silicone / gutta-percha instruments (UV0 = angle, mm-from-tip)
    Shaders/Backdrop            neutral clinical backdrop
  Endo/                       the root-canal module (asmdef SurgiFlow.Endo -> SurgiFlow.Core)
    ToothData / EndoTwin        dataset-driven anatomy + the twin (pure C#, unit-tested, logs CSV/JSON)
    ARLayer                     simulated tracker (registration error, latency, motion) + adaptive prompts
    ToothModel / InstrumentRig  procedural meshes rendered with the Core shaders
    RadiographView              simulated periapical radiograph from the same geometry
    EndoBriefing                briefing text, progress toward the end goal, patient-outcome report
    EndoHud / EndoSession       module HUD + MonoBehaviour that wires it all together
```

Rule: the twin (state + rules) never depends on rendering, UI or input. Rendering, the HUD and AR read the
twin; only the session writes to it. That keeps the clinical logic testable and reusable on any device.

## Adding a new body-part module

1. Create `Assets/SurgiFlow/<Module>/` with an asmdef that references `SurgiFlow.Core`.
2. Write the twin as plain C# (state, `Tick(dt, inputs)`, events, `Save()` to CSV/JSON) plus EditMode tests.
3. Put every anatomical value in a data class with its source; tag unverified values `// CLINICIAN-REVIEW` and
   add them to `Project Info/review-queue.md`.
4. Render anatomy with `SurgiFlow/TissueRealistic`. Add new tissue ids at the END of the tables in the shader
   (keep 0-7 stable), for example 8 cartilage, 9 muscle, 10 tendon.
5. Fill a `ProcedureBriefing` (situation, end goal, steps with "why it matters for the patient", success
   criteria) and map the twin's end state to an `OutcomeReport`; reuse `ProcedureScreens` for both screens.
6. Build the HUD from `HudKit` widgets and keep only context-relevant controls in the key bar.

## Path from this prototype to AR

| Today (desktop prototype) | AR app |
|---|---|
| `Tracker` simulates pose, error, latency | AR Foundation anchor / image or object tracking supplies the pose; keep the same registration-error gate and dimming |
| Procedural meshes from population statistics | Patient CT/CBCT segmentation meshes, same tissue-id contract |
| IMGUI HUD (`HudKit`) | UI Toolkit or world-space canvases; modules already only describe content |
| Keyboard input | XR Interaction Toolkit actions mapped to the same twin calls (`Move`, `RecordWl`, `NextStage`, ...) |

## Academic use

- Every session is reproducible from its seed (`fixedSeed`) and is logged at 10 Hz to CSV, plus a JSON
  summary and a plain-text outcome report (`Application.persistentDataPath/SurgiFlow`).
- Debrief metrics: score, cleanliness, working-length error, peak file load, files used, time and errors.
- All clinical rules, thresholds and wording are listed in `Project Info/review-queue.md` for clinician validation.
- See `Literature & Research/research/realism-and-academic-rigour-methods.md` for validity frameworks (face, content, construct)
  and how to move from tuning values to evidence-based ones.
