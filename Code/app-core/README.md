# SurgiFlow desktop

Local application services (plain Node, zero runtime dependencies) plus a thin Electron shell that exposes
`window.surgiflow` to the `Code/frontend` UI. Contracts: `../contracts/README.md` sections 1, 2 and 4b.

```
src/
  ipc-server.mjs        127.0.0.1 TCP, NDJSON (1 MiB/line), hello+token handshake (timingSafeEqual, 10 s), seq tracking
  runtime-launcher.mjs  spawns Unity (-sf-ipc-port, token in env only), welcome, 5 s heartbeat watchdog (60 s until running),
                        crash -> {type:'crashed',hasCheckpoint}, atomic checkpoint file, resume, pause/resume/terminate
  package-cache.mjs     <cache>/objects/<sha256>, Ed25519 manifest signature, path rules, unlisted files,
                        incremental plan, atomic install (staging + rename), list/remove, offline verify
  downloader.mjs        install queue (concurrency limit), Range-resumable .part downloads, sha256 before objects/, cancel
  session-sync.mjs      append-only JSONL outbox per session, flush with exponential backoff, idempotent by seq
  readiness.mjs         runtime / package / minRuntime / disk / OS / memory / GPU checks (unknown = warn)
  updater.mjs           semver compare against backend latest; never installs
  services.mjs          composes all of the above into the exact bridge object (contract 4b)
  atomic.mjs            write-temp-then-rename helper
shell/
  main.mjs              Electron main: single-instance lock, sandboxed window, app:// protocol serving ../web/dist
                        with a strict CSP, network allowlist (app:// + backend API origin), IPC forwarding
  preload.cjs           contextBridge.exposeInMainWorld('surgiflow', ...) - nothing from Node leaks to the page
test/                   node:test suites + fixtures/fake-runtime.mjs (protocol-1 Unity stand-in)
```

## Run the tests

No install needed (Node 22+):

```
cd Code/app-core
node --test "test/*.test.mjs"      # or: npm test
```

`node --test test/` does not work on Node 24 (it treats the argument as a module path, not a directory), and the
default glob would also pick up `test/helpers.mjs` and the fake runtime fixture, hence the explicit pattern.

## Run the shell

Requires `npm install` (Electron is only a devDependency) and a built `Code/frontend/dist`. Then `npm start`.
Optional `<userData>/surgiflow.config.json`:

```json
{ "apiBaseUrl": "https://api.example/api/v1", "runtimePath": "C:/SurgiFlow/runtime/SurgiFlowDST.exe",
  "runtimeVersion": "0.9.0", "publicKeyFile": "C:/SurgiFlow/keys/package-signing.pub.pem",
  "settings": { "quality": "high", "locale": "en", "reducedMotion": false } }
```

Without a public key every package install is refused (fail closed). The default key path is
`shell/keys/package-signing.pub.pem` (not committed; ship the backend's key there).

## Build the Windows installer

```
cd Code/app-core
npm install
npm run dist          # -> release/SurgiFlow Setup <version>.exe
```

`npm run dist` builds `Code/frontend` into `Code/frontend/dist-desktop` against the backend in `config/surgiflow.defaults.json`,
then packages the shell with that UI and the Unity player (`Simulations/unity/SurgiFlowDST/Builds/Runtime`, build it first)
as resources. The installed app reads those defaults, so a user only needs the installer and an account.
Before building, set `apiBaseUrl` to the real URL of your hosted backend.
The installer is unsigned: Windows SmartScreen shows "More info > Run anyway".

## Why the shell is thin (Tauri option)

All behaviour lives in `src/` and is reached through `createServices(config).bridge`, whose shape *is* contract 4b.
`shell/main.mjs` only (1) creates the window and security policy and (2) maps `sf:<area>.<method>` IPC channels to
bridge methods and pushes `progress` / `session` events back. To move to Tauri, run `src/` as a Node sidecar that
speaks the same channel names over stdio and write a ~50-line JS bridge in the Tauri webview; nothing in `src/`
depends on Electron.

## Behaviour notes

- Token: 32 random bytes hex per launch, only in the child env `SURGIFLOW_IPC_TOKEN`; never argv, never logged.
- Crash = process exit without `ended`, or no heartbeat for 5 s while running, 60 s while starting (process is then killed). The session stays
  interrupted; `session.launch({resume:true})` relaunches with the saved checkpoint as `resumeFrom`;
  `session.terminate()` after a crash records the end as `interrupted`, never `completed`.
- A user/shell terminate where the runtime dies without `ended` is reported as `ended/aborted`.
- Every launch re-verifies the installed package hashes (`availableOffline`), so offline launches are safe.
- Outbox seq is assigned by the shell (persisted), because a resumed Unity process restarts its own frame seq.
