# No simulation algorithms until procedures are specified

*2026-11-18, status: active*

Project rule: **do not write surgical simulation algorithms** until a clinician-approved spec defines the procedures and
interactions. Build infrastructure only (shell, IPC, packages, backend, UI, subsystem interfaces).

Anatomical values need a cited source or a `CLINICIAN-REVIEW` / `UNVERIFIED` tag and an entry in `Project Info/review-queue.md`.

See [sofa-evaluation-first](sofa-evaluation-first.md), [subsystem-separation](../architecture/subsystem-separation.md), [never-fabricate-competence-scores](never-fabricate-competence-scores.md).
