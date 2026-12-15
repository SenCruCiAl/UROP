# Design tokens and two UI modes

*2026-11-18, status: active*

- `Code/contracts/tokens.json` is the only place for colours, type, spacing, radii, sizes, motion. Web generates CSS
  custom properties (`tokens.css`); Unity generates USS variables. No hard-coded colours in components.
- Modes: `workspace` (light, off-white) for the app; `surgical` (dark charcoal) while a simulation runs (~75-85% of screen).
- Status colours always paired with a Lucide icon + text label. Focus ring 2 px + 2 px offset, never removed.
- Sizes: control height 36 px desktop, touch target 44 px. 4 px spacing scale. Reduced motion honoured.
- WCAG 2.2 AA contrast check over tokens not yet run (e.g. `warning` on `warningBg` unverified).
- Style: restrained enterprise medical workstation, inspired by NHS DS / IBM Carbon / Material 3, imitating none.

See [custom-components-not-mui](../decisions/custom-components-not-mui.md), [ui-toolkit-screen-ugui-world](../decisions/ui-toolkit-screen-ugui-world.md), [never-fabricate-competence-scores](../decisions/never-fabricate-competence-scores.md).
