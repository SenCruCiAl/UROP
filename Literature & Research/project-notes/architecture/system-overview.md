# System overview

*2026-11-18, status: active*

| Part | Path | Role |
|---|---|---|
| Contracts | `Code/contracts/` | Single source of truth: IPC, manifest schema, REST API, bridge, tokens. Change here first |
| Web UI | `Code/frontend/` | React + TS workstation UI (mock API + mock bridge in a plain browser) |
| Desktop | `Code/app-core/` | Electron shell + Node local services: IPC server, Unity launcher, crash recovery, package cache, downloader, offline sync |
| Backend | `Code/backend/` | FastAPI + PostgreSQL + Redis + Celery: identity, catalogue, sessions, audit, content |
| Pipeline | `Simulations/pipeline/` | Blender export add-on + packager / verifier / diff |
| Unity runtime | `Simulations/unity/SurgiFlowDST/Assets/SurgiFlow/Runtime/` | IPC client, SessionHost, PackageVerifier, subsystem interfaces, UI Toolkit shell |
| Prototype modules | `Assets/SurgiFlow/Core`, `Endo/` | Root-canal prototype; twin is plain C# and never depends on rendering/UI/input |

Flow: web UI -> [window-surgiflow-bridge](window-surgiflow-bridge.md) -> desktop services -> [ipc-protocol](ipc-protocol.md) -> Unity player.
Desktop services <-> [backend-api](backend-api.md). Content via [package-format-and-signing](package-format-and-signing.md).

See [separate-unity-process-electron-shell](../decisions/separate-unity-process-electron-shell.md), [subsystem-separation](subsystem-separation.md).
