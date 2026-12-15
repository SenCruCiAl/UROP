# 03 UI Toolkit vs uGUI for the in-simulation interface

Status: proposed, 2026-11-18. The existing prototype uses IMGUI (`HudKit`); this decides what replaces it. Colours/type come from `Code/contracts/tokens.json` (surgical mode), converted to USS variables.

## Facts checked

| Fact | Source |
|---|---|
| World-space UI Toolkit panels exist from Unity 6.2; set Panel Settings render mode to World Space; Pixels Per Unit default 100; input through a Panel Input Configuration component using cameras to raycast | https://docs.unity3d.com/Manual/ui-systems/create-world-space-ui.html , https://docs.unity3d.com/Manual/ui-systems/world-space-panel-input-configuration.html (Unity 6.6 manual) |
| XR Interaction Toolkit documents UI Toolkit world-space support only for Unity 6.2+; warns the auto-generated box collider can cause issues with XRGrabInteractable | https://docs.unity3d.com/Packages/com.unity.xr.interaction.toolkit@3.4/manual/ui-world-space-ui-toolkit-support.html |
| Unity's UI Toolkit status posts (Nov 2025) still list world-space UI as an area wanting feedback | https://discussions.unity.com/t/ui-toolkit-development-status-and-next-milestones-november-2025/1698009 |

Unity version we will use is not fixed; world-space UI Toolkit maturity on the chosen 6.x LTS must be tested before depending on it. **VERIFY** per version (6.3 LTS vs 6.6): shader/material effects on world-space panels, depth sorting with occlusion, XR input.

## Comparison

| Criterion | UI Toolkit | uGUI (Canvas) |
|---|---|---|
| Authoring model | UXML + USS (web-like), data binding | GameObjects + components |
| Design tokens | USS variables map directly from tokens.json | Per-component colour fields; need a script to apply tokens |
| Screen-space panels | Strong, scalable, good for lists/forms | Works, heavier hierarchy |
| World-space / AR labels | Available 6.2+, newer, less proven | Mature; supports billboards, per-object canvases, XRI integration |
| Performance | Retained mode, efficient for large static panels | Canvas rebuilds on change; split canvases |
| Accessibility | Focus navigation, keyboard model better aligned with the web UI | Manual |
| Custom shaders/effects on UI | Limited | Easier (materials per Graphic) |
| Tooling maturity | Runtime good; some features still evolving | Very mature |
| Team skill | Close to CSS (React team can contribute) | Unity-specific |

## Decision

| Use | Choice | Reason |
|---|---|---|
| Screen-space: session bar, contextual controls, pause/recovery overlay, exit confirmation, readouts | **UI Toolkit** | Token reuse, focus/keyboard behaviour, same mental model as web UI |
| World-space and AR labels (anatomy callouts, tracking-confidence tags), in-scene specialised controls (depth sliders, gizmos) | **uGUI** | Proven in 3D, XRI integration, custom materials |
| Dev/diagnostic overlay | Keep IMGUI (debug only) | Already exists |

Review trigger: when the chosen Unity LTS documents world-space UI Toolkit as stable and a spike passes occlusion, input, and 72 fps on a headset, migrate world-space labels.

## Rules (both systems)

| Rule | Detail |
|---|---|
| Tokens | Generate USS from tokens.json; uGUI reads a ScriptableObject generated from the same file |
| No colour-only status | Icon + text for every status (design system doc 06) |
| Touch/click targets | 44 px minimum in tablet/AR; desktop controls 36 px height (token `controlHeight`) with keyboard access |
| Never hide critical controls in nested menus | Pause and exit always one action away |
| No notifications during an active procedure | Only pause/recovery overlays and safety-relevant messages |
| Separate presentation from the twin | UI reads twin state; only the session writes (existing rule) |

## Next steps (planning only)

1. 1-day spike: UI Toolkit screen-space SessionBar + pause overlay with USS from tokens.
2. 1-day spike: UI Toolkit world-space label vs uGUI label at 72 fps on target hardware.
3. Record results in this file; update decision.
