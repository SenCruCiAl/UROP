# SurgiFlow — UROP Project

**Digital Surgical Twins (DSTs) with adaptive AR guidance, and a desktop platform to deliver them**

## About
SurgiFlow builds **Digital Surgical Twins**: a live virtual copy of the patient's anatomy, the instruments and the
state of the procedure, updated in real time from the operator's actions. An **Augmented Reality (AR)** layer adds
guidance that is anchored to the anatomy and adapts to what the operator is doing, following Azuma's three properties
of AR (real + virtual, interactive in real time, registered in 3D).

The project has three parts:

1. **Introductory root canal game** (Python): a 2D proof of concept.
2. **SurgiFlow DST in Unity** (C#): the 3D root canal trainer with a digital twin and AR layer.
3. **SurgiFlow app** (Electron + React + FastAPI): the platform that catalogues, installs, launches and records
   Unity simulations.

Simulation scores are for training only and never establish clinical competence. Clinical values without a cited
source are marked unverified and listed in [`docs/review-queue.md`](docs/review-queue.md) for clinician review.

## 1. Introductory root canal game (Python)
A simplified root canal procedure played with keyboard and mouse: access opening, working length (apex-locator
reading), cleaning & shaping, and filling. A live dashboard shows the inside of the tooth and AR-style prompts guide
the player. Tooth measurements come from published dental-anatomy data, so every game is a slightly different patient.

| Working length with AR guidance | Overlay drift demo (tracking lag + patient motion) |
|---|---|
| ![Working length](docs/images/intro_game_2_working_length.png) | ![Overlay drift](docs/images/intro_game_3_shaping_misregistered.png) |

```
cd intro-root-canal-game
pip install -r requirements.txt
python src/main.py
```
Or double-click `intro-root-canal-game/play_root_canal_game.bat`. Details: [`intro-root-canal-game/`](intro-root-canal-game/)

## 2. SurgiFlow DST in Unity (C#)
Project: `unity/SurgiFlowDST` (Unity **6000.6.4f1**, URP), scene `Assets/Scenes/EndoSim`.

- **Endo** (`Assets/SurgiFlow/Endo`): 3D tooth generated from the anatomy dataset, the procedure twin
  (access, working length, cleaning & shaping, filling), instrument rig, AR overlays with a tracking-error and
  patient-motion demo, HUD and case briefing.
- **Runtime** (`Assets/SurgiFlow/Runtime`): the seams the desktop app talks to: IPC client, signed package loader,
  subsystem interfaces and in-simulation UI.
- **Core** (`Assets/SurgiFlow/Core`): shared code used by the simulations.
- **Tests:** edit-mode tests for the twin logic, play-mode smoke tests for the scene.

**Open it:** Unity Hub → Add → Add project from disk → `unity/SurgiFlowDST`, open `EndoSim`, press **Play**
(**F1** shows the controls). If the scene is empty, run **SurgiFlow → Build Endo Scene**. More: [`unity/`](unity/)

## 3. SurgiFlow app
A desktop-first training platform. The Unity simulation runs as a separate player; the app handles everything around it.
It contains no medical or surgical algorithms.

| Folder | What it is |
|---|---|
| [`app/contracts/`](app/contracts/) | Single source of truth: shell ↔ Unity IPC protocol, package manifest schema, REST API shape, design tokens |
| [`app/web/`](app/web/) | React + TypeScript UI: simulation library, details, launch readiness, sessions, management workspace |
| [`app/desktop/`](app/desktop/) | Electron shell + Node services: Unity launcher (localhost IPC, token handshake, heartbeat, crash recovery), signed package cache and resumable downloader, offline session outbox, readiness checks |
| [`app/backend/`](app/backend/) | FastAPI + PostgreSQL + Redis + Celery: users and roles, simulation catalogue and versions, Ed25519-signed manifests, content downloads, session records, audit log, usage counts |
| [`app/pipeline/`](app/pipeline/) | Blender add-on (validate + export `.glb`) and packager / verifier / differ for simulation packages |
| [`tools/e2e/`](tools/e2e/) | End-to-end run of the real shell + web UI against the real Docker backend (simulation runtime is a stand-in) |

Design and architecture docs (architecture decisions, biomechanics engine evaluation, wireframes, navigation flows,
design system, Blender-to-runtime pipeline, security review, simulation realism guide): [`docs/app/`](docs/app/)

## Research
- [`docs/research/`](docs/research/): surgical digital twins, AR guidance, realism and academic rigour for Unity AR simulations
- [`docs/dst-platform-architecture.md`](docs/dst-platform-architecture.md): Unity module layout

## Repository layout
```
intro-root-canal-game/   Introductory root canal game (Python)
unity/SurgiFlowDST/      SurgiFlow DST in Unity / C#
app/                     SurgiFlow app: contracts, web, desktop, backend, pipeline
tools/                   End-to-end run and local tooling
docs/                    App design docs, research notes, review queue, images
```
