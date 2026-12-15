# 01 Architecture decisions (ADR)

Status: proposed, 2026-11-18. Agrees with `Code/contracts/README.md` (IPC protocol 1, package manifest, REST `/api/v1`, `window.surgiflow` bridge). If this file and the contracts disagree, the contracts win; fix this file.

Legend: "VERIFY WITH UNITY/LEGAL" = not settled by a primary source; do not rely on it.

---

## ADR-1 Distribution architecture

### Options

| # | Option | How it works | Fit for desktop medical sim | Verdict |
|---|---|---|---|---|
| A | Separate Unity player process launched by the main app | Shell spawns `SurgiFlowSim.exe`, talks over local authenticated IPC | Crash isolation; shell survives a sim crash; Unity updated independently; shell can kill/restart | **Selected** |
| B | Unity integrated into a native shell (Unity Runtime Library, in-process: load `UnityPlayer.dll`, call `UnityMain2`) | Same process as host | One crash kills the whole app incl. session recovery UI; native C++/Win32 host needed (not Electron/Tauri friendly) | Rejected for v1 |
| C | Unity embedded as a child window (`-parentHWND <hwnd>` or `-parentHWND delayed` + Win32 `SetParent`) | Separate process, drawn inside the shell window | Works on Windows (documented in the Unity 6.6 manual, "Integrate Unity into Windows applications"). Caveats: input focus routing, resize gating via `GWLP_USERDATA` bits, DPI/multi-monitor, GPU swap-chain z-order over WebView2/Chromium surfaces, HWND is Windows-only | Optional later polish on top of A; not a v1 dependency |
| D | Unity mobile builds / Unity as a Library (Android, iOS) | UaaL embeds Unity in a native mobile app | Right for tablet/mobile AR later. Not desktop | Later, reduced scope |
| E | Browser / WebGL | Unity WebGL build in the web UI | No local GPU/haptics access, memory cap, no reliable low-latency device input, no local-only guarantee | Previews/anatomy viewer only; never a graded session |

Sources:
- Windows embedding ("Unity as a Library" on Windows is documented as: external build + `-parentHWND`, or in-process `UnityPlayer.dll` + `UnityMain2`): https://docs.unity.com/en-us/engine/current/manual/platform-specific/windows/unityasa-library (page shows Unity 6.6 / 6000.6 as "current" on 2026-11-18). Forum note on input going to the host when embedded: https://discussions.unity.com/t/how-to-send-keyboard-and-mouse-input-to-an-embedded-unity-player-launched-with-parenthwnd/169224 (old thread, community, unverified for Unity 6).
- Correction to the brief's assumption: "Unity as a Library is mobile-only" is not accurate for current Unity. A Windows page exists. We still choose A because of crash isolation, not because C/B are impossible.

### Decision

**Native-feeling desktop shell (React+TS UI) + separately packaged Unity player process (option A), controlled over local authenticated IPC.** Windows first. UaaL (D) for tablet/mobile later; WebGL (E) only for non-graded previews.

Why for medical simulation: (1) a sim crash or GPU driver reset must not lose the session record or the recovery screen; (2) the shell can enforce the heartbeat/kill rules in the contract; (3) Unity version and content can be updated without rebuilding the shell; (4) "open the sim in its own window" is acceptable for a first release, and option C can be added without protocol changes because the IPC is the same.

Consequences: two windows to manage (focus, alt-tab, monitor placement); fullscreen handoff is the shell's job; the Unity player must run fine standalone for debugging.

---

## ADR-2 Layers: runtime vs scripting vs platform SDKs vs integration

These get confused; keep them separate in design docs and in code review.

| Layer | What it is here | Examples | Redistributed to end user? |
|---|---|---|---|
| Unity runtime (player) | Compiled engine + your build: `UnityPlayer.dll`, `*_Data/`, Mono or IL2CPP | The `SurgiFlowSim.exe` build | Yes, inside our installer (licensing: ADR-3) |
| Scripting APIs | C# against UnityEngine / packages, plus asmdefs | `SurgiFlow.Core`, `SurgiFlow.Endo`, planned `SurgiFlow.Runtime` IPC client | Compiled into the player |
| Platform SDKs / native plugins | Vendor or OS libraries called from C# or C++ | glTFast (package), AR Foundation/ARKit/ARCore, Input System, haptics SDK DLLs, SOFA DLLs | Yes if linked; each has its own licence |
| App integration mechanisms | How the player and the shell talk or share a window | Contract IPC (TCP 127.0.0.1, NDJSON), `-sf-ipc-port`, env token, `-parentHWND`, UaaL | Shell + player code only |

Rule: clinical logic stays in plain C# (the twin) with no dependency on any row below "Scripting APIs". The IPC client is a thin adapter.

---

## ADR-3 Unity licensing and redistribution (checked 2026-11-18)

Primary pages fetched on 2026-11-18. Pricing and terms change; re-check before any commitment.

| Item | Finding | Source |
|---|---|---|
| Personal eligibility | "Individuals and small organizations with less than $200K USD of revenue and funds raised in the last 12 months" | https://unity.com/products/unity-personal |
| Personal scope | Plan comparison table lists Personal as "for gaming and entertainment applications only" | https://unity.com/products/compare-plans |
| Pro | Required above $200K revenue/funding; listed $210/month (from $2,310/yr) | https://unity.com/products/compare-plans |
| Enterprise | Required above $25M | https://unity.com/products/compare-plans |
| Industry | For apps "outside of games or entertainment"; required when total company finances exceed $1,000,000; Industry customers may not use Personal; at or below $1M may use Pro/Enterprise; listed US$4,950 per seat per year | https://unity.com/products/compare-plans , https://unity.com/products/unity-industry |
| Industry customer definition | Individual/entity licensing Unity "to develop projects for industrial (non-games, non-entertainment) use"; article says contact Sales for eligibility; last updated 2024-12-10 | https://support.unity.com/hc/en-us/articles/32263121729172-What-is-an-Industry-Customer |
| Runtime Fee | Cancelled 2024-09-12 for games customers; Unity states non-gaming Industry customers are not affected by that change | https://unity.com/blog/unity-is-canceling-the-runtime-fee |
| Runtime distribution (Industry page) | Page says commercial distribution of the Unity runtime needs explicit authorisation and a "Distribution License" fee "generally equivalent to 4.0% of the revenue from the product incorporating the runtime" | https://unity.com/products/unity-industry |
| Splash screen | Unity 6 Personal builds can disable "Show Splash Screen" (Unity support article); older Editors cannot | https://support.unity.com/hc/en-us/articles/212165803 |
| Conflicting figures | One Unity help page cites $100K client threshold for service providers; plans page says $200K | search result, unverified |

### Reading for SurgiFlow (not legal advice)

| Question | Working answer |
|---|---|
| Can the current Personal licence be used for a UROP prototype? | Likely yes for non-commercial research under thresholds, but the plan table says Personal is games/entertainment only. **VERIFY WITH UNITY/LEGAL** (university may have an agreement) |
| Can a distributed medical training product ship on Personal? | Treat as **no**. A medical training app is non-game, so Industry (or a Sales-confirmed alternative) is the likely requirement. **VERIFY WITH UNITY/LEGAL** |
| Is the 4% "Distribution License" real and applicable? | Stated on the Industry page; it contradicts the Runtime Fee cancellation story. Ask Sales in writing. **VERIFY WITH UNITY/LEGAL** |
| Does the university/UROP affiliation change anything? | Unknown. Ask the university IP/legal office and Unity education licensing. **VERIFY WITH UNITY/LEGAL** |

Decision: develop on Personal for internal prototyping only; no external distribution of the player until a written licence answer exists. Keep the shell and backend Unity-independent so a Unity licence problem cannot block them. Also confirm third-party licences (SOFA LGPL, haptics SDKs) in the same review (doc 02).

---

## ADR-4 Shell: Electron vs Tauri

| Criterion | Electron | Tauri 2 |
|---|---|---|
| Toolchain on this machine | Node already present; no new language | Needs Rust + MSVC build tools (Rust not installed) |
| Reuse of existing `Code/app-core` Node local-services (launcher, IPC server, cache, recovery) | Direct: runs in main process or child | Must run as a sidecar Node process (extra bundling) or be rewritten in Rust |
| Web engine | Bundled Chromium: identical rendering everywhere, predictable | OS WebView2 on Windows: smaller, but depends on installed runtime |
| Installer size | Large (order of 100 MB; sources disagree) | Small (order of MB to tens of MB) |
| Security model | Strong if configured: contextIsolation, no nodeIntegration, sandbox, CSP; defaults need hardening | Capability-based allow-list by default |
| Updates | electron-updater / Squirrel patterns, mature | Built-in updater plugin with signature check |
| Tablet/mobile later | No | Tauri 2 targets mobile, but our mobile path is UaaL + web, so little benefit |

Size/benchmark figures are from blog comparisons (e.g. https://blog.openreplay.com/comparing-electron-tauri-desktop-applications/), indicative only. Tauri sidecar and updater specifics were not verified here; check https://v2.tauri.app before relying on them.

**Decision: Electron for v1** (zero new toolchain, reuses Node services, matches the `window.surgiflow` preload design in the contract). Keep `Code/app-core` services framework-free (plain Node modules behind a small interface) so a Tauri shell can adopt them as a sidecar later. Revisit if installer size or attack surface becomes a procurement issue.

---

## ADR-5 Operational design

### 5.1 Secure IPC (summary of contract section 1)

| Aspect | Rule |
|---|---|
| Transport | TCP 127.0.0.1, ephemeral port, NDJSON, max 1 MiB/line |
| Auth | 32 random bytes hex in env `SURGIFLOW_IPC_TOKEN`, per launch; first frame must be `hello`; constant-time compare; 10 s deadline; otherwise close and kill |
| Never | Token on command line or in logs; listening on non-loopback; accepting a second connection |
| Residual risk | Another local process running as the same user could read the child's environment; acceptable for desktop v1. Named pipes with ACLs are a possible later hardening. Not in contract; propose via contract change first |
| Validation | Shell validates every Unity frame against a schema; unknown `type` is dropped and logged |

### 5.2 Crash detection and recovery (contract "Crash rules")

| Signal | Action |
|---|---|
| Process exit without `ended` | Session `interrupted`; keep last `checkpoint` |
| No `heartbeat` for 5 s | Treat as hung; kill; same as above |
| Shell crash | On next start, find sessions `in_progress` in local journal; mark `interrupted`; offer resume/end |
| User choice | "Resume from last checkpoint" relaunches with `resumeFrom`; "End session" posts `/sessions/{id}/end` with `interrupted` (never `completed`) |

### 5.3 Offline

| Capability | Offline behaviour |
|---|---|
| Installed, signature-verified packages | Launchable |
| Session events and end record | Written to a local append-only journal, uploaded later (`POST /sessions/{id}/events` is idempotent by `seq`) |
| Login | Cached refresh token allows limited offline start; length of offline grace is a policy decision for the clinician/admin owner (open question) |
| Catalogue, history | Last-synced copy, labelled with sync time; never shows fabricated data |

### 5.4 Asset download, cache, integrity, incremental update

Follow contract section 2: content-addressed `<cache>/objects/<sha256>`, installed trees under `<cache>/packages/<id>/<version>/`; Ed25519 signature on manifest verified by shell with bundled public key; Unity re-checks hashes; HTTP Range for resume; update = fetch only missing sha256 objects. Keep previous version installed until the new one verifies (rollback). Garbage-collect unreferenced objects only after user confirmation.

### 5.5 App updates

| Part | Mechanism |
|---|---|
| Shell | Signed installer + auto-updater; never update during an active session (bridge `app.checkForUpdate()`; apply on exit) |
| Unity player | Shipped as a versioned runtime directory; `runtime.status()` reports it; each package declares `minRuntime` in its manifest; the shell and Unity refuse a package needing a newer runtime |
| Content | Package manager above; independent of app updates |

### 5.6 Runtime dependencies (to be confirmed by a clean-VM install test)

| Dependency | Note |
|---|---|
| Microsoft VC++ redistributable | Bundle/check in installer; exact need depends on build (unverified) |
| GPU driver | Readiness check reports GPU name and driver age; warn, do not hard-fail unless sim requires it |
| WebView2 | Only if Tauri is chosen |
| .NET / Python | Not required on end-user machine; backend and pipeline run server-side or on authoring machines |
| Haptics device driver | Vendor driver; readiness check lists device presence |
| Disk, RAM | Declared per simulation (details API `hardware`) and checked by readiness |

---

## ADR-6 Subsystem separation

Each subsystem sits behind an interface so it can be swapped (e.g. PhysX collision now, SOFA soft tissue later) without touching procedure logic. Procedure logic reads and writes through the twin only (existing rule in `Literature & Research/architecture/dst-platform-architecture.md`).

| Subsystem | Owns | Rate | Thread | Talks to |
|---|---|---|---|---|
| Rendering | Meshes, shaders, camera, UI | 60-90 Hz (frame) | Main | Reads poses/deformation from twin and biomechanics |
| Rigid-body / collision | Instrument vs rigid anatomy contacts | Fixed step, e.g. 100-1000 Hz target (to be benchmarked) | Physics | Feeds contacts to biomechanics, haptics, procedure |
| Biomechanics (soft tissue) | Deformation, constraint solve | Own fixed step, typically 100-500 Hz, may lag render | Worker/native | Reads tool pose + contacts; outputs displaced mesh and contact forces |
| Haptics | Device loop, force rendering | About 1 kHz is the usual target for stable force feedback (CHAI3D/vendor docs; verify per device) | Dedicated real-time thread, never main | Reads tool state, writes force; uses a local proxy/force model fed by the slower solver |
| Procedure logic (twin) | Steps, rules, state machine | Event-driven; tick at 10-60 Hz | Main | Subscribes to events; emits `event`/`checkpoint` |
| Recording | Event log, checkpoints, replay data | Events as they occur; checkpoint at most every 5 s (contract); sampled streams 10 Hz (existing) | Background | Shell via IPC; local journal |

Data flow (rates differ; slow producers hand fast consumers a latest-state snapshot, never block):

```
 tool pose (device/mouse, ~1 kHz haptic / 60-90 Hz render)
   -> collision (fixed step) -> biomechanics (FEM/XPBD step) -> deformed mesh (to render, 60-90 Hz)
                                      |                 
                                      +-> contact force estimate -> haptics thread (1 kHz, local model, interpolates between solver steps)
   all -> procedure logic (events) -> recording -> IPC `event` / `checkpoint` -> shell -> backend
```

Boundary rules: no allocations or locks on the haptic thread; no Unity API calls off the main thread except via job/native plugin; shared state via double-buffered snapshots. Numbers above are targets to benchmark, not commitments (see doc 02 evaluation plan).

---

## Safety and claims rule (applies to every doc)

Simulation scores, metrics, and review screens describe performance in a simulator only. They must never be presented as establishing clinical competence, certification, or patient-safety fitness. Content shown as "validated" only when `validation.status = clinician-reviewed` with reviewer and date (contract).

## Open questions

1. Written Unity licence answer (ADR-3). 2. Offline grace period policy. 3. (Resolved: manifest has `minRuntime`.) 4. Does the first release need the embedded-window experience (option C)? 5. Haptics in v1 or later?
