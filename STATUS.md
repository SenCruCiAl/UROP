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
- Tests: Unity edit 131/131 and play 4/4, backend 103, desktop 55, web 26, pipeline 39 (2 skipped), whole app 28/28
## Current step
User tries the six simulations in the app (Simulations > Install > Start)
## Next steps
- Play each simulation from start to finish; measure frame rate (target 72+ fps)
- Clinician review of `Project Info/review-queue.md` #25-44
- Replace illustrative anatomy with CT or micro-CT based meshes where open data allows
- Host the backend, set its URL in `Code/app-core/config/surgiflow.defaults.json`, then build the installer (`npm run dist`)
- Run the tests automatically on GitHub; protect `main`; choose a licence
## Blockers
- First launch after a restart can exceed the app's 10 s limit for Unity to respond (starting again works)
- The app needs a reachable backend for sign-in and downloads (local Docker for now)
- Several clinical sources are search summaries, not full papers (see each `provenance.json`)
