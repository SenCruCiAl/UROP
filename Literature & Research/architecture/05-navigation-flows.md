# 05 Navigation flows

Status: proposed, 2026-11-18. Mermaid. API paths and bridge calls match `Code/contracts/README.md`. Roles: `trainee`, `instructor`, `content_manager`, `org_admin`. Session status: `created | in_progress | completed | interrupted | aborted`.

## 1. Authentication

```mermaid
flowchart TD
  A[App start] --> B{Valid refresh token stored?}
  B -- yes --> C[POST /auth/refresh]
  C -- ok --> H[Dashboard]
  C -- 401 --> L[Login screen]
  C -- network error --> D{Offline grace valid?}
  D -- yes --> E[Dashboard, offline banner, installed sims only]
  D -- no --> L
  B -- no --> L
  L --> M[POST /auth/login]
  M -- ok --> N[GET /me, load roles]
  N --> H
  M -- bad credentials --> O[Inline error, no detail on which field]
  M -- locked or disabled --> P[Account message, contact admin]
  H --> Q{Access token expires in 15 min}
  Q --> C
  H --> R[Sign out: POST /auth/logout, clear tokens]
  R --> L
```

Sign-out is blocked while a session is `in_progress` (user must pause/end first).

## 2. Launch a simulation (readiness gate, never silent launch)

```mermaid
flowchart TD
  A[Library] --> B[Simulation details]
  B --> C{Package installed at version?}
  C -- no --> D[Install flow, see diagram 5]
  D --> C
  C -- yes --> E[Session preparation screen]
  E --> F[bridge readiness.check]
  F --> G{Any check fail?}
  G -- yes --> H[Show fix or alternative; Start disabled]
  H --> F
  G -- no --> I{Any warn?}
  I -- yes --> J[User acknowledges warnings]
  I -- no --> K[Start enabled]
  J --> K
  K --> L[User clicks Start session]
  L --> M[POST /sessions]
  M -- fail, offline --> N[Create local session id, mark pending sync]
  M -- ok --> O[bridge session.launch]
  N --> O
  O --> P[Shell spawns Unity, hello with token within 10 s]
  P -- no hello --> Q[Kill, show launch error, session aborted]
  P -- ok --> R[welcome sent, state loading, ready]
  R --> S[Active simulation]
```

The shell never launches Unity without an explicit user action on the preparation screen.

## 3. Crash and recovery

```mermaid
flowchart TD
  A[Active simulation] --> B{Signal}
  B -- process exits, no ended --> C[Interrupted]
  B -- no heartbeat 5 s --> D[Kill process]
  D --> C
  B -- shell crash --> E[Next start: journal shows in_progress]
  E --> C
  C --> F[Keep last checkpoint, session status interrupted]
  F --> G[Shell recovery dialog]
  G --> H{User choice}
  H -- Resume from last checkpoint --> I[session.launch resume=true, welcome with resumeFrom]
  I --> A
  H -- End session --> J[POST /sessions/id/end status interrupted]
  J --> K[Session history shows Interrupted]
  H -- Dismiss / later --> L[Stays interrupted, resumable until checkpoint expires per policy]
  C -. never .-> X[Mark completed]
```

Rules: an interrupted session is never silently changed to completed; resumed sessions keep the same sessionId and record the gap.

## 4. Interrupted vs completed vs aborted

```mermaid
flowchart TD
  A[Active simulation] --> B{How did it stop?}
  B -- ended status completed --> C[Completed: summary shown, simulator metrics only]
  B -- user chose End session, ended status aborted --> D[Aborted: no completion summary]
  B -- crash, hang, power loss, shell exit w/o ended --> E[Interrupted: checkpoint kept]
  C --> F[POST /sessions/id/end completed]
  D --> G[POST /sessions/id/end aborted]
  E --> H[POST /sessions/id/end interrupted, only after user decision or timeout policy]
  F --> R[Session result with completed label]
  G --> S[Session result with aborted label]
  H --> T[Session result with interrupted label]
  E --> U[Resume possible]
```

Each outcome has its own icon and text label (never colour alone). No fabricated metrics for aborted or interrupted sessions: show only what was recorded.

## 5. Package install and update

```mermaid
flowchart TD
  A[Install or Update clicked] --> B[GET manifest and manifest.sig]
  B --> C{Signature valid against bundled public key?}
  C -- no --> X[Fail: untrusted package, nothing installed]
  C -- yes --> D[Diff files vs cache objects by sha256]
  D --> E[Download missing objects with Range, state downloading]
  E --> F{Network lost?}
  F -- yes --> G[Pause, keep partial; retry or resume later]
  G --> E
  F -- no --> H[state verifying: check sha256 and size per file]
  H --> I{All match, no extra files, no path escape?}
  I -- no --> Y[Fail: delete bad object after user-visible error]
  I -- yes --> J[Assemble packages/id/version from objects]
  J --> K[state installed]
  K --> L[Old version kept until user removes or policy prunes]
  A2[App update available] --> M{Session active?}
  M -- yes --> N[Defer until exit]
  M -- no --> O[Download signed installer, apply on restart]
```

## 6. Management

```mermaid
flowchart TD
  A[Manage menu] --> B{Role?}
  B -- org_admin --> C[Users, Organisation, Permissions, Availability, Usage, System, Audit]
  B -- content_manager --> D[Availability, Content versions]
  B -- instructor --> E[Usage for own group only]
  B -- trainee --> X[No Manage menu; direct URL returns 403 page]
  C --> F[Edit user role]
  F --> G[ConfirmDialog states the effect]
  G --> H[PATCH /admin/users/id]
  H --> I[Audit entry written server side]
  D --> J[Change validation status or publish version]
  J --> G
  J --> K{Status clinician-reviewed?}
  K -- needs reviewer and date --> L[Reject if missing]
```

## 7. Role-based route access

UI routes only hide navigation; the backend enforces every admin route.

```mermaid
flowchart LR
  subgraph Routes
    R1[/dashboard/]
    R2[/library, /library/:id/]
    R3[/prepare/:id, /session/active/]
    R4[/history, /history/:id/]
    R5[/reports/]
    R6[/settings/]
    R7[/manage/users, /manage/organisation, /manage/permissions/]
    R8[/manage/availability/]
    R9[/manage/usage/]
    R10[/manage/system, /manage/audit/]
    R11[/manage/content/]
  end
  T[trainee] --> R1 & R2 & R3 & R4 & R5 & R6
  I[instructor] --> R1 & R2 & R3 & R4 & R5 & R6 & R9
  C[content_manager] --> R1 & R2 & R5 & R6 & R8 & R11
  O[org_admin] --> R1 & R2 & R3 & R4 & R5 & R6 & R7 & R8 & R9 & R10
```

| Route | trainee | instructor | content_manager | org_admin |
|---|---|---|---|---|
| dashboard, library, settings | yes | yes | yes | yes |
| prepare, active session, own history | yes | yes | no (no training use proposed; confirm) | yes |
| History of others | no | own group | no | yes |
| Reports | own | own group | content-level only | org |
| manage users/org/permissions | no | no | no | yes |
| manage availability | no | no | yes | yes |
| manage usage | no | own group | no | yes |
| manage system, audit | no | no | no | yes |
| manage content versions | no | no | yes | no (view only, proposed) |

The matrix is a proposal; the contract fixes only the role names and that admin routes are server-enforced. Confirm with the product owner.
