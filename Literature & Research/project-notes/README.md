# Project notes

Short notes from the project's Obsidian knowledge base: how the system works and why it was built this way.
If a note and [`Code/contracts/`](../../Code/contracts/README.md) disagree, the contract wins.

## Architecture

- [Backend REST API (/api/v1)](architecture/backend-api.md)
- [Design tokens and two UI modes](architecture/design-tokens.md)
- [Shell to Unity IPC protocol (protocol 1)](architecture/ipc-protocol.md)
- [Load balancing strategies and SurgiFlow proposal](architecture/load-balancing-strategies.md)
- [Simulation package format and signing](architecture/package-format-and-signing.md)
- [Procedure definition format (procedure.json)](architecture/procedure-definition-format.md)
- [How a simulation is structured and made realistic](architecture/simulation-structure-and-realism.md)
- [Subsystem separation](architecture/subsystem-separation.md)
- [System overview](architecture/system-overview.md)
- [window.surgiflow bridge (shell to web UI)](architecture/window-surgiflow-bridge.md)

## Decisions

- [Custom components instead of MUI](decisions/custom-components-not-mui.md)
- [Desktop-first, local rendering](decisions/desktop-first.md)
- [Never fabricate results or imply clinical competence](decisions/never-fabricate-competence-scores.md)
- [No simulation algorithms until procedures are specified](decisions/no-sim-algorithms-until-specified.md)
- [Separate Unity process + Electron shell](decisions/separate-unity-process-electron-shell.md)
- [SOFA evaluation first, no custom physics yet](decisions/sofa-evaluation-first.md)
- [UI Toolkit for screen UI, uGUI for world-space](decisions/ui-toolkit-screen-ugui-world.md)

## Assets

- [Blender authoring conventions](assets/blender-authoring-conventions.md)
- [Blender is a dev-only authoring tool](assets/blender-dev-only.md)
- [Export -> package -> sign -> load pipeline](assets/export-package-sign-load-pipeline.md)
