# Shell to Unity IPC protocol (protocol 1)

*2026-11-18, status: active*

How the desktop shell talks to the Unity player.

- **Transport:** TCP on `127.0.0.1`, ephemeral port picked by the shell; newline-delimited JSON (NDJSON), UTF-8, max 1 MiB/line.
- **Launch:** shell starts Unity with `-sf-ipc-port <port>` and env `SURGIFLOW_IPC_TOKEN` (32 random bytes hex, per
  launch, never on the command line or in logs).
- **Handshake:** Unity's first frame must be `hello` with the token; constant-time compare; wrong/missing within 10 s
  -> close socket, kill process. Only one connection accepted.
- **Frames:** `{type, seq, ...}`. Unity -> shell: `hello`, `ready`, `heartbeat` (1 s), `state` (phase, elapsedMs),
  `event`, `checkpoint` (max every 5 s), `ended`, `error`. Shell -> Unity: `welcome` (sessionId, simulation, resumeFrom,
  settings), `pause`, `resume`, `terminate`, `ping`.
- **Crash rules:** exit without `ended` or no heartbeat for 5 s -> session `interrupted`; keep last checkpoint; offer
  "Resume from last checkpoint" (relaunch with `resumeFrom`) or "End session". Never mark interrupted as completed.

Residual risk: same-user processes could read the child env; named pipes with ACLs are a possible later hardening.

See [separate-unity-process-electron-shell](../decisions/separate-unity-process-electron-shell.md), BUG 004 elapsed time reset after recovery.

- 2026-11-18 security pass changed this contract: see security review 2026 11 18.
