# `window.surgiflow` bridge

*2026-11-18, status: active*

Exposed by the Electron preload (context-isolated, no Node in the page). In a plain browser it is absent and the web UI
uses a clearly labelled mock (`?mockBridge=sim`, `&mockCrash=1`). All methods return Promises; `on*` return unsubscribe.

| Namespace | Methods |
|---|---|
| `app` | `version()`, `checkForUpdate()` |
| `runtime` | `status()` (Unity runtime installed/version) |
| `readiness` | `check(simulationId, version)` -> pass/warn/fail checks |
| `packages` | `list()`, `install(id, version)`, `cancel(jobId)`, `onProgress(cb)` |
| `session` | `launch({sessionId, simulationId, version, resume?})`, `pause`, `resume`, `terminate`, `onEvent(cb)` (state, ended, crashed, error) |

Gap: no method to hand the login token to desktop services (BUG 001 login token handoff).
See [ipc-protocol](ipc-protocol.md), [separate-unity-process-electron-shell](../decisions/separate-unity-process-electron-shell.md).
