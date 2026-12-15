# 04 Wireframes (ASCII)

Status: proposed, 2026-11-18. Low fidelity: layout and content only. Colours and type: `Code/contracts/tokens.json`. Workspace screens use the light `workspace` mode; the active simulation uses the dark `surgical` mode. All data shown is illustrative; real screens must never show fabricated results or invented clinical values (use `--` or an empty state).

Sizes: sidebar 232 px, top bar 56 px, touch target 44 px (tokens). Status always = icon + label (`[v] Passed`, `[!] Needs attention`, `[x] Failed`, `[i] Draft`).

## Scope per device

| Screen | Desktop | Tablet | Mobile |
|---|---|---|---|
| Login | Yes | Yes | Yes |
| Dashboard | Yes | Yes (reduced) | Notifications + resume card |
| Simulation library | Yes | Yes (catalogue, anatomical viewing) | No |
| Simulation details | Yes | Yes | No |
| Session preparation | Yes | Yes (supported sims only) | No |
| Active simulation | Yes | Supported sims / AR | Supported AR access only |
| Session history | Yes | Yes | Yes |
| Session result / review | Yes | Yes | Summary only |
| Reports | Yes | Yes | Yes (read) |
| Settings | Yes | Yes | Basic |
| Management workspace | Yes | No (read-only status at most) | No |

---

## 1. Login (desktop)

```
+--------------------------------------------------------------+
|                                                              |
|                +--------------------------------+            |
|                |  [logo] SurgiFlow              |            |
|                |  Surgical training workstation |            |
|                |                                |            |
|                |  Email                         |            |
|                |  [____________________________]|            |
|                |  Password                      |            |
|                |  [____________________] [show] |            |
|                |  [x] Keep me signed in         |            |
|                |  [        Sign in        ]     |            |
|                |  Forgot password?              |            |
|                |  [i] Offline: cached sign-in   |            |
|                |      available for 7 days (TBC)|            |
|                +--------------------------------+            |
|  v1.0.0 | Simulation use only; not a clinical tool          |
+--------------------------------------------------------------+
```
Tablet: same card, full width with 24 px margins. Mobile: card fills screen; logo on top; biometric option if platform supports (later).

## 2. Dashboard (desktop)

```
+----------+---------------------------------------------------+
| [logo]   | Dashboard                    [bell 2] [avatar v]  |
| Dashboard|---------------------------------------------------|
| Library  | Resume                                            |
| History  | +-----------------------------------------------+ |
| Reports  | | [!] Interrupted session: Access cavity        | |
| Settings | | Last checkpoint 14:02 [Resume] [End session]  | |
|          | +-----------------------------------------------+ |
| -------- | Assigned to you                  Recent sessions  |
| Manage   | +---------------+ +----------------+ +----------+ |
| (admins  | | Sim card      | | Sim card       | | Table    | |
|  only)   | | [i] Draft     | | [v] Reviewed   | | 5 rows   | |
|          | | [Open]        | | [Open]         | | View all | |
|          | +---------------+ +----------------+ +----------+ |
|          | System: [v] Runtime installed  [v] Online         |
+----------+---------------------------------------------------+
```
Tablet: sidebar collapses to icon rail; cards 2 columns. Mobile: bottom nav (Home, History, Reports, More); stacked cards; only notifications, resume status and AR link.

## 3. Simulation library (desktop)

```
+----------+---------------------------------------------------+
| Sidebar  | Library                                           |
|          | [Search_____________] Region[v] Category[v] Lvl[v]|
|          |---------------------------------------------------|
|          | +-----------+ +-----------+ +-----------+         |
|          | | thumbnail | | thumbnail | | thumbnail |         |
|          | | Title     | | Title     | | Title     |         |
|          | | Region    | | Region    | | Region    |         |
|          | | [v] Clin- | | [i] Draft | | [!] Internal|       |
|          | |  ician-   | |           | |  review   |         |
|          | |  reviewed | | Installed | | Not       |         |
|          | | Installed | |           | | installed |         |
|          | +-----------+ +-----------+ +-----------+         |
|          | Showing 1-12 of 31          [<] 1 2 3 [>]         |
+----------+---------------------------------------------------+
```
Validation badge shows `validation.status` verbatim; "clinician-reviewed" also shows reviewer and date in details. Empty: "No simulations match. Clear filters." Tablet: 2-col grid + anatomical viewer tab. Mobile: not offered.

## 4. Simulation details (desktop)

```
+----------+---------------------------------------------------+
| Sidebar  | Library > Title                                   |
|          | Title                      [v] clinician-reviewed |
|          | Reviewer, date (from manifest)                    |
|          |---------------------------------------------------|
|          | [Overview][Versions][Requirements][Limitations]   |
|          | Description ...             +------------------+  |
|          | Interaction modes:          | preview image    |  |
|          |  keyboard/mouse, haptic     +------------------+  |
|          | Hardware: GPU, RAM, disk    | Version 1.2.0 v  |  |
|          | Limitations (always shown)  | Size 480 MB      |  |
|          | "Simulation performance is  | Installed: no    |  |
|          |  not a measure of clinical  | [Install]        |  |
|          |  competence."               | [Prepare session]|  |
+----------+---------------------------------------------------+
```
Install shows progress bar with bytes, Cancel; states queued/downloading/verifying/installed/failed from bridge.

## 5. Session preparation (readiness checks; never silent launch)

```
+----------+---------------------------------------------------+
| Sidebar  | Prepare: Title v1.2.0                             |
|          |---------------------------------------------------|
|          | Readiness (from window.surgiflow.readiness.check) |
|          |  [v] Runtime installed         v1.0.0             |
|          |  [v] Package verified          signature OK       |
|          |  [!] GPU driver older than 12 months (warning)    |
|          |  [v] Disk space                14 GB free         |
|          |  [x] Haptic device not found   Use mouse? [Choose]|
|          |  [v] Signed in, session can sync                  |
|          |---------------------------------------------------|
|          | Settings: Quality [High v]  Locale [en v]         |
|          |           [ ] Reduced motion                      |
|          | Any fail blocks Start until fixed or an allowed   |
|          | alternative is chosen. Warnings need acknowledge. |
|          | [Back]                      [Start session]       |
+----------+---------------------------------------------------+
```
Start is disabled while any check is `fail` and no alternative is selected. Tablet: same, single column. Mobile: not offered (AR access link only).

## 6. Active simulation (Unity surgical interface, surgical dark mode)

```
+----------------------------------------------------------------------+
| ZONE 3 session info bar: Title | Step 3/7 | 12:41 | [Recording] |   |
|                           Status: [>] Running           [Pause]      |
+----------------------------------------------------------------------+
|                                                                      |
|                                                                      |
|                  ZONE 1  viewport  (75-85% of window)                |
|                  3D scene / AR layer                                 |
|                                                                      |
|                                                                      |
+----------------------------------------------------------------------+
| ZONE 2 contextual controls (only controls relevant to this step)     |
| [Select instrument] [Depth: ----o----] [Undo step]   keys: Q W E    |
+----------------------------------------------------------------------+
```
Zone split is a proportion of window height (zone 1 75-85%, zones 2 and 3 share the rest) and may dock to the side on wide screens. Pause and exit are always visible in zone 3, never inside a nested menu.

Pause / recovery overlay:
```
+----------------------------------------------------------------------+
|                (scene dimmed, frozen)                                |
|          +----------------------------------------+                  |
|          |  [||] Paused                           |                  |
|          |  Elapsed 12:41 (timer stopped)         |                  |
|          |  [Resume]   [Settings]   [End session] |                  |
|          +----------------------------------------+                  |
+----------------------------------------------------------------------+
Recovery (after crash, rendered by the shell, not Unity):
|  [!] The simulation stopped unexpectedly.                            |
|  Last checkpoint 14:02. This session is marked "interrupted".        |
|  [Resume from last checkpoint]   [End session]                       |
```

Exit confirmation (no accidental termination: default focus on the safe action, no single-key quit):
```
+--------------------------------------------+
| End this session?                          |
| Progress so far will be saved as           |
| "aborted". It will not count as completed. |
| [Keep going]            [End session]      |
+--------------------------------------------+
```
No toasts, banners or notifications from the app during an active procedure; only the overlays above and safety-relevant messages. Tablet/AR: zone 2 becomes a 44 px touch strip; AR labels are world-space uGUI. Mobile: AR access only for supported simulations, same pause/exit rules.

## 7. Session history

```
| History        Filter: Status[v] Sim[v] Date[v]  [Export CSV]   |
| Date        Simulation   Duration  Status                 Sync  |
| 18 Nov 14:02 Access cav. 12:41     [!] Interrupted        [v]   |
| 17 Nov 10:15 Access cav. 20:03     [v] Completed          [v]   |
| 16 Nov 09:40 Access cav. 03:12     [-] Aborted            [~]   |
| Row click -> Session result.   [~] = pending upload (offline)   |
```
Mobile: list of cards, same status labels. Tablet: table with fewer columns.

## 8. Session result / review

```
| Result: Access cavity  17 Nov 10:15                              |
| [v] Completed   (interrupted/aborted sessions show their own     |
|                  label and no completion summary)                |
|------------------------------------------------------------------|
| [Summary][Timeline][Events][Notes (instructor)]                  |
| Summary: metrics reported by the simulation only; "--" if none.  |
| Timeline: step events with timestamps (from `event` frames)      |
| Disclaimer: Performance in a simulation does not establish       |
|             clinical competence.                                 |
| [Download record]  [Instructor feedback]                         |
```
Instructor sees trainees in their group; trainee sees own. Mobile: summary tab only.

## 9. Reports

```
| Reports   Range[v] Group[v] Simulation[v]    [Export]            |
| Sessions per week [bar chart + data table toggle]                |
| Completed vs interrupted vs aborted [stacked bar + table]        |
| Charts always have a table view and text summary (accessibility) |
| Report of a trainee's scores is labelled "simulator metrics".    |
```
Mobile: read-only, one chart per screen.

## 10. Settings

```
| Settings   [Account][Display][Simulation][Devices][About]        |
| Display: Text size, Reduced motion, High contrast               |
| Simulation: default quality, locale                              |
| Devices: haptic device list, test connection                    |
| About: app version, runtime version, [Check for updates]         |
| Storage: installed packages, size, [Clear cache] (confirm)       |
```

## 11. Management workspace (org_admin, content_manager; desktop only)

```
+----------+---------------------------------------------------+
| Sidebar  | Manage  [Users][Organisation][Permissions]        |
| (Manage  |         [Availability][Usage][System][Audit][Content]|
|  section)|---------------------------------------------------|
|          | Users   [Search___] Role[v] [Invite user]         |
|          | Name        Email        Role         Status      |
|          | A. Example  a@x.org      instructor   [v] Active  |
|          | Role change / disable -> ConfirmDialog, audit entry|
+----------+---------------------------------------------------+
```
Tabs:

| Tab | Content | Roles |
|---|---|---|
| Users | table, invite, role, disable | org_admin |
| Organisation | name, groups, retention settings | org_admin |
| Permissions | role matrix (read-only reference + overrides if allowed) | org_admin |
| Simulation availability | per simulation/version: enabled for org/group | org_admin, content_manager |
| Usage | sessions per sim, active users (counts only) | org_admin, instructor (own group) |
| System status | db, redis, workers health (`/admin/system`) with icon + label | org_admin |
| Audit log | time, actor, action, target; filter, export (`/admin/audit`) | org_admin |
| Content versions | versions, `validation.status`, reviewer/date, publish/withdraw | content_manager |

Every action here is also enforced server side; UI hiding is convenience only.

## Offline and error variants (all screens)

| State | Treatment |
|---|---|
| Offline | Banner "Offline. Showing data last synced at 14:02." Pending uploads show `[~] Waiting to sync` |
| Server error | ErrorState with Retry; never shows stale data as fresh |
| Empty | EmptyState with the next action |
| Loading | Skeleton, not spinner-only |
