# Digital Surgical Twins with Adaptive Augmented Reality Guidance: Initial Application and Simulation Plan for SurgiFlow

**Initial Planning** · Project ID: UR2627CI100 · Undergraduate Research Opportunities Programme (UROP)

| | |
|---|---|
| Submitted by | Sidhant Sinha, Aneek Sen |
| Faculty Supervisor | Kaviyaraj Ravichandran |
| Date | December 2026 |

## 1. Purpose of this Document

This document sets out the initial plan for SurgiFlow, the application that will deliver Digital Surgical Twins (DSTs) with adaptive Augmented Reality (AR) guidance to trainees. It describes what the application must do, how it is split into parts, who will use it, how it will be deployed, and which surgical simulations will be built first. It is a planning document: it records intended design decisions and scope, not results.

## 2. Problem and Objectives

Procedural skills are usually learned on patients, cadavers or expensive physical simulators. Screen-based simulators exist, but they are often single procedures, closed systems, and give feedback that is not tied to the anatomy in front of the trainee. A Digital Surgical Twin keeps a live virtual copy of the anatomy, the instruments and the state of the procedure, so guidance and feedback can be computed from what the trainee is actually doing.

The objectives of the application are:

- Deliver several interactive surgical simulations through one branded platform, so new procedures are added as content rather than as separate programs.
- Give step-by-step, anatomy-anchored guidance that adapts to the trainee's actions, following Azuma's definition of AR (real and virtual combined, interactive in real time, registered in 3D).
- Record every session with reproducible, descriptive metrics (time per step, error events, depth and overshoot) for instructors and for research.
- Keep clinical content honest: every anatomical value has a source or is flagged for clinician review, and scores are never presented as proof of clinical competence.
- Let trainees install the application without installing Unity, Blender or Python.

## 3. Intended Users and Roles

| Role | What they need from the application |
|---|---|
| Trainee | Browse simulations, install them, check the computer is ready, run sessions, see results and history. |
| Instructor | Follow trainees' sessions and outcomes, review metrics, assign simulations. |
| Content manager | Upload and version simulation packages, mark validation status (draft, reviewed, validated). |
| Organisation admin | Manage users and roles, view the audit log and usage across the organisation. |

## 4. Planned Architecture

The application is split into independent parts with a written contract between them, so each can be developed, tested and replaced on its own.

| Part | Technology | Responsibility |
|---|---|---|
| Content pipeline | Blender (developer tool only) | Model anatomy and instruments, validate and export them, and package each simulation with its procedure definition. |
| Simulation runtime | Unity (C#) | Run one simulation: rendering, rigid-body instrument interaction, the procedure step engine and the AR guidance layer. |
| Desktop application | Electron + Node.js | Launch and supervise the Unity runtime, download and verify signed packages, cache them for offline use, sync session records. |
| User interface | React + TypeScript | Library, simulation details, readiness checks, sessions, reports and the management workspace. Runs inside the desktop app and in a browser. |
| Backend | FastAPI, PostgreSQL, Redis, Celery | Accounts and roles, simulation catalogue and versions, package signing, downloads, session records, audit log. |

### 4.1 Design principles

- Rendering, rigid-body physics, tissue biomechanics, haptics and procedure logic are kept as separate subsystems. Unity physics is not treated as a tissue model.
- The procedure twin (state and rules) never depends on rendering, UI or input, so the clinical logic is testable and reusable on AR devices later.
- Simulations are data: each package carries a procedure definition (steps, instruments, interaction zones, errors, metrics) checked against a shared schema.
- Security by default: packages are signed (Ed25519) and verified before install, the desktop shell is sandboxed, and the Unity runtime talks to the shell only over an authenticated local connection.

### 4.2 Content delivery

The installer will stay small. Simulations will be downloadable signed packages stored in a content-addressed cache, downloaded in the background with resume support, checked for integrity on every launch, usable offline once authorised, and updated incrementally.

## 5. Planned Features

| Area | Planned features |
|---|---|
| Accounts | Login with short-lived access tokens and refresh tokens, role-based access, lockout after repeated failed logins. |
| Library | Search and filter simulations by region, category, training level, device and availability; show version and validation status. |
| Install and readiness | Download progress, cancel and resume; readiness checks for runtime version, disk, memory, GPU and operating system before launch. |
| Session | Launch, pause, resume and end; crash detection with checkpoint and recovery; a crashed session is never recorded as completed. |
| Guidance | Current step and instructions, highlighted target, tool and target markers, immediate correct/incorrect feedback, mistakes counter, anatomy labels and layer visibility. |
| Results | Per-session metrics and outcome, session history, instructor reports, usage counts. |
| Governance | Audit log of administrative actions, clinician review queue for unverified values, a draft disclaimer on all unreviewed content. |

## 6. Simulation Plan

Six simulations are planned for the first version. They cover different regions and skills so that the platform is tested against varied procedures: precision instrumentation (dental), multi-step operative sequence (laparoscopic), blind needle placement (lumbar puncture, IV cannulation) and repeated manual technique (suturing). All start as draft content with illustrative geometry; each is defined by its steps, instruments, error events and descriptive metrics.

### 6.1 Root canal access, single-canal incisor

- **Package id:** endo.root-canal-access
- **Region:** Dental (endodontics)
- **Learning aim:** Teach the four core stages of root canal treatment on the simplest anatomy: one straight canal.
- **Steps:** (1) Access opening; (2) Working length; (3) Cleaning and shaping; (4) Obturation
- **Instruments:** Access bur, K-file ISO 15, gutta-percha point ISO 30
- **Error events:** Perforation, over-instrumentation past the apex
- **Metrics:** Time per step, maximum overshoot beyond working length, number of error events, maximum instrument depth

### 6.2 Root canal treatment, mandibular first molar

- **Package id:** endo.mandibular-molar-rct
- **Region:** Dental (endodontics)
- **Learning aim:** Extend the incisor case to a multi-rooted tooth where the trainee must find and treat three canals.
- **Steps:** (1) Access opening; (2) Locate the mesiobuccal canal; (3) Locate the mesiolingual canal; (4) Locate the distal canal; (5) Working length (all canals); (6) Cleaning and shaping; (7) Obturation
- **Instruments:** Access bur, K-file ISO 15, gutta-percha point ISO 30
- **Error events:** Perforation (including the furcation danger zone), over-instrumentation
- **Metrics:** Time per step, perforations, maximum depth into any canal, time to locate the mesiolingual canal

### 6.3 Laparoscopic cholecystectomy

- **Package id:** gi.lap-cholecystectomy
- **Region:** Abdomen (general surgery)
- **Learning aim:** Practise the safe sequence for gallbladder removal, centred on the critical view of safety before clipping.
- **Steps:** (1) Ports and pneumoperitoneum; (2) Retract the fundus; (3) Dissect the hepatocystic triangle; (4) Confirm the critical view of safety; (5) Clip the cystic artery; (6) Clip the cystic duct; (7) Divide and dissect from the liver bed; (8) Extract and close
- **Instruments:** Laparoscope 10 mm, fundus grasper 5 mm, dissector 5 mm, clip applier 10 mm
- **Error events:** Contact with the common bile duct, common hepatic duct, right hepatic artery or duodenum; entering the liver or gallbladder
- **Metrics:** Time per step, common bile duct contacts, liver entries, time to critical view of safety

### 6.4 Lumbar puncture at L3-L4

- **Package id:** neuro.lumbar-puncture
- **Region:** Spine (neurology)
- **Learning aim:** Train landmarking and controlled needle advance through each tissue layer into the CSF space.
- **Steps:** (1) Position and landmarks; (2) Midline skin entry; (3) Advance through ligaments; (4) Dural puncture; (5) Collect and withdraw
- **Instruments:** Spinal needle 22G 90 mm (Quincke)
- **Error events:** Bone contact, nerve root contact, conus medullaris contact, passing through the sac into the disc
- **Metrics:** Time per step, skin punctures, bone contacts, maximum depth inside the CSF space

### 6.5 Laceration suturing (skin)

- **Package id:** skin.laceration-suturing
- **Region:** Skin (minor procedures)
- **Learning aim:** Practise placing evenly spaced, correctly deep interrupted sutures across a simple laceration.
- **Steps:** (1) Inspect and prepare wound; (2) Suture 1; (3) Suture 2; (4) Suture 3; (5) Suture 4; (6) Check closure
- **Instruments:** Curved needle (3/8 circle), suture thread, needle holder
- **Error events:** Bite too deep
- **Metrics:** Time per suture, skin entries, too-deep bites

### 6.6 Peripheral IV cannulation (forearm)

- **Package id:** vasc.iv-cannulation-forearm
- **Region:** Upper limb (vascular access)
- **Learning aim:** Teach the sequence and needle control for placing a peripheral cannula in a forearm vein.
- **Steps:** (1) Apply tourniquet; (2) Select and prepare site; (3) Venepuncture; (4) Advance catheter; (5) Release and secure
- **Instruments:** IV catheter 20G, introducer needle
- **Error events:** Needle too deep (through the back wall of the vein)
- **Metrics:** Time per step, skin punctures, deep overshoots, maximum travel inside the vein lumen

### 6.7 Summary

| Simulation | Steps | Instruments | Error types |
|---|---|---|---|
| Root canal access, single-canal incisor | 4 | 3 | 2 |
| Root canal treatment, mandibular first molar | 7 | 3 | 2 |
| Laparoscopic cholecystectomy | 8 | 4 | 3 |
| Lumbar puncture at L3-L4 | 5 | 1 | 4 |
| Laceration suturing (skin) | 6 | 3 | 1 |
| Peripheral IV cannulation (forearm) | 5 | 2 | 1 |

## 7. AR Guidance Plan

The desktop prototype will simulate what an AR headset or tablet would provide, so the guidance logic can be built and studied before hardware is involved:

- A simulated tracker that adds registration error, latency and patient motion, so the effect of overlay drift on guidance can be shown and measured.
- Adaptive prompts that change with the procedure state and dim or warn when registration error is too large to trust the overlay.
- A path to real AR: AR Foundation tracking will replace the simulated pose, patient CT or CBCT segmentations will replace illustrative meshes, and XR Interaction Toolkit actions will map to the same procedure calls used by mouse and keyboard.

## 8. Deployment Plan

| Component | Planned hosting | Notes |
|---|---|---|
| Desktop application | Windows installer (electron-builder) | Bundles the user interface and the Unity runtime; points at the hosted backend. |
| Backend | Render (Docker) | API and background worker with PostgreSQL, Redis and a persistent disk for packages. |
| Web user interface | Vercel | For browsing, reports and administration. Simulations run only in the desktop app. |

## 9. Validation and Clinical Safety

- Every clinical value (dimension, depth, threshold) is either cited in the package provenance file or tagged as unverified and listed in the review queue for a clinician.
- All content starts as draft and shows a disclaimer: for training research only, not for clinical use; metrics are descriptive and do not indicate competence.
- Sessions are reproducible from a seed and logged, so face, content and construct validity can be studied later with clinicians.
- Rigid models only at first: soft-tissue mechanics (for example SOFA) will be evaluated separately before any tissue deformation is claimed.

## 10. Risks and Open Questions

| Risk | Planned response |
|---|---|
| Unity licensing for a medical training product | Check the licence tier before any distribution beyond the research team. |
| Clinical accuracy of illustrative anatomy | Clinician review of all flagged values; move to imaging-derived meshes where open data allows. |
| No real tissue behaviour | State the limitation in every package; evaluate a dedicated biomechanics engine. |
| Hosting cost and setup for a prototype | Use free or low tiers where possible; the backend can also run locally with Docker. |

## 11. Planned Phases

- Phase 1: Contracts and platform skeleton (IPC protocol, package format, API shape, design tokens).
- Phase 2: Backend, desktop services and user interface working end to end with a placeholder simulation.
- Phase 3: Content pipeline from Blender and the data-driven procedure engine in Unity.
- Phase 4: The six draft simulations with guidance, metrics and an installable desktop build.
- Phase 5: Clinician review, hosted deployment, and the move toward AR hardware.

## 12. Source Code

All source code, documentation, simulation content and test suites for this project are kept in one GitHub repository:

- **Repository:**
- **Current development branch:**

Setup and run instructions are in the README of the repository and of each application folder.
