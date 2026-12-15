# SurgiFlow — UROP Project

**Digital Surgical Twins (DSTs) with adaptive AR guidance, and a desktop platform to deliver them**

## About
SurgiFlow builds **Digital Surgical Twins**: a live virtual copy of the patient's anatomy, the instruments and the
state of the procedure, updated in real time from the operator's actions. An **Augmented Reality (AR)** layer adds
guidance that is anchored to the anatomy and adapts to what the operator is doing, following Azuma's three properties
of AR (real + virtual, interactive in real time, registered in 3D).

The project has two parts:

1. **SurgiFlow DST in Unity** (C#): the 3D root canal trainer with a digital twin and AR layer.
2. **SurgiFlow app** (Electron + React + FastAPI): the platform that catalogues, installs, launches and records
   Unity simulations.

Simulation scores are for training only and never establish clinical competence. Clinical values without a cited
source are marked unverified and listed in [`docs/review-queue.md`](docs/review-queue.md) for clinician review.

## 1. SurgiFlow DST in Unity (C#)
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

### Simulations (draft content)
Six procedures built headless in Blender (`app/pipeline/blender/assets/`), packaged and signed (`content/<id>/`), and
run by one data-driven Unity runtime: steps, instruments, interaction zones, error events and metrics come from each
package's `procedure.json`. All geometry is illustrative and not yet clinically reviewed.

| Simulation | Package | Steps |
|---|---|---|
| Root canal access, single-canal incisor | `endo.root-canal-access` | 4 |
| Root canal treatment, mandibular first molar (3 canals) | `endo.mandibular-molar-rct` | 7 |
| Laparoscopic cholecystectomy (critical view of safety) | `gi.lap-cholecystectomy` | 8 |
| Lumbar puncture at L3-L4 | `neuro.lumbar-puncture` | 5 |
| Laceration suturing | `skin.laceration-suturing` | 10 |
| Peripheral IV cannulation (forearm) | `vasc.iv-cannulation-forearm` | 5 |

| Molar root canal | Laparoscopic cholecystectomy | Lumbar puncture |
|---|---|---|
| ![Molar](docs/images/assets/molar_rct_overview.png) | ![Lap chole](docs/images/assets/lap_chole_overview.png) | ![LP](docs/images/assets/lumbar_puncture_overview.png) |
| **Suturing** | **IV cannulation** | **Incisor root canal** |
| ![Suturing](docs/images/assets/suturing_overview.png) | ![IV](docs/images/assets/iv_cannulation_overview.png) | ![Incisor](docs/images/assets/endo_root_canal_overview.png) |

| Suturing in the runtime | IV cannulation in the runtime |
|---|---|
| ![Suturing runtime](docs/images/demo-suturing-runtime.png) | ![IV runtime](docs/images/demo-iv-runtime.png) |
| **Lumbar puncture** | **Laparoscopic cholecystectomy** |
| ![LP runtime](docs/images/demo-lumbar-puncture-runtime.png) | ![Lap chole runtime](docs/images/demo-lap-chole-runtime.png) |

**Guidance in the runtime:** picked tool glows yellow, a green beacon marks the step target, arrows label the target
and tool tip, ✓/✗ feedback with a mistakes counter, anatomy labels and hideable layers.

| Step guidance and Tools panel | Target and tool-tip arrows |
|---|---|
| ![Guidance](docs/images/demo-runtime-guidance.png) | ![Arrows](docs/images/demo-runtime-arrows.png) |
| **Anatomy labels** | **Molar root canal running** |
| ![Labels](docs/images/demo-runtime-labels.png) | ![Molar runtime](docs/images/demo-molar-runtime.png) |

## 2. SurgiFlow app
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

| Library | Readiness checks | Session result |
|---|---|---|
| ![Library](docs/images/e2e/03-complete-library.png) | ![Readiness](docs/images/e2e/06-complete-readiness.png) | ![Result](docs/images/e2e/08-complete-result.png) |

### Run it locally
Step-by-step Windows setup (Docker backend, publish the six simulations, build the Unity player, run the
desktop app): **[`SETUP.md`](SETUP.md)**.

### Deployment
| Part | Where | How |
|---|---|---|
| Desktop app | Windows installer | `cd app/desktop && npm install && npm run dist` (bundles web UI + Unity player; see [`app/desktop/README.md`](app/desktop/README.md)) |
| Backend | Render | [`render.yaml`](render.yaml) Blueprint: API + worker, PostgreSQL, Redis, disk |
| Web UI | Vercel | root `app/web`, [`vercel.json`](app/web/vercel.json); set `VITE_API_BASE_URL` |

The desktop app needs a reachable backend to sign in and download simulations; with the backend hosted, users
only need the installer and an account.

## Reports
- [`docs/reports/UR2627CI100_Initial_Application_Plan.docx`](docs/reports/UR2627CI100_Initial_Application_Plan.docx): app and simulation plan
- [`docs/reports/UR2627CI100_Application_Status.docx`](docs/reports/UR2627CI100_Application_Status.docx): what is built, with screenshots and test results

## Research
| Note | Topic |
|---|---|
| [`surgical-dst-landscape.md`](docs/research/surgical-dst-landscape.md) | Survey of surgical digital twins across domains |
| [`cross-domain-architecture.md`](docs/research/cross-domain-architecture.md) | Domain-agnostic DST architecture (our synthesis) |
| [`plan-multi-domain-dst.md`](docs/research/plan-multi-domain-dst.md) | Multi-domain DST in Unity, dental first |
| [`claude-main-unity-ar-build-plan.md`](docs/research/claude-main-unity-ar-build-plan.md) | Build plan for the Unity AR root canal prototype |
| [`step2-prototype-review-checklist.md`](docs/research/step2-prototype-review-checklist.md) | Review checklist for the root canal prototype |
| [`realism-and-academic-rigour-methods.md`](docs/research/realism-and-academic-rigour-methods.md) | Realism, validity frameworks, licensed assets, regulatory framing |
| [`dst-platform-architecture.md`](docs/dst-platform-architecture.md) | Unity module layout and the path to AR |
| [`docs/app/10-simulation-realism-starting-guide.md`](docs/app/10-simulation-realism-starting-guide.md) | Starting guide for simulation realism |

Unverified clinical values are tracked in [`docs/review-queue.md`](docs/review-queue.md).

## Repository layout
```
unity/SurgiFlowDST/      SurgiFlow DST in Unity / C#
app/                     SurgiFlow app: contracts, web, desktop, backend, pipeline
tools/                   End-to-end run and local tooling
docs/                    App design docs, research notes, review queue, images
```
