# Digital Surgical Twins with Adaptive Augmented Reality Guidance: Progress of the SurgiFlow Prototype Application

**Application Status** · Project ID: UR2627CI100 · Undergraduate Research Opportunities Programme (UROP)

| | |
|---|---|
| Submitted by | Sidhant Sinha, Aneek Sen |
| Faculty Supervisor | Kaviyaraj Ravichandran |
| Date | December 2026 |

## 1. Summary

This document reports what has been built in the SurgiFlow application so far, with screenshots of the working software. In short: all five parts of the planned architecture exist and work together end to end; six draft surgical simulation packages have been modelled, packaged and signed, and the five newest were installed, loaded and run in the Unity runtime from the desktop application; and the application has been prepared for hosting (desktop installer, backend on Render, web interface on Vercel) but not yet deployed.

| Part | Status |
|---|---|
| Content pipeline (Blender) | Built. Simulations generated headless, exported, packaged and verified. |
| Simulation runtime (Unity) | Built. Data-driven procedure engine, guidance, mouse and keyboard instrument control; Windows player build. |
| Desktop application (Electron) | Built. Launcher, signed package cache, downloader, readiness, crash recovery, session sync; installer packaging added. |
| User interface (React) | Built. All trainee screens and the management workspace. |
| Backend (FastAPI) | Built. Runs locally with Docker; Render configuration prepared, not yet deployed. |

## 2. Simulations Built

Each simulation is a signed package containing 3D models built in Blender, a procedure definition (steps, instruments, interaction zones, error events and metrics) validated against the shared schema, and a provenance file listing sources. All are draft content with illustrative geometry and are labelled as such inside the application.

| Simulation | Steps | Error events | Metrics recorded |
|---|---|---|---|
| Root canal access, single-canal incisor | 4 | Perforation, over-instrumentation past the apex | Time per step, maximum overshoot beyond working length, number of error events, maximum instrument depth |
| Root canal treatment, mandibular first molar | 7 | Perforation (including the furcation danger zone), over-instrumentation | Time per step, perforations, maximum depth into any canal, time to locate the mesiolingual canal |
| Laparoscopic cholecystectomy | 8 | Contact with the common bile duct, common hepatic duct, right hepatic artery or duodenum; entering the liver or gallbladder | Time per step, common bile duct contacts, liver entries, time to critical view of safety |
| Lumbar puncture at L3-L4 | 5 | Bone contact, nerve root contact, conus medullaris contact, passing through the sac into the disc | Time per step, skin punctures, bone contacts, maximum depth inside the CSF space |
| Laceration suturing (skin) | 6 | Bite too deep | Time per suture, skin entries, too-deep bites |
| Peripheral IV cannulation (forearm) | 5 | Needle too deep (through the back wall of the vein) | Time per step, skin punctures, deep overshoots, maximum travel inside the vein lumen |

![Figure 1. Root canal access (single-canal incisor): Blender model.](images/application-status/figure-01.png)

*Figure 1. Root canal access (single-canal incisor): Blender model.*

![Figure 2. Mandibular first molar with three canals: Blender model.](images/application-status/figure-02.png)

*Figure 2. Mandibular first molar with three canals: Blender model.*

![Figure 3. Laparoscopic cholecystectomy: operative field model.](images/application-status/figure-03.png)

*Figure 3. Laparoscopic cholecystectomy: operative field model.*

![Figure 4. Lumbar puncture at L3-L4: layered spine model.](images/application-status/figure-04.png)

*Figure 4. Lumbar puncture at L3-L4: layered spine model.*

![Figure 5. Laceration suturing: skin model with wound.](images/application-status/figure-05.png)

*Figure 5. Laceration suturing: skin model with wound.*

![Figure 6. Peripheral IV cannulation: forearm model with vein.](images/application-status/figure-06.png)

*Figure 6. Peripheral IV cannulation: forearm model with vein.*

## 3. Simulation Runtime (Unity)

The runtime is one Unity player that loads any verified package and runs its procedure definition. It is launched and supervised by the desktop application.

### 3.1 Functions

- Data-driven step engine: reads the procedure definition and advances when the instrument tip reaches the step's interaction zone.
- Package verification inside Unity before any file is loaded.
- Instrument control with mouse and keyboard: click or number key to pick a tool, drag to slide the tip over the surface, W and S to push in and pull out, Shift for fine movement; orbit, zoom and pan the camera.
- Zone contact checked directly every physics step (Unity trigger callbacks were found not to fire reliably and were replaced).
- Session protocol with the desktop shell: authenticated handshake, heartbeat, pause, resume, end, and checkpoints for crash recovery.

### 3.2 Guidance features

- Picked tool highlighted in yellow; a green beacon marks the target for the current step.
- On-screen arrows label the target (blue) and the tool tip (yellow).
- Immediate feedback toasts for a completed step or an error; a mistakes counter and result in the Tools panel.
- Step instructions, the list of errors to avoid, controls help, and the content status disclaimer always visible.
- Anatomy panel: part names shown by default, and layers can be hidden to see inside.

![Figure 7. Lumbar puncture running: step feedback, target marker and the Tools panel with instructions and errors to avoid.](images/application-status/figure-07.png)

*Figure 7. Lumbar puncture running: step feedback, target marker and the Tools panel with instructions and errors to avoid.*

![Figure 8. On-screen arrows labelling the target and the instrument tip.](images/application-status/figure-08.png)

*Figure 8. On-screen arrows labelling the target and the instrument tip.*

![Figure 9. Anatomy part labels.](images/application-status/figure-09.png)

*Figure 9. Anatomy part labels.*

![Figure 10. Mandibular molar root canal simulation in the runtime.](images/application-status/figure-10.png)

*Figure 10. Mandibular molar root canal simulation in the runtime.*

### 3.3 Earlier root canal prototype

Before the data-driven runtime, a dedicated root canal module was built in Unity: a tooth generated from a dental anatomy dataset, a procedure twin covering access, working length, cleaning and shaping, and filling, a simulated radiograph, and an AR layer with a simulated tracker that demonstrates registration error, latency and patient motion. A Python 2D game was built first as a proof of concept. Both remain in the repository.

## 4. Desktop Application (Electron)

### 4.1 Functions

- Sandboxed window serving the user interface from a local app:// origin with a strict content security policy and a network allowlist (only the backend API).
- Unity launcher: starts the runtime with a one-time token passed only in its environment, checks a heartbeat every 5 seconds, detects crashes and offers resume from the last checkpoint.
- Signed package cache: verifies the Ed25519 manifest signature and every file hash, refuses unlisted files and unsafe paths, installs atomically, re-verifies before every launch so offline launches are safe.
- Downloader: queue with a concurrency limit, resumable downloads, hash check before a file enters the cache, cancel.
- Readiness checks: runtime present, package installed, minimum runtime version, disk, memory, GPU and operating system.
- Session sync: an append-only outbox per session, flushed to the backend with retries, safe to resend.
- Update check against the backend (it informs; it never installs by itself).

### 4.2 Installer

A Windows installer build was added (electron-builder). It bundles the user interface and the Unity player, and reads the hosted backend address from a configuration file. A test package was built and launched: the application started and opened its login screen as expected.

## 5. User Interface (React)

- Login, dashboard, simulation library with search and filters (region, category, level, device, availability).
- Simulation details with version, validation status, procedure steps and a package installer with progress.
- Launch readiness screen, active session controls, session result, and session history.
- Reports and a management workspace for content managers and administrators (users, roles, catalogue, audit log).
- Status is never shown by colour alone: every badge has text and an icon.

![Figure 11. Simulation library (end-to-end test run with a placeholder package).](images/application-status/figure-11.png)

*Figure 11. Simulation library (end-to-end test run with a placeholder package).*

![Figure 12. Simulation details and install.](images/application-status/figure-12.png)

*Figure 12. Simulation details and install.*

![Figure 13. Readiness checks before launch.](images/application-status/figure-13.png)

*Figure 13. Readiness checks before launch.*

![Figure 14. Active session controls.](images/application-status/figure-14.png)

*Figure 14. Active session controls.*

![Figure 15. Session result.](images/application-status/figure-15.png)

*Figure 15. Session result.*

## 6. Backend (FastAPI)

- Users, organisations and four roles; login with access and refresh tokens; per-IP and per-account rate limiting.
- Simulation catalogue and versions; packages uploaded, checked (size, paths, zip-bomb limit), ingested by a background worker and signed.
- Signed manifest and content downloads with resume (HTTP Range).
- Session records and events; usage aggregation; audit log; application release information for the updater.
- Runs locally with Docker Compose (PostgreSQL, Redis, API, worker). A Render configuration has been prepared for hosting.

## 7. Testing and Verification

| Suite | Result | Date run |
|---|---|---|
| Desktop services (Node test runner) | 55 of 55 passed | 9 Dec 2026 |
| User interface (Vitest) | 26 of 26 passed | 9 Dec 2026 |
| Content pipeline (pytest) | 33 passed | 9 Dec 2026 |
| Backend API and security (pytest) | 91 of 91 passed | 18 Nov 2026 |
| End-to-end: real shell, UI and backend, stand-in runtime | 27 of 27 passed | 19 Nov 2026 |
| Runtime smoke test: five demo simulations install, load and run | Passed | 9 Dec 2026 |

A security review was carried out on the whole application; two critical and nine high findings were fixed, each with a test that fails before and passes after the fix.

## 8. Deployment Readiness

| Component | Status |
|---|---|
| Desktop installer | Packaging configured and tested locally. Needs the hosted backend address before a release build. |
| Backend on Render | Configuration written (API, worker, PostgreSQL, Redis, persistent disk). Not yet deployed; needs the signing key and demo accounts set in the Render dashboard. |
| Web interface on Vercel | Configuration written. Not deployed. |

Important finding: the desktop application needs the backend to be running and reachable. Without it, the user can open the application but cannot sign in, so simulations cannot be downloaded or started. Once the backend is hosted, a user will only need the installer and an account.

## 9. Known Limitations

- All simulation content is draft: illustrative geometry, not imaging-derived, and not yet clinically reviewed (unverified values are listed in the review queue).
- Rigid models only; no soft-tissue mechanics.
- The first cold start of the Unity player can exceed the shell's 10-second handshake; retrying works.
- AR runs as a desktop simulation of tracking; no headset or tablet build yet.
- The installer is unsigned, so Windows SmartScreen shows a warning.

## 10. Next Steps

- Deploy the backend on Render, publish the simulations to it, and build the release installer.
- Trial the simulations with users and tune instrument control and camera framing from feedback.
- Clinician review of flagged values; replace illustrative geometry with CT or micro-CT derived meshes where open data allows.
- Begin the AR device path (AR Foundation tracking, XR interaction).

## 11. Source Code

All source code, documentation, simulation content and test suites for this project are kept in one GitHub repository:

- **Repository:**
- **Current development branch:**

Setup and run instructions are in the README of the repository and of each application folder.
