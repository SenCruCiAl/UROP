# SurgiFlow app documentation

Design and architecture for the desktop-first surgical training and simulation platform. Written 2026-11-18. The shared contract is the source of truth; these docs agree with it.

| Doc | Contents |
|---|---|
| [01-architecture-decisions.md](01-architecture-decisions.md) | Distribution architecture (separate Unity player + shell + IPC), layers, Unity licensing check, Electron vs Tauri, IPC/crash/offline/updates, subsystem rates |
| [02-biomechanics-evaluation.md](02-biomechanics-evaluation.md) | SOFA, iMSTK, Vega, PhysX/FleX/Warp, Obi, XPBD, FEBio, haptics SDKs, LGPL notes, evaluation plan |
| [03-ui-toolkit-vs-ugui.md](03-ui-toolkit-vs-ugui.md) | In-simulation UI decision |
| [04-wireframes.md](04-wireframes.md) | ASCII wireframes for all screens and device variants |
| [05-navigation-flows.md](05-navigation-flows.md) | Mermaid flows incl. launch gate, crash recovery, role routes |
| [06-design-system.md](06-design-system.md) | Tokens, type, spacing, icons, 8 interaction rules, component specs |
| [07-blender-to-runtime-pipeline.md](07-blender-to-runtime-pipeline.md) | Blender conventions to signed package to Unity loading |
| [08-pending-setup.md](08-pending-setup.md) | Everything that needs permission or a download |

Contract (code against these): [Code/contracts/README.md](../../Code/contracts/README.md), [package-manifest.schema.json](../../Code/contracts/package-manifest.schema.json), [tokens.json](../../Code/contracts/tokens.json).

Related: [dst-platform-architecture.md](dst-platform-architecture.md) (Unity module layout), [review-queue.md](../../Project%20Info/review-queue.md) (clinician review items).

## Known corrections

- Doc 01 sections 5.5 and open question 3 say `minRuntime` is not in the manifest. It is. See erratum in doc 07.

## Standing rules

Simulation scores never establish clinical competence. Anything not backed by a cited source is "unverified" and goes to clinician review. Unity licence points marked "VERIFY WITH UNITY/LEGAL" block external distribution.
- [09-security-review.md](09-security-review.md): security pass 2026-11-18, fixed and open findings
- [10-simulation-realism-starting-guide.md](10-simulation-realism-starting-guide.md): how a simulation is structured, realism layers, first-slice recipe, procedure spec template
