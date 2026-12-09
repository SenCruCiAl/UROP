# SurgiFlow web UI

React + TypeScript workstation UI for SurgiFlow: the content of the desktop shell, plus tablet, mobile and the
management workspace. It codes against `../contracts/` (REST API section 3, `window.surgiflow` bridge section 4b,
design tokens section 4). It contains **no medical or surgical functionality**: it browses, prepares, launches and
reviews sessions; the simulation itself runs in the Unity runtime.

## Run

```sh
npm install          # first time only
npm run dev          # http://localhost:5173 (predev regenerates tokens.css)
npm test             # vitest (jsdom)
npm run typecheck    # tsc --noEmit over src/ (tests excluded, see below)
npm run build        # prebuild regenerates tokens.css, then tsc + vite build
```

Dependency versions in `package.json` were pinned from memory without network access (installs were not allowed when
this was written). If `npm install` reports a missing version, bump to the nearest existing release.
`@testing-library/react` 16 needs `@testing-library/dom` as a peer; npm 7+ installs peers automatically.

### Useful URL switches (browser preview)

| switch | effect |
|---|---|
| `?mockError=1` | every non-auth mock API call fails, to see error states |
| `?mockEmpty=1` | mock lists come back empty, to see empty states |
| `?mockBridge=sim` | use a **simulated** desktop bridge (labelled in the top bar) so install progress, readiness and the active-session screen can be exercised |
| `?mockBridge=sim&mockCrash=1` | the simulated runtime "crashes" 5 s into a session, to see the recovery panel |

Demo accounts (fictional) are listed on the login page; any non-empty password works in mock mode.

## Structure

```
scripts/gen-tokens.mjs   ../contracts/tokens.json -> src/styles/tokens.css (Node stdlib only)
src/
  main.tsx               entry
  styles/                tokens.css (generated, tracked), global.css (focus ring, skip link, reduced motion)
  app/                   App (router), AuthContext (+ RequireAuth role guard), Preferences, Shell (layouts), useAsync
  design/                own components on CSS Modules + tokens: Button/ButtonLink/IconButton, TextField, Select,
                         Checkbox, StatusBadge, Card, DataTable, Tabs, Dialog/ConfirmDialog, Banner, Toast, ProgressBar,
                         EmptyState, ErrorState, Skeleton
  services/              api.ts (Api interface + selection), mockApi.ts + mockData.ts, httpApi.ts, bridge.ts, types.ts
  features/
    auth/                login
    dashboard/           where to go / what I was working on / what next
    catalogue/           simulation library, details, package install (routes are /library...)
    session/             preparation + readiness gate, active session (surgical mode, crash recovery)
    history/             session history, session review
    reports/             own-session totals (no scores)
    settings/            profile, display, offline packages, about/support
    ar/                  AR access entry
    manage/              /manage workspace (users, organisation, permissions, availability, content, audit, status)
    shared/              labels/formatters, status badges, AsyncView, page.module.css
```

(The catalogue folder is not called `library/` because that name collides with a Unity `Library/` ignore rule.)

### Why no component library

Components are hand-built on CSS Modules and the generated design tokens instead of MUI or similar: tokens.json is the
single source of truth shared with Unity, the dependency list stays small, and every status uses icon + text by
construction. Colours never appear outside `tokens.css` (except the dialog backdrop and toast shadow).

## Modes and layouts

- `:root` = workspace (light). `[data-mode="surgical"]` = dark charcoal, set on `<html>` only while the active-session
  screen is open. Settings can opt the workspace into following the OS dark preference (`[data-theme="dark"]`, same
  palette); the default is light.
- Desktop >= 1200 px: 232 px sidebar + top bar. Tablet 768-1199 px: collapsible icon rail. Mobile < 768 px: bottom nav
  limited to Dashboard, Sessions, Reports, AR access; starting a simulation shows a "use a desktop or supported tablet"
  notice.

## What is mocked, what needs real services

| area | browser preview | needs |
|---|---|---|
| auth, catalogue, sessions, admin | `mockApi` (in-memory, 250-700 ms latency), **dev server/tests only**: `npm run build` always uses the real backend and strips the mock and the `?mock*` URL flags | backend `/api/v1` - set `VITE_API_MODE=http` (dev) and `VITE_API_BASE_URL` (always for builds) |
| package install, readiness, launch, pause/resume/terminate, crash events | `window.surgiflow` absent -> mock that reports **"Desktop runtime not available (browser preview)"**; Start stays disabled | desktop shell preload |
| event upload (`POST /sessions/{id}/events`) | not done by the web UI | desktop shell (it receives the runtime's `event` frames) |

Gaps against the contracts, deliberately not invented:
- `usageStats` and `setAvailability` have no endpoint in contracts section 3: `httpApi` rejects them with a 501 message.
- Organisation editing and content publishing have no endpoint: shown read-only.
- `bridge.packages.remove` is not in section 4b: declared optional; "Remove" is disabled when the shell lacks it.
- Login/refresh response field names (`accessToken`, `refreshToken`) are assumed. The refresh token sits in
  `sessionStorage` until the backend issues an httpOnly cookie.

Role guards in the UI are a convenience only. The backend enforces every permission.

## Tests

`StatusBadge` (label + icon), `ConfirmDialog` (Escape/Cancel never confirm), `ReadinessGate` (Start disabled on any
failed check, no checks, or a blocking reason). Test files are excluded from `tsc` because vite/vitest typings
reference `@types/node`, which is not in the allowed dependency list; vitest still runs them.
