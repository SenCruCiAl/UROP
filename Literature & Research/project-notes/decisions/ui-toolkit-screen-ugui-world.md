# UI Toolkit for screen UI, uGUI for world-space

*2026-11-18, status: active*

| Use | Choice |
|---|---|
| Screen-space in-sim UI (session bar, pause/recovery overlay, exit confirm) | UI Toolkit (USS variables from tokens, CSS-like, better focus/keyboard) |
| World-space / AR labels, in-scene controls | uGUI (mature in 3D, XRI integration, custom materials) |
| Debug overlay | IMGUI (`HudKit`), debug only |

World-space UI Toolkit exists from Unity 6.2 but is less proven. Review trigger: a spike passing occlusion, XR input and
72 fps on a headset.

See [design-tokens](../architecture/design-tokens.md).
