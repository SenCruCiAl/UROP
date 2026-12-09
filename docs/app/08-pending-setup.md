# 08 Pending setup (needs the user's permission or a download)

Status: 2026-11-18. Nothing here has been run. Each item needs explicit approval first (project rule: ask before installing software). Commands are best-known and must be checked against each project's own README at install time. Run from the repo root `C:\Users\<user>\Desktop\Projects\UROP`.

| # | Item | Why | Command / action | Needs | Risk / note |
|---|---|---|---|---|---|
| 1 | Web UI dependencies | React+TS workstation UI | `cd app\web` then `npm install` | Node.js, network | Downloads npm packages; review `package.json` first; commit lockfile |
| 2 | Desktop shell dependencies | Electron + local services | `cd app\desktop` then `npm install` | Node.js, network | Electron downloads a Chromium binary (large). Local services themselves are dependency-free |
| 3 | Backend dependencies | FastAPI, Celery, DB drivers | `cd app\backend` then `python -m venv .venv`, `.venv\Scripts\activate`, `pip install -r requirements.txt` | Python 3.x (version per backend README, unverified), network | Use a venv; do not install globally |
| 4 | Docker images | PostgreSQL and Redis for the backend | `docker pull postgres` and `docker pull redis` (pin exact tags in compose, e.g. `postgres:16`, `redis:7`; versions to confirm) | Docker Desktop (itself a download; WSL2/Hyper-V on Windows 11 Home uses WSL2) | Alternative without Docker: native installs or a hosted dev DB |
| 5 | Shell choice toolchain | Electron is the default (item 2). Tauri alternative | Tauri only if chosen: install Rust via rustup (`winget install Rustlang.Rustup`), MSVC Build Tools, WebView2 runtime, then `cargo install tauri-cli` | Admin rights likely | Not needed for the Electron decision |
| 6 | Blender | Authoring and export of `.glb` | Download from https://www.blender.org/download/ or `winget install BlenderFoundation.Blender` | Install permission | Pin the version used in manifests (`source.toolVersion`) |
| 7 | Unity packages (in the Unity project) | Runtime content loading, AR, input | Package Manager > Add by name: `com.unity.cloud.gltfast`; `com.unity.xr.arfoundation`; `com.unity.inputsystem`. Add to `Packages/manifest.json` only with approval | Open Unity project, network | Package ids to verify in Package Manager; AR Foundation only needed for the tablet/mobile phase; Input System switch changes input backend (restart, code review needed) |
| 8 | UI Toolkit | In-sim UI | Built in to Unity 6 (no download) | n/a | World-space needs 6.2+ (doc 03) |
| 9 | SOFA and SofaUnity | Soft-tissue evaluation (doc 02) | Download SOFA release from https://www.sofa-framework.org/download/ ; SofaUnity from https://github.com/InfinyTech3D/SofaUnity (Asset Store EULA; Windows only per README) | Download, licence review | Evaluate in a scratch project, not in `unity/SurgiFlowDST`. LGPL obligations if shipped |
| 10 | iMSTK | Alternative evaluation | Unity Asset Store "iMSTK" or source build from https://github.com/Kitware/iMSTK | Download, build tools (CMake, MSVC) | Asset lacks OpenHaptics; source build is heavy |
| 11 | Haptics SDKs | Haptics phase only | CHAI3D (https://github.com/chai3d/chai3d); OpenHaptics (3D Systems); Force Dimension SDK (vendor) | Hardware + vendor agreements | Do not install until a device is available; licences differ |
| 12 | FEBio | Offline reference | https://febio.org | Download | Licence to confirm for FEBio Studio |
| 13 | Code-signing certificate | Windows installer and shell exe trust | Buy an OV/EV code-signing certificate from a CA; configure in electron-builder | Money, identity checks | Needed before any external distribution; keep private key off the repo |
| 14 | Backend signing key | Sign package manifests | Generate an Ed25519 key pair on the backend host; put only the public key in the shell | Approval | Never commit the private key; plan rotation |
| 15 | Unity licence review | Redistribution and non-game use | Contact Unity Sales and university legal (doc 01 ADR-3) | Time, written answer | **Blocks any external release**. Current plan uses Unity Personal (no subscription) |
| 16 | VC++ redistributable and driver checks | Clean-machine install test | Test installer on a clean Windows VM | A VM image | Determines what the installer must bundle |
| 17 | Fonts | Inter and JetBrains Mono | Download from official sources; check OFL licence; bundle in `app/web` | Approval | Fallback chain exists |
| 18 | Khronos glTF-Validator | Package verification | https://github.com/KhronosGroup/glTF-Validator (npm `gltf-validator`) | Approval | Optional |

## Suggested order

1. Items 1-3 (pure JS/Python deps) to get web, shell and API running with mocks.
2. Item 4 only when the backend needs a real DB.
3. Item 15 in parallel now (long lead time).
4. Item 6 and 7 when the first real `.glb` is authored.
5. Items 9-12 only for the biomechanics spike (doc 02).
6. Items 13-14 before any external demo.

## Not to do without asking

Deleting or overwriting files, any `git push` or GitHub action, installing outside Claude Code plugins, upgrading the Unity Editor version, changing `ProjectSettings` or `Packages/manifest.json`.
