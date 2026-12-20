# SurgiFlow: Digital Surgical Twins for training

**Realistic surgical simulations with step-by-step guidance, and the desktop app that delivers them.** A UROP project (UR2627CI100).

SurgiFlow builds **Digital Surgical Twins**: a live virtual copy of the anatomy, the instruments and the state of a
procedure, updated in real time from what the operator does. Simulations are modelled in **Blender**, run in **Unity**,
and reach the user through a desktop app that installs, launches and records them.

> **Training research only.** All simulations are drafts and have not been clinically reviewed. Scores describe what
> happened in the simulator and never establish clinical competence. Values without a cited source are listed in the
> [review queue](Project%20Info/review-queue.md).

## Simulations

Six procedures, all version **0.2.0**. Numbered steps are on the left; a labelled tool tray and "How to use" are on the right.
Each step names the tool and where it goes. There is also mistake
feedback, part names that can be switched on or off, and layers that can be hidden to see inside.

| Simulation | Package | Steps |
|---|---|---|
| Peripheral IV cannulation (forearm) | [`vasc.iv-cannulation-forearm`](Simulations/packages/vasc.iv-cannulation-forearm/) | 5 |
| Laceration suturing | [`skin.laceration-suturing`](Simulations/packages/skin.laceration-suturing/) | 10 |
| Lumbar puncture at L3-L4 | [`neuro.lumbar-puncture`](Simulations/packages/neuro.lumbar-puncture/) | 5 |
| Laparoscopic cholecystectomy | [`gi.lap-cholecystectomy`](Simulations/packages/gi.lap-cholecystectomy/) | 8 |
| Root canal treatment, lower first molar | [`endo.mandibular-molar-rct`](Simulations/packages/endo.mandibular-molar-rct/) | 7 |
| Root canal access, upper incisor | [`endo.root-canal-access`](Simulations/packages/endo.root-canal-access/) | 4 |

### Running in Unity

| IV cannulation | Suturing |
|---|---|
| ![IV cannulation running](Project%20Info/images/sim-iv.png) | ![Suturing running](Project%20Info/images/sim-suturing.png) |
| **Lumbar puncture** | **Laparoscopic cholecystectomy** |
| ![Lumbar puncture running](Project%20Info/images/sim-lumbar-puncture.png) | ![Laparoscopic cholecystectomy running](Project%20Info/images/sim-lap-chole.png) |
| **Molar root canal** | **Incisor root canal** |
| ![Molar root canal running](Project%20Info/images/sim-molar.png) | ![Incisor root canal running](Project%20Info/images/sim-incisor.png) |

### Blender models

| IV cannulation | Suturing | Lumbar puncture (section) |
|---|---|---|
| ![IV model](Project%20Info/images/assets/iv_cannulation_overview.png) | ![Suturing model](Project%20Info/images/assets/suturing_overview.png) | ![Lumbar spine section](Project%20Info/images/assets/lumbar_puncture_section.png) |
| **Cholecystectomy field** | **Lower molar** | **Upper incisor** |
| ![Operative field](Project%20Info/images/assets/lap_chole_operative_field.png) | ![Molar model](Project%20Info/images/assets/molar_rct_overview.png) | ![Incisor model](Project%20Info/images/assets/endo_root_canal_overview.png) |

## The app

Sign in, pick a simulation, install it, and start. The app verifies each package's signature, checks that the computer
is ready, launches the Unity simulation in its own window, and records the session, including after a crash.

| Dashboard | Simulation library |
|---|---|
| ![Dashboard](Project%20Info/images/app-dashboard.png) | ![Library](Project%20Info/images/app-library.png) |
| **Simulation details** | **Readiness check** |
| ![Details](Project%20Info/images/app-simulation-details.png) | ![Readiness](Project%20Info/images/app-readiness.png) |

**How a simulation reaches the user:** Blender model → checked and packaged → signed by the backend → downloaded and
verified by the app → run by Unity.

## Repository structure

```
├── Code/                       The SurgiFlow app
│   ├── app-core/               Desktop app (Electron): installs, verifies and launches simulations
│   ├── frontend/               User interface (React, TypeScript)
│   ├── backend/                API and background worker (FastAPI, Celery)
│   ├── database/               PostgreSQL schema migrations (Alembic)
│   ├── contracts/              Shared rules: API, package format, app-to-Unity messages, design tokens
│   ├── tools/                  End-to-end test, package publishing, catalogue generator
│   └── SurgiFlow Desktop App.cmd, SurgiFlow Web App.cmd      Windows launchers
├── Simulations/
│   ├── packages/               The six finished simulations (model, procedure, sources, manifest)
│   ├── pipeline/               Blender models and build scripts, exporter, packager, tests
│   └── unity/SurgiFlowDST/     Unity project that runs the simulations
├── Literature & Research/
│   ├── literature-review/      Literature review (UR2627CI100)
│   ├── research/               Surgical digital twin survey, architecture, realism and validation methods
│   ├── research-data/          Root canal anatomy dataset with sources
│   ├── project-notes/          Notes on how the system works and why
│   ├── architecture/           Design documents, security review, wireframes
│   └── reports/                Application plan and status report
├── Project Info/
│   ├── SETUP.md                Step-by-step Windows setup
│   ├── review-queue.md         Clinical values and visuals waiting for review
│   └── images/                 Screenshots and model previews
├── README.md
└── STATUS.md                   Current state and next steps
```

## Run it

Full Windows instructions: **[SETUP.md](Project%20Info/SETUP.md)**. Models and textures are stored in Git LFS, so run
`git lfs install` once before cloning. After setup, double-click `Code/SurgiFlow Desktop App.cmd`.

| Tests | Command (from the repo root) |
|---|---|
| Simulation packages | `python -m pytest Simulations/pipeline` |
| Frontend | `cd Code/frontend && npx vitest run` |
| Desktop app | `cd Code/app-core && npm test` |
| Backend | `cd Code/backend && .venv/Scripts/python -m pytest` |
| Whole app | `node Code/tools/e2e/run-e2e.mjs` ([needs the backend running](Code/tools/e2e/README.md)) |
| Unity | Window → General → Test Runner, in `Simulations/unity/SurgiFlowDST` |

## Built with

Blender 5.2 · Unity 6000.6 (URP, C#) · Electron · React and TypeScript · FastAPI · PostgreSQL · Redis · Docker

## Research

Start with the [literature review](Literature%20&%20Research/literature-review/UR2627CI100_Literature_Review.docx), the
[survey of surgical digital twins](Literature%20&%20Research/research/surgical-dst-landscape.md) and the guide to
[realism and academic rigour](Literature%20&%20Research/research/realism-and-academic-rigour-methods.md).
