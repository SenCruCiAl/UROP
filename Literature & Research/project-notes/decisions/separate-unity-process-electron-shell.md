# Separate Unity process + Electron shell

*2026-11-18, status: active*

**Decision (ADR-1, ADR-4):** the React+TS workstation UI runs in an Electron shell; the Unity simulation runs as a
separate player process (`SurgiFlowSim.exe`) launched by the shell and controlled over local authenticated IPC.

Why separate process: a sim crash or GPU reset must not kill the session record or recovery screen; the shell enforces
heartbeat/kill rules; Unity and content update independently. In-process Unity (`UnityPlayer.dll`) rejected for v1;
child-window embedding (`-parentHWND`) is optional later polish using the same IPC.

Why Electron over Tauri: Node already installed, reuses the `Code/app-core` Node services directly, matches the preload
bridge design. Services stay framework-free so Tauri could adopt them as a sidecar later.

See [ipc-protocol](../architecture/ipc-protocol.md), [window-surgiflow-bridge](../architecture/window-surgiflow-bridge.md), [system-overview](../architecture/system-overview.md).
