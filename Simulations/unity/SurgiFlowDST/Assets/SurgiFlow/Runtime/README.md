# SurgiFlow.Runtime

Unity side of the desktop shell <-> player contract in `Code/contracts/README.md` (sections 1 and 2).
No simulation algorithms live here; this is plumbing, seams and the session UI.

| Folder | What |
|---|---|
| `Ipc/` | `RuntimeArgs` (`-sf-ipc-port`, token from env `SURGIFLOW_IPC_TOKEN`, standalone when absent), `NdjsonFraming` (1 MiB lines), `IpcClient` (loopback TCP, read/write threads, main-thread `Pump`), `IpcMessages` + `Json` (hand-written writer; `data`/`state`/`summary` embedded as raw JSON) |
| `SessionHost.cs` | hello -> welcome -> verify + load package -> ready; pause/resume/terminate/ping; heartbeat 1 s (unscaled, also while paused); checkpoint <= every 5 s (`SessionCheckpoint`: `{elapsedMs, module}`, so recovery continues the clock; unwrapped legacy state = module state, elapsed 0); on disconnect pauses and shows the connection-lost banner; quits on terminate |
| `Content/` | `PackageManifest`, `PackageVerifier` (SHA-256 + size of every listed file, rejects unlisted files and unsafe paths, minRuntime), `PackageLoader` -> `GltfContentLoader` / `AssetBundleContentLoader` |
| `Subsystems/` | `IProcedureModule`, `IRigidInteraction`, `IBiomechanicsSolver`, `IHapticDevice`, `ISessionRecorder` + null implementations; `SimulationComposition` wires them |
| `Procedure/` | `ProcedureDefinition` (strict parse of a package's `procedure.json`), `StepEngine` (plain C# step engine: steps, errors, generic metrics, checkpoint, summary; no score), `DataDrivenProcedureModule` (`IProcedureModule` used when the package has `procedure.json`; Steps/Help/Anatomy panels), `InteractionZone` (trigger built from a named glTF node, emits data-configured events) |
| `AR/` | `ArPlacement` (own asmdef; `SURGIFLOW_ARFOUNDATION` when AR Foundation is installed): plane tap-to-place, pinch scale, 1:1 true-scale lock, depth occlusion when supported |
| `UI/` | `SimulationShell.uxml/.uss`, `SimulationShellController`, generated `tokens.uss` |
| `Tests/` | EditMode tests (`SurgiFlow.Runtime.Tests`) |

## glTF

`.glb` loading uses glTFast (`com.unity.cloud.gltfast`, listed in `Packages/manifest.json`). The asmdef defines
`SURGIFLOW_GLTFAST` only when that package is present, so the project still compiles without it
(`GltfContentLoader` then throws `NotSupportedException`).

## UI

- **UI Toolkit** for the screen-space session shell (this folder). **uGUI is kept for world-space / AR labels**
  attached to anatomy and instruments.
- Zones: context bar (Anatomy / How to use), steps on the left, transparent viewport (camera renders behind it, centred
  between the panels through `Camera.rect`), tool tray, one panel at a time on the right, session bar (hint, elapsed,
  Pause, End). Content comes from the procedure module. End always asks for confirmation; Esc toggles pause.
- Tools are invisible in the scene and touch nothing until picked from the tray (`DesktopRigidInteraction`). One is out
  at a time. Setting a tool down near the target lines it up, so that pushing it in (W) leads to the target. Only an
  instrument the step lists can complete it.
- Names sit in boxes at the edges of the viewport with a line to the part; only parts in view are named.
- Font: Comic Sans MS, taken from Windows at run time because its licence does not allow shipping it; without it the
  default font is used.
- Theme: `tokens.uss` is generated, do not edit it. Regenerate after changing `Code/contracts/tokens.json`:
  `python Code/contracts/gen_uss.py`
- Scene setup: a GameObject with `UIDocument` (Source Asset = `SimulationShell.uxml`, a PanelSettings asset with a
  theme) + `SimulationShellController`, and a GameObject with `SessionHost` + `SimulationComposition` that references it.

## Known limits

- Verification hashes each file through a handle that stays open (shared read, no writers/rename) until the loader
  returns, and rejects junctions/symlinks. Unity's own file open must allow shared read (it does for reads; confirm in
  the Editor). glTF files that reference external URIs (`../x`, `http://`) are not yet refused (needs glTFast).
- Release players (not Editor, not Development Build) quit when launched without the shell instead of running standalone.
- Elapsed time after crash recovery resumes from the last checkpoint, so up to 5 s may be lost.
