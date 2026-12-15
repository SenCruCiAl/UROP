# 06 Design system

Status: proposed, 2026-11-18. Single source of values: `Code/contracts/tokens.json`. This file explains and specifies; it does not redefine values. Inspiration only (patterns, accessibility practice, not look-alike copies): NHS Design System https://service-manual.nhs.uk/design-system , IBM Carbon https://carbondesignsystem.com , Material 3 https://m3.material.io . Do not imitate any proprietary product's UI.

## 1. Tokens in use

| Group | Values (from tokens.json) | Notes |
|---|---|---|
| Modes | `workspace` (light, off-white `bg #F5F6F8`, `surface #FFFFFF`), `surgical` (dark charcoal `bg #121518`, `surface #1B1F24`) | Workspace for the web app; surgical for the Unity session and any dark review view |
| Why two modes | Workspace is for reading and admin in lit rooms; surgical reduces glare and keeps the anatomy the brightest, most saturated thing on screen | Design intent, not a validated claim |
| Status colours | success, warning, critical, info, each with a `*Bg` tint, per mode | Always paired with icon + label |
| Focus | `focus` colour per mode (`#1A73E8` / `#8AB4F8`) | 2 px outline + 2 px offset, never removed |
| Type | `Inter, "Segoe UI", system-ui, ...`; mono `JetBrains Mono, Consolas`; sizes xs12 sm13 md14 lg16 xl20 xxl24 display28; weights 400/500/600; line height 1.25 / 1.5 | Fonts are not bundled yet; fallback chain is acceptable. Inter/JetBrains licences (OFL) to confirm before bundling |
| Space | 4 px scale: 1=4, 2=8, 3=12, 4=16, 5=20, 6=24, 8=32, 10=40, 12=48 | Use only scale values |
| Radius | sm 4, md 6, lg 8 | Cards lg, controls md, badges sm |
| Size | touchTarget 44, controlHeight 36, sidebar 232, topbar 56 | Desktop controls 36; any touch context 44 |
| Motion | fast 120 ms, normal 200 ms, easing `cubic-bezier(0.2, 0, 0, 1)` | Honour reduced motion: no transitions, no parallax |

Contrast: text/bg and status/bg pairs must be checked (WCAG 2.2 AA: 4.5:1 body, 3:1 large text and UI boundaries) by an automated script over tokens.json. Not yet run; do not assume all pairs pass (for example `warning #A15C00` on `warningBg`).

Delivery: web turns tokens into CSS custom properties; Unity turns them into USS variables (contract section 4). No hard-coded colours in components.

## 2. Iconography

Lucide (https://lucide.dev, ISC licence, verify before bundling). 20 px default, 16 px in dense tables, 24 px in navigation; 1.5-2 px stroke. Icons are decorative (`aria-hidden`) when next to text; icon-only controls need an accessible name.

| Status | Icon (Lucide name) | Label |
|---|---|---|
| Success / completed | `circle-check` | Completed |
| Warning | `triangle-alert` | Needs attention |
| Critical / failed | `circle-x` | Failed |
| Info / draft | `info` | Draft |
| Interrupted | `circle-alert` | Interrupted |
| Aborted | `circle-slash` | Aborted |
| Paused | `pause` | Paused |
| Pending sync | `refresh-cw` | Waiting to sync |

## 3. Interaction rules (the 8)

| # | Rule | Applied as |
|---|---|---|
| 1 | No critical controls in nested menus | Pause, Resume, End session are one action away from the session bar; never behind overflow menus |
| 2 | Never colour alone | StatusBadge, charts, form errors, validation status always have icon + text (and chart patterns/tables) |
| 3 | No accidental termination | End/exit needs ConfirmDialog; default focus on the safe action; no single-key quit; window close during session routes to the same dialog |
| 4 | Preserve state on connectivity loss | Local journal; "Waiting to sync"; unsaved forms keep drafts; no data loss on 401 refresh failure |
| 5 | No fabricated results | Missing data shows `--` or EmptyState; no placeholder scores; mock mode labelled in the UI; never imply a score = clinical competence |
| 6 | Completed vs interrupted distinction | Distinct icon, label, and wording in history, result, and reports; interrupted never counted as completed |
| 7 | No notifications during an active procedure | Toasts/banners suppressed in the session; only pause/recovery overlays and safety messages; queued messages shown after |
| 8 | Consistency across devices | Same tokens, names, status wording, and component behaviour on desktop, tablet, mobile; layout adapts, meaning does not |

## 4. Component specs

Common: visible focus ring; keyboard operable; names via visible label or `aria-label`; disabled controls remain readable and explain why where the reason is not obvious (`aria-describedby`); touch target 44 px (tablet/mobile and in AR), 36 px desktop control height with a 44 px hit area when feasible; respects reduced motion.

| Component | Variants | States | Keyboard | ARIA | Notes |
|---|---|---|---|---|---|
| Button | primary, secondary, danger, ghost; sizes md (36), touch (44) | default, hover, focus, active, disabled, loading | Enter/Space activate | native `<button>`; loading sets `aria-busy`, keeps label | Danger only for destructive actions; never the default-focused button in a ConfirmDialog |
| IconButton | same | same | same | required `aria-label`; tooltip on hover/focus | 44 px hit area |
| TextField | text, password (show toggle), search | default, focus, filled, error, disabled, read-only | Tab; Esc clears search | `<label for>`, `aria-invalid`, `aria-describedby` for hint/error | Error text has icon + words; no placeholder-only labels |
| Select | single | closed, open, focus, error, disabled | Arrows, Enter, Esc, type-ahead | native `<select>` preferred; custom: `role=combobox`/`listbox` | Native on mobile |
| Checkbox | with label, indeterminate | unchecked, checked, indeterminate, focus, disabled, error | Space | native input; group in `fieldset/legend` | Whole label clickable |
| StatusBadge | success, warning, critical, info, neutral (+ session statuses) | static | not focusable | text always present; icon `aria-hidden` | Icon + label mandatory; uses `*Bg` tint |
| Card | static, interactive | default, hover, focus, selected, disabled | interactive: Enter opens | interactive card is a link/button with accessible name | Simulation card shows validation badge verbatim |
| DataTable | sortable, selectable, paginated | loading (skeleton rows), empty, error, row hover/selected | Arrow nav optional; headers sortable via Enter/Space | `<table>`, `<th scope>`, `aria-sort`, caption | Responsive: card list on mobile; export option |
| Tabs | horizontal | default, selected, focus, disabled | Left/Right, Home/End; tab panel Tab | `role=tablist/tab/tabpanel`, `aria-selected`, `aria-controls` | Do not hide critical actions in tabs |
| Dialog | modal | open, closing | Focus trapped; Esc closes; focus returns to trigger | `role=dialog`, `aria-modal`, `aria-labelledby/-describedby` | Scroll lock |
| ConfirmDialog | destructive, neutral | as Dialog | Default focus on safe action; Enter does not trigger danger | `role=alertdialog` | States consequence in plain words ("saved as aborted, not completed") |
| Toast | info, success | enter, visible, dismissed | Dismiss focusable; Esc | `role=status`, `aria-live=polite` | Auto-dismiss only for non-critical; suppressed during sessions (rule 7) |
| Banner | info, warning, critical, offline | persistent, dismissible (if not critical) | focusable actions | `role=status` or `role=alert` for critical | Offline banner includes last sync time |
| ProgressBar | determinate, indeterminate | active, complete, error | not focusable | `role=progressbar`, `aria-valuenow/min/max`, label | Show percent and bytes text; cancel adjacent |
| EmptyState | with action | n/a | action focusable | heading level fits page | Says what to do next; never a fake sample |
| ErrorState | retryable, fatal | n/a | Retry focusable | `role=alert` | Plain cause + action; error code in mono for support |
| Skeleton | line, card, row | animating (static if reduced motion) | none | `aria-hidden`, container `aria-busy` | Used instead of spinner-only for lists |
| Sidebar | expanded (232), icon rail | item default, hover, selected, focus | Arrow/Tab through items; selected `aria-current=page` | `<nav aria-label>` | Manage section appears only for permitted roles |
| TopBar | desktop 56 | default | Tab | `<header>`, landmarks | Search, notifications, avatar menu (menu is not for critical actions) |
| BottomNav | mobile, 3-5 items | item default, selected, focus | Tab | `<nav aria-label>`, `aria-current` | 44 px items; labels always visible, not icon only |
| SessionBar | in-session top bar (surgical mode) | running, paused, ending, loading | Pause, Resume, End on fixed shortcuts, shown in UI | Unity: focus order and labels via UI Toolkit; web mirror uses `role=toolbar` | Shows title, step, timer, recording, state label; no notifications; Pause and End always visible |

## 5. Do and don't

| Do | Don't |
|---|---|
| Plain wording ("Interrupted", "Resume from last checkpoint") | Jargon or euphemism ("Oops", "Session lost") |
| Label validation status exactly as the manifest says | Write "validated" unless `clinician-reviewed` with reviewer and date |
| Show "Simulator metrics" for scores | Show "competent", "pass/fail clinically", or similar |
| Keep text at least 12 px (xs), body 14 px | Rely on tiny grey text |
