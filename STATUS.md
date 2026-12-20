# STATUS
## Goal
SurgiFlow: realistic surgical training simulations built in Blender and Unity, delivered by a desktop app.
## Done
- Six simulations at v0.2.0 (`Simulations/packages/`): IV cannulation, suturing, lumbar puncture, lap chole, molar and incisor root canal
- Realistic Blender models: baked textures, cloth drapes, detailed instruments; build scripts in `Simulations/pipeline/blender/assets/`
- Unity runtime: step guidance, tool and target highlights, mistake feedback, part labels on/off, hideable layers, crash recovery
- Desktop app, web UI, backend and database run locally; packages are signed and verified on install
- 2026-12-16: all six v0.2.0 packages published to the local backend; each installed and launched in the real app
- 2026-12-16: repository reorganised into `Code`, `Simulations`, `Literature & Research`, `Project Info`; intro game removed
- 2026-12-16: security check: no keys, passwords or tokens in the files or Git history; Windows paths removed from images and models
- 2026-12-16: Git history rewritten to remove old files and local paths; copies made before this must be cloned again
- Tests: Unity edit 132/132 and play 10/10, backend 110, desktop 56, web 28, pipeline 39 (2 skipped), whole app 28/28
- 2026-12-16: technology stack report written for the university (local file only, not in Git)
- 2026-12-16: local backend switched to production mode; Windows installer built for the mentor (`Code/app-core/release/`)
- 2026-12-16: built app tested over the public address (Tailscale Funnel): trainee sign-in, install and session worked
- 2026-12-16: IEEE paper written (Word and PDF, 12 pages, 71 checked references) kept on this PC only, not in Git; affiliation still to fill in
- 2026-12-16: start-up limit raised from 10 s to 60 s after both starts failed on Aneek's PC; installer rebuilt as 0.1.1
- 2026-12-20: free hosting prepared (Neon + Render, no Redis, worker or disk); rehearsed locally end to end; guide in `Project Info/ONLINE_SETUP.md`
- 2026-12-20: simulations made easier to use: tool tray at the side, steps left, how-to right, boxed part names, Comic Sans; runtime rebuilt
- 2026-12-20: installer 0.1.2 built with the new simulations (uses the laptop address; Render has no server yet); version 0.1.2 put on GitHub
- 2026-12-20: Neon database filled and checked; GitHub and local files compared; two small fixes made
- 2026-12-20: Aneek's opt-in demo website mode (`VITE_DEMO_SITE`) added; his older paid-plan Render files were left out
## Current step
User creates the Render service (`ONLINE_SETUP.md`); then build the next installer with the Render address
Also open: Aneek installs 0.1.2 and starts a simulation; if that works, send it to the mentor (laptop, Docker and Funnel must be on)
## Next steps
- User tries the six simulations with the new controls (Simulations > Start)
- Play each simulation from start to finish; measure frame rate (target 72+ fps)
- Clinician review of `Project Info/review-queue.md` #25-44
- Replace illustrative anatomy with CT or micro-CT based meshes where open data allows
- Run the tests automatically on GitHub; protect `main`; choose a licence
## Blockers
- Slow start fix (in 0.1.1 and 0.1.2) not yet confirmed on a second PC
- The app needs a reachable backend for sign-in and downloads (local Docker for now)
- Several clinical sources are search summaries, not full papers (see each `provenance.json`)
