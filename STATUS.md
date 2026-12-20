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
- Tests: Unity edit 131/131 and play 4/4, backend 110, desktop 56, web 28, pipeline 39 (2 skipped), whole app 28/28 (before free hosting)
- 2026-12-16: local backend switched to production mode; Windows installer built for the mentor (`Code/app-core/release/`)
- 2026-12-16: built app tested over the public address (Tailscale Funnel): trainee sign-in, install and session worked
- 2026-12-16: start-up limit raised from 10 s to 60 s after both starts failed on a second PC; installer rebuilt as 0.1.1
- 2026-12-20: free hosting prepared (Neon + Render, no Redis, worker or disk); rehearsed locally end to end; guide in `Project Info/ONLINE_SETUP.md`
## Current step
User creates the Neon and Render accounts (`ONLINE_SETUP.md`); then build installer 0.1.2 with the Render address
Also open: a tester installs 0.1.1 and starts a simulation; if that works, send it to the mentor (laptop, Docker and Funnel must be on)
## Next steps
- User tries the six simulations in the app (Simulations > Install > Start)
- Play each simulation from start to finish; measure frame rate (target 72+ fps)
- Clinician review of `Project Info/review-queue.md` #25-44
- Replace illustrative anatomy with CT or micro-CT based meshes where open data allows
- Run the tests automatically on GitHub; protect `main`; choose a licence
## Blockers
- Slow start fix (0.1.1) not yet confirmed on a second PC
- The app needs a reachable backend for sign-in and downloads (local Docker for now)
- Several clinical sources are search summaries, not full papers (see each `provenance.json`)
