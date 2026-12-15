# Custom components instead of MUI

*2026-11-18, status: active*

Web UI components are hand-built on CSS Modules + generated design tokens, not MUI or another component library.

Why: `tokens.json` is the single source of truth shared with Unity; the dependency list stays small (react, react-dom,
react-router-dom, lucide-react); every status uses icon + text by construction. Colours appear only in `tokens.css`.
Component specs (states, keyboard, ARIA) live in design-system doc 06.

See [design-tokens](../architecture/design-tokens.md), [never-fabricate-competence-scores](never-fabricate-competence-scores.md).
