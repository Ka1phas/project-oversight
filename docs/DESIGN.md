# Design Document — Oversight

Personal project & task oversight app. Documents, plans and orders projects and todos
(home tasks, programming projects, hobbies), tracks status and progress, and visualizes
everything. Built iteratively: this document is the spec; each phase below is built and
reviewed before the next begins.

- **Status:** draft, under review
- **Stack (fixed by scaffold):** FastAPI backend (`apps/api`), TanStack Start frontend
  (`apps/web`: TanStack Router + Query, Vite, Tailwind), Postgres via `packages/py/db`
  (SQLModel + SQLAlchemy async + Alembic), NX + bun/uv workspaces.

---

## 1. Vision

A single place to:

- **Document, plan and order projects and todos** — home tasks, programming projects,
  hobby activities; anything with a status and further todos.
- **Visualize and categorize** projects and tasks (kanban board, list/table, calendar).
- **Document recurring activities** — both repeating tasks and habit-style tracking.
- **Connect to a calendar** (Apple Calendar) to plan activities.
- **Save notes and comment on progress** per project/task.
- **Link knowledge sources** and **document instructions** for tasks.
- **Bilingual UI**: English (default) and German.
- **Multi-user-ready**: personal use in v1, but designed so multi-user can be added
  without schema migrations.

## 2. Decisions (agreed)

| Topic | Decision |
|---|---|
| Primary user | Single user in v1; multi-user-ready schema from day one |
| Calendar | Apple Calendar via CalDAV — **one-way push** (app → iCloud), single user-picked calendar, `scheduled_at` only, series as native RRULE events (issue #10); built in phase 3 |
| Recurring | Both: repeating tasks (auto-generated instances) and habit tracking |
| Bilingual | UI chrome only (en/de); user content stays in the language it was written in |
| v1 views | Kanban board, list/table, calendar view (internal dates, no provider sync yet) |
| AuthN (later) | Delegate to the Mistral Apps platform gateway identity, not a custom login |

## 3. Phases

| Phase | Scope | Depends on | Status |
|---|---|---|---|
| **1 — Core** | Users (seeded), projects, categories, tasks, notes, links, i18n foundation, projects list, project kanban board, global task list, calendar view of scheduled/due tasks, settings (language) | — | ✅ implemented |
| **2 — Recurring & habits** | Repeating tasks with auto-generated instances, habits with check-ins and streaks | Phase 1 | ✅ implemented |
| **2.5 — Quality of life** | Habit editing, note-delete/link-edit UI, quick capture on `/today`, dark-mode toggle, calendar week view, search, project archive filter, project grouping by category, JSON export, project images | Phase 2 | ✅ implemented (batches A, B, C) |
| **3 — Apple Calendar sync** | CalDAV connection, one-way push of scheduled tasks to a single iCloud Calendar | Phase 1 (phase 2 for recurring-event mapping) | ✅ implemented — 3a connection, 3b push sync, automatic sync + tombstones (issues #7/#9), series sync via RRULE (issue #10) |
| **4 — Multi-user** | Wire `owner_id` to platform gateway identity; accounts and per-user data isolation | Phase 1 | later |

Phases 1 and 2 are implemented. Everything below marks its phase where relevant.

---

## 4. Data model

Conventions: SQLModel models in `packages/py/db`, Alembic migrations, async sessions.
**Every user-data table carries `owner_id`** (multi-user-ready). In v1 a single default
user is seeded and all queries are scoped through a `current_user` FastAPI dependency
that returns it — phase 4 swaps the dependency's implementation, not the schema.

### 4.1 `users`
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| email | str, nullable | null in v1; filled in phase 4 |
| display_name | str | |
| locale | str | `en` (default) or `de` |
| created_at | timestamptz | |

### 4.2 `categories` — categorize projects and tasks
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| owner_id | UUID FK users | indexed |
| name | str | unique per owner |
| color | str | hex, for UI chips |
| created_at | timestamptz | |

### 4.3 `projects`
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| owner_id | UUID FK users | indexed |
| category_id | UUID FK categories, nullable | |
| name | str | |
| description | text (markdown), nullable | |
| status | enum | `active` / `on_hold` / `completed` / `archived` |
| color | str, nullable | hex, UI accent |
| position | float | manual ordering in lists (fractional indexing) |
| image / image_mime | BYTEA / str, nullable | phase 2.5 R10: project picture, client-side downscaled before upload; never in JSON responses — `has_image` flag in `ProjectOut`, bytes via `GET /api/projects/{id}/image`, base64 in the export |
| created_at / updated_at | timestamptz | |
| deleted_at | timestamptz, nullable | issue #13: trash stamp — set on soft delete, hides the project and its whole package |

### 4.4 `tasks`
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| owner_id | UUID FK users | indexed |
| project_id | UUID FK projects, nullable | null = standalone todo |
| category_id | UUID FK categories, nullable | overrides project category |
| title | str | |
| description | text (markdown), nullable | what it is |
| instructions | text (markdown), nullable | how to do it (step-by-step) |
| status | enum | `backlog` / `todo` / `in_progress` / `on_hold` / `done` — the kanban columns |
| priority | enum | `none` / `low` / `medium` / `high` |
| position | float | ordering within a status column (fractional indexing for drag-and-drop) |
| due_date | date, nullable | deadline |
| scheduled_at | timestamptz, nullable | planned moment — feeds the calendar view and phase-3 sync |
| recurrence_rule_id | UUID FK recurrence_rules, nullable | phase 2 |
| recurrence_parent_id | UUID FK tasks, nullable | phase 2: instance generated from a recurring task |
| parent_id | UUID FK tasks (ON DELETE CASCADE), nullable, indexed | issue #12: subtask — checklist item living only in the parent's detail view |
| calendar_event_uid / calendar_etag / calendar_synced_at | str / str / timestamptz, nullable | phase 3b: CalDAV sync identity; `calendar_synced_at` holds the task's `updated_at` at the last successful push (change detection — sync skips tasks whose `updated_at` has not moved past it, after verifying the event still exists unmodified via GET) |
| created_at / updated_at / completed_at | timestamptz | |
| duration_minutes | int, nullable | issue #8: own event duration for the calendar sync; NULL = default (1 h timed, all-day ignores it); series instances inherit it from the template |
| deleted_at | timestamptz, nullable | issue #13: trash stamp — set on soft delete; tasks of a trashed project hide via the parent chain without their own stamp |

### 4.5 `notes` — progress comments and standalone notes
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| owner_id | UUID FK users | indexed |
| project_id | UUID FK projects, nullable | |
| task_id | UUID FK tasks, nullable | |
| body | text (markdown) | progress comments live here |
| created_at / updated_at | timestamptz | |
| deleted_at | timestamptz, nullable | issue #13: trash stamp — set on soft delete; notes of a trashed project/task hide via the parent chain |

A note with both parents null is a standalone note. Notes are append-oriented:
commenting on progress = adding notes to a task/project.

### 4.6 `links` — knowledge sources
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| owner_id | UUID FK users | indexed |
| project_id / task_id | UUID FK, nullable | attach to either |
| url | str | |
| title | str, nullable | defaults to URL host |
| note | str, nullable | why this link matters |
| created_at | timestamptz | |

### 4.7 `recurrence_rules` (phase 2)
| Column | Type | Notes |
|---|---|---|
| id | UUID PK | |
| owner_id | UUID FK users | |
| rrule | str | RFC 5545 recurrence rule, e.g. `FREQ=WEEKLY;BYDAY=MO,WE` |
| start_date | date | first occurrence |
| end_date / count | nullable | optional bound |

Repeating task = a `tasks` row with `recurrence_rule_id`. Completing an instance
spawns the next occurrence (new `tasks` row with `recurrence_parent_id` set);
the template task stays in `backlog` and is not shown on boards directly.

### 4.8 `habits` + `habit_entries` (phase 2)
`habits`: id, owner_id, name, description, rrule (schedule), color, archived_at.
`habit_entries`: id, habit_id, entry_date, status (`done` / `skipped`), note, created_at.
Streaks and completion rates are computed from entries, not stored.

### 4.9 `calendar_connections` (phase 3a)
One row per owner (unique `owner_id`): `username` (Apple ID — an identifier,
stays readable), `password_encrypted` (AES-GCM token, **never plaintext** — the
key is the `CALDAV_CREDENTIAL_KEY` setting / workspace secret, not in the DB),
`calendar_url`, `calendar_displayname`, `utc_offset_minutes` (issue #7: the
client's JS getTimezoneOffset() from the last manual sync, reused by automatic
runs for all-day local days), created_at/updated_at.

### 4.10 `calendar_tombstones` (issue #9)
Event identities of hard-deleted tasks: `owner_id`, `calendar_event_uid`,
created_at. The trash purge records a tombstone before removing a task row that
still carries a CalDAV identity; the next sync deletes the event and removes
the tombstone. Failed deletions keep the tombstone for retry.

### 4.11 `task_dependencies` (issue #15)
"Blocked by" edges: `task_id` → `blocked_by_id` (both FK tasks, ON DELETE
CASCADE), unique pair, created_at. The block is dynamic — a blocker only
blocks while visible and not done; hard deletes cascade the edges away.

---

## 5. API design

FastAPI routers auto-discovered from `apps/api/src/api/routers/api/**`. All routes
under `/api`. The web app consumes them via the OpenAPI-generated client
(`bunx nx run fastapi-tanstack-start:gen-types` after any API change) + TanStack Query.

All list endpoints are owner-scoped and support pagination (`limit`/`offset`, defaults
50/0). Errors return machine-readable codes; the frontend maps codes to localized
messages (see §7).

### Phase 1
| Endpoint | Purpose |
|---|---|
| `GET /api/me` | current user (v1: the seeded default user) |
| `GET/POST /api/projects`, `GET/PATCH/DELETE /api/projects/{id}` | project CRUD; list filters: `status`, `category_id` |
| `GET/POST /api/categories`, `PATCH/DELETE /api/categories/{id}` | category CRUD |
| `GET/POST /api/tasks`, `GET/PATCH/DELETE /api/tasks/{id}` | task CRUD; list filters: `project_id`, `status`, `category_id`, `priority`, `due_before/after`, `scheduled_before/after` |
| `PATCH /api/tasks/{id}/position` | kanban move: `{status, position}` — called on drag-and-drop |
| `GET/POST /api/tasks/{id}/notes`, `PATCH/DELETE /api/notes/{id}` | progress comments |
| `GET/POST /api/tasks/{id}/subtasks` | issue #12: subtask checklist — list and create (title only; project/category inherited, one level enforced) |
| `GET/POST /api/tasks/{id}/dependencies`, `DELETE /api/tasks/{id}/dependencies/{blocked_by_id}` | issue #15: dependency edges — list both directions, add (self/duplicate/cycle/subtask guards), remove |
| `GET /api/trash`, `POST /api/trash/{kind}/{id}/restore` | issue #13: trash list (purges rows older than 30 days on read) and restore; `kind` is `project`/`task`/`note`. The `DELETE` endpoints above are soft deletes since issue #13 |
| `GET /api/export`, `POST /api/import` | data backup (phase 2.5 R8) and restore (issue #14): the export dumps every table unpaginated + owner-scoped, images base64-encoded; the import accepts exactly that format into an **empty instance** — refuses while any data exists, validates every row up front with a problem report, and inserts everything in **one transaction** (all-or-nothing); trash stamps (`deleted_at`) are restored 1:1 |
| `GET/POST /api/links`, `PATCH/DELETE /api/links/{id}` | knowledge links; list filters: `project_id`, `task_id` |
| `GET /api/calendar?from&to` | tasks with `scheduled_at`/`due_date` in range — feeds the calendar view |

### Phase 2 (implemented)
| Endpoint | Purpose |
|---|---|
| `PUT /api/tasks/{id}/recurrence` | attach/replace a rule (body: `rrule`, `start_date`, `end_date?`, `count?`); parks the task as template in `backlog` and spawns the first instance if the series has none |
| `DELETE /api/tasks/{id}/recurrence` | stop the series; existing instances become one-off tasks |
| `GET /api/recurrence-rules/{id}` | read a rule (display/re-edit in the task detail) |
| `POST /api/tasks/{id}/complete` | complete + spawn next instance; returns `{task, spawned}` |
| `GET /api/tasks?include_templates=true` | list including series templates (default hides them) |
| `GET/POST /api/habits`, `GET/PATCH/DELETE /api/habits/{id}` | habit CRUD; PATCH `archived` archives |
| `GET/POST /api/habits/{id}/entries` | list check-ins / upsert a day (`entry_date`, `status` done\|skipped, `note?`) |
| `DELETE /api/habit-entries/{id}` | delete a check-in |
| `GET /api/habits/{id}/stats` | `current_streak`, `longest_streak`, `done_last_30_days`, `completion_rate_30d`, `total_entries` |

Implementation notes (deviations and simplifications vs. the original sketch):

- **Spawn is centralized server-side**: any transition of a task to `done` — the
  status select, a kanban drop into the done column, or `POST .../complete` —
  spawns the next instance. New instances start in `todo` with the occurrence in
  `scheduled_at`, copied from the template.
- **Rule management lives on the task** (`PUT/DELETE .../recurrence`) instead of
  standalone rule CRUD; `GET /api/recurrence-rules/{id}` exists for display.
- **The UI edits presets, not free-form RFC 5545**: daily, weekly on chosen
  weekdays, monthly on a day of month (`src/lib/recurrence.ts` builds and parses
  the rule strings). Hand-written rules still work via the API.
- **Streak definitions** (in `db/accessors/habit_entries.py`): current streak =
  consecutive `done` days counted back from today (or yesterday when today is
  open); longest streak = longest run of consecutive `done` days; completion
  rate = `done` entries in the last 30 days / 30. A `skipped` or missing day
  breaks a streak. Check-in is an upsert per habit and day.
- **Habit UI** covers create, edit (name, description, color, schedule preset —
  phase 2.5 R1), check-in, stats, 14-day history, archive, delete.

### Today view (added after phase 2)
`GET /api/today?date=<local today>&utc_offset=<JS getTimezoneOffset()>` aggregates
the day: open non-template tasks partitioned into `overdue` (due before today),
`scheduled_today` (scheduled_at on the user's local day) and `due_today` (due_date
== today) — each task in at most one group, in that priority order — plus active
habits whose rule occurs on the date, each with that day's check-in entry. The
client sends its local date and UTC offset so "today" is the user's day, not the
server's. Habit rules are evaluated with dtstart = the habit's creation day
(habits have no explicit start column; irrelevant for the interval-1 presets the
UI builds). Rendered at `/today`, first nav item, and the landing page (`/`
redirects there; `/projects` opted out via `staticData: { landing: false }`).

### Time-optional plannings (added with the today view)
`tasks.scheduled_all_day` (bool, default false) marks plannings without a time.
The client stores all-day plannings as the user's **local midnight** and sends
the flag; the today view and the calendar (`GET /api/calendar` also takes
`utc_offset`) compare local days, so all-day and timed plannings land on the
correct day in any timezone. The task detail edits date + optional time
(`src/lib/dates.ts` `combineScheduled`/`splitScheduled`); the today view shows
"all-day" instead of a time. Series instances inherit the template's flag.

### Phase 2.5 — quality-of-life batch (collected before phase 3)

Ten requirements, fixed in design review, built in three batches (each its own
branch + PR per the AGENTS.md workflow), in order **A → B → C**:

| # | Requirement | Batch | Status | Notes |
|---|---|---|---|---|
| R1 | **Habit editing** — name and schedule (rrule) editable in the UI | A | ✅ implemented | `PATCH /api/habits/{id}` exists; rhythm changes apply to the **future only** — check-in history and streaks are facts and stay untouched; rule dtstart remains the habit's creation day; custom rules the presets cannot parse stay read-only |
| R2 | **Note delete & link edit in the UI** | A | ✅ implemented | buttons wired to the existing `DELETE /api/notes/{id}` and `PATCH /api/links/{id}`; shared `LinkList` component (inline edit + delete) replaces the duplicated lists |
| R3 | **Quick capture on `/today`** — inline form to create a task without leaving the page | A | ✅ implemented | title required; optional project; when: due today / scheduled today (all-day) / no date (backlog) |
| R4 | **Calendar week view** — month/week toggle on `/calendar` | B | ✅ implemented | Monday-first week grid (`weekGrid` in `src/lib/dates.ts`); reuses `GET /api/calendar` with a 7-day range; week navigation ±7 days |
| R5 | **Search** across tasks (title/description), projects (name/description) and notes (body) | B | ✅ implemented | `GET /api/search?q=` — ILIKE substring, wildcards escaped, series templates hidden (instances found instead); `/search` page groups results by type; task/note hits open the task detail, project hits navigate to the project |
| R6 | **Project archive filter** — hide/show archived + completed projects on `/projects` | B | ✅ implemented | toggle button on `/projects`; completed + archived hidden by default (client-side filter over the unfiltered list) |
| R7 | **Dark-mode toggle** — light/dark/system in settings | A | ✅ implemented | `dark:` classes key off a `.dark` class on `<html>` (`@custom-variant dark`); choice persisted in a `theme` cookie, applied pre-paint by an inline init script; "system" follows `prefers-color-scheme` |
| R8 | **Data export** — JSON backup of all user data on demand | C | ✅ implemented | `GET /api/export` — every table unpaginated + owner-scoped, templates and archived rows included, project images base64-encoded; download button in settings (`oversight-export-<date>.json`) |
| R9 | **Project grouping by category** on `/projects` | B | ✅ implemented | `groupProjectsByCategory` in `src/lib/projects.ts`; groups follow the categories' name order, uncategorized last; projects with a deleted category fall into uncategorized |
| R10 | **Project images** — upload per project, shown as thumbnail in the overview and in the detail view | C | ✅ implemented | client-side downscale (max 1024 px, WebP with JPEG fallback, quality 0.85) via canvas before upload; `projects.image` BYTEA + `image_mime` (migration `60fbe0f04969`); `PUT/GET/DELETE /api/projects/{id}/image` (raw bytes, mime whitelist jpeg/png/webp, 5 MB limit); `has_image` flag in `ProjectOut`; thumbnail on the project card, full image on the detail page; upload/remove in `ProjectForm` via the styled `ImagePicker` (hidden native input + app button + translated status text, issue #16 — the native browser file chrome is never shown) |

**Batches:** A = R1, R2, R3, R7 (UI completion) · B = R4, R5, R6, R9 (views &
orientation) · C = R8, R10 (data & media).

Batch A implementation notes:

- **Habit create/edit share one `HabitForm` modal** (presets daily/weekly/monthly,
  built and parsed by `src/lib/recurrence.ts`); the habits page keeps only list +
  cards, the card gained an edit button.
- **All task and habit mutations now also invalidate the `today` query** — before
  batch A, check-ins and task changes did not refresh the today view (the query
  key `["today", date]` matched no invalidation prefix).

Batch B implementation notes:

- **Search endpoint** `GET /api/search?q=&limit=` returns compact
  `{tasks, projects, notes}` groups (id + title/name/body + status/parent refs).
  Matching is ILIKE with the user's `%`/`_` escaped (`db/accessors/_ilike.py`);
  no full-text index. Series templates are excluded like in every list.
- **Week view** shares the month view's day-cell rendering; only the day set,
  title, navigation step and empty text differ.

Batch C implementation notes:

- **Export** (`apps/api/src/api/routers/api/app/export.py`): each table accessor
  gained an unpaginated `list_all_*` read for the export; habits and rules
  already had unpaginated lists. Projects serialize via `model_dump` with
  `image` excluded and re-added as `image_base64`.
- **Image upload bypasses the generated JSON client** (raw bytes — the generated
  type is `body?: never`): `src/lib/images.ts` uses plain fetch against the same
  `VITE_API_URL` base; `<img>` tags point at `projectImageUrl(id)` directly and
  rely on the API's `Cache-Control`. The canvas downscale itself is not
  unit-tested (no canvas in jsdom); the pure `fitDimensions` geometry is.

### Phase 3 (Apple Calendar)
| Endpoint | Purpose |
|---|---|
| `GET/POST/DELETE /api/calendar/connection` | connection status / save (verifies credentials against the chosen calendar, stores the password AES-GCM-encrypted) / remove; status never returns the password |
| `POST /api/calendar/connection/discover` | validate credentials transiently and list the account's calendars (for the picker); nothing stored |
| `POST /api/calendar/sync` | one-way push: app → iCloud (phase 3b, built); takes `utc_offset` for all-day local days; returns a per-run report `{created, updated, unchanged, deleted, failed, errors[]}`; tasks carry `calendar_event_uid`/`calendar_etag`/`calendar_synced_at` |

### Phase 4
| Endpoint | Purpose |
|---|---|
| `GET /api/me` | now resolves the gateway identity headers instead of the default user |

---

## 6. Frontend — screens & components

File-based routes in `apps/web/src/routes/`. A pathless layout route (`_app.tsx`) provides
the header/nav + language switcher. Server state via TanStack Query against the
generated client; optimistic updates for task moves and check-ins.

| Route | Screen | Key components |
|---|---|---|
| `/` | redirects to `/today` (the today view claims the landing page) | — |
| `/today` | the aggregated day: overdue, scheduled, due tasks + due habits with check-in, plus quick capture (create a task due/scheduled today or undated) | section lists, compact habit rows with done/skipped buttons, quick-capture form, click → task detail |
| `/projects` | project list grouped by category (uncategorized last), create project, toggle to show/hide completed + archived, image thumbnails on cards | `ProjectCard` (image, name, status chip, category chip, progress), `ProjectForm` (with image upload), category group headings |
| `/projects/$projectId` | project detail with its image | header (status, category, links, notes), **`KanbanBoard`** (5 status columns — backlog, todo, in_progress, on_hold, done — drag-and-drop via fractional `position`), `TaskCard`, `TaskDetail` drawer (description, instructions, recurrence section, notes thread, links), `NoteComposer`, `LinkList` |
| `/tasks` | global task list/table | filter bar (status, project, category, priority, due range), series-template toggle, sortable table, inline status change |
| `/calendar` | month **and week** calendar of scheduled/due tasks (toggle in the header) | `CalendarGrid`, day cell with task chips, click → task detail |
| `/search` | substring search across tasks, projects, notes; results grouped by type | search form, result rows (task/note → task detail, project → project page) |
| `/habits` | habit list + today check-in; create/edit in the `HabitForm` modal | `HabitCard` with streak, 30-day rate, 14-day history, done/skipped check-in, edit/archive/delete |
| `/settings` | language switch (en/de), theme switch (light/dark/system), category management, Apple Calendar connection + sync button with report (phase 3a/3b), JSON data export + import (issue #14); phase 4: account | `LocaleSwitcher`, theme radio group, `CalendarConnection`, export button, `ImportButton` |
| `/trash` | issue #13: trash view — soft-deleted projects/tasks/notes with restore buttons and final-deletion dates; own view so a full trash never floods the settings | `TrashList` |

Theming (phase 2.5 R7): `dark:` Tailwind variants key off a `.dark` class on
`<html>` (`@custom-variant dark` in `index.css`), not the media query. The choice
lives in a `theme` cookie (default `system`); an inline init script in the root
document applies it before first paint, and `ThemeProvider` (`src/theme.tsx`)
adopts it on mount and follows `prefers-color-scheme` changes while set to
`system`.

Drag-and-drop: on drop, compute the new fractional `position` between neighbors and
call `PATCH /api/tasks/{id}/position` with an optimistic TanStack Query update.

---

## 7. i18n design (bilingual UI)

- Dictionaries: `apps/web/src/i18n/en.ts` and `de.ts`, typed from the `en` shape so
  missing German keys are a compile error. A `useT()` hook returns `t(key)`.
- Locale stored in a `locale` cookie (default `en`), switched in the header/settings;
  the root document's `lang` attribute follows it (the scaffold already renders
  `lang`/`dir` from root texts — build on that plumbing).
- Dates, times and numbers formatted with `Intl.*` using the active locale; timestamps
  stored in UTC, displayed in the browser's timezone.
- Backend returns error **codes**, never localized strings; the frontend dictionary
  maps codes to messages.
- User content (project names, notes, instructions) is not translated — it stays in
  the language it was written in.

---

## 8. Phase 3 — Apple Calendar (CalDAV) design notes

Decided in design review (§11.8): **one-way push** — Oversight is the master,
events are edited in the app, never in iCloud. Nothing is read back.

- iCloud CalDAV endpoint: `https://caldav.icloud.com`; auth with Apple ID + an
  **app-specific password** (Apple requires this for CalDAV).
- **Single target calendar**: at connection setup, discover the account's
  calendars (`PROPFIND` principal → calendar-home) and let the user pick one;
  the chosen calendar URL is stored with the connection.
- **Scope**: only open (not done) tasks with `scheduled_at` are synced.
  `due_date`-only tasks are not synced. Series — templates and their
  instances — are excluded for now (later: `VEVENT` with `RRULE`).
- Mapping: a task ↔ one `VEVENT` (`UID` in `calendar_event_uid`, etag in
  `calendar_etag` — columns added with the phase-3 migration). All-day
  plannings (`scheduled_all_day`) map to `DTSTART;VALUE=DATE`, timed plannings
  to a UTC `DATE-TIME`.
- Sync is **push-only** (`POST /api/calendar/sync`, triggered from settings):
  create missing events, update changed ones (via etag), delete events whose
  task was completed, rescheduled away, or deleted. The app is the master:
  external edits in iCloud are overwritten on the next sync, externally
  deleted events are recreated.
- First version: manual sync on demand; periodic/background sync later.
- Credentials live in the app's secrets store (the scaffold has
  `MISTRAL_SECRETS_ENABLED`), never in Postgres plaintext.

Phase 3a implementation notes (connection setup, built):

- **Password storage**: workspace secrets are read-only at runtime (no write
  API), so a password entered in the UI cannot be written there. It is stored
  in Postgres as an AES-GCM token instead (`calendar/_crypto.py`); the key is
  the `CALDAV_CREDENTIAL_KEY` setting (`packages/py/env/src/env/caldav.py`) —
  local `.env` wins, on Mistral Apps the workspace secret of the same name.
  This satisfies "never plaintext in Postgres" while keeping the UI flow.
- **CalDAV client** (`calendar/_caldav.py`): minimal async httpx client, three
  PROPFIND steps (current-user-principal → calendar-home-set → collections,
  Depth 0/0/1), local-name XML parsing, Basic auth, redirect-following.
  Errors carry machine-readable codes (`invalid_credentials`,
  `connection_failed`, `discovery_failed`, `no_calendars`).
- **Routing**: `calendar.py` became the `calendar/` package — `route.py` keeps
  the calendar view at `/api/calendar`, `connection.py` serves
  `/api/calendar/connection` (the file router maps the directory tree to URLs).
- **Tests**: discovery runs against an httpx `MockTransport` with canned
  PROPFIND XML (no real iCloud in tests); router tests monkeypatch the network
  functions and exercise storage, encryption at rest and error mapping against
  the real scratch Postgres.

Phase 3b implementation notes (push sync + sync button, built):

- **Change detection**: `calendar_synced_at` = the task's `updated_at` at the
  last successful push. Unchanged tasks are still verified with a GET (etag
  compare) before being skipped — the app is the master, so externally changed
  or deleted events are re-pushed (etag conflict → unconditional re-PUT).
- **Sync state writes never touch `updated_at`** (`save_sync_state`), otherwise
  every task would look dirty after each sync.
- **Deletes**: events of tasks that are no longer syncable (completed,
  unscheduled, trashed) are deleted and their identity cleared. Hard-deleted
  tasks (the 30-day purge) are covered by tombstones (issue #9, see below).
  Only events whose identity the app recorded are ever deleted, so foreign
  events on the same calendar are never touched.
- **VEVENT**: `UID` = stored uuid, `DTSTAMP` = now UTC, all-day →
  `DTSTART;VALUE=DATE` on the user's local day (client sends
  `getTimezoneOffset()`), timed → UTC `DATE-TIME`; `SUMMARY` = title,
  `DESCRIPTION` = description when present, RFC 5545 escaping; lines are not
  folded (v1 simplification). Creates send `If-None-Match: *`, updates
  `If-Match: <etag>`.
- **DTEND is mandatory**: iCloud refuses PUTs of events without `DTEND`
  (404/403 — documented in the caldav library's iCloud compatibility hints,
  verified live). Timed plannings get the task's own `duration_minutes`
  (issue #8) or the one-hour default; all-day plannings end on the next day
  (`DTEND` is non-inclusive per RFC 5545) and ignore the duration.
- **UI**: the sync button lives in the connected state of the settings calendar
  section (3c merged into 3b so the feature is testable end-to-end); the report
  shows created/updated/unchanged/deleted/failed plus per-task error codes.

### Trash (issue #13, implemented)

- **Soft delete**: `DELETE /api/projects/{id}`, `/api/tasks/{id}`, `/api/notes/{id}`
  stamp `deleted_at` instead of removing the row; `updated_at` stays untouched.
  Habits and categories keep their previous behavior (habit delete stays a hard
  delete with entry cascade; categories are not trashable).
- **Package semantics**: a trashed project hides its tasks, notes and links via
  the parent chain (correlated NOT EXISTS expressions in
  `packages/py/db/src/db/accessors/_visibility.py`) — they carry no stamp of
  their own. Restoring the project brings the whole package back; an
  individually stamped child keeps its stamp and stays hidden.
- **Trash list** (`GET /api/trash`): stamped rows whose parent chain is currently
  intact, so every listed row restores effectively. Rows stamped under an
  already-trashed parent appear once the parent is restored. Purges rows older
  than 30 days on every read; a startup hook (`lifespan/startup/trash_purge.py`)
  purges on API start too.
- **Purge** (`db/accessors/trash.py::purge_expired`): hard-deletes expired rows
  plus their package (expired project → its tasks, notes, links; expired task →
  its notes, links), children first so ON DELETE SET NULL never fires mid-purge.
  Runs across all owners. Recurrence rules orphaned by a purged template are a
  known limitation (same as the previous hard delete).
- **Sync**: trashed tasks leave `list_syncable_tasks` (own stamp or trashed
  project) but stay in `list_synced_tasks`, so the next sync deletes their
  calendar events and clears the identity; a restored task is re-created on the
  next sync. The purge additionally records tombstones (issue #9) for purged
  tasks that still carry an event identity.
- **Export** still includes trashed rows (a backup is complete); the import
  (issue #14) decides how to treat them.
- **UI**: own `/trash` view (nav entry) with the `TrashList` component — restore
  buttons and the final-deletion date per row. Delete buttons in the project
  page and task detail use the shared `dangerButtonClass` and close/navigate
  before the mutation runs (the detail query would 404 on the invalidation
  refetch while still mounted).

### Dependencies (issue #15, implemented)

- **Model**: `task_dependencies` edges (`task_id` blocked-by `blocked_by_id`,
  unique pair, both FKs ON DELETE CASCADE). Subtasks never take part (API
  guard `dependency_subtask`); self-edges, duplicates and cycles are rejected
  (`dependency_self`, `dependency_exists`, `dependency_cycle` — BFS over the
  edge graph when adding).
- **Dynamic semantics** (design review): an edge only blocks while the blocker
  is visible and not done — done or trashed blockers stop blocking without
  deleting the edge, so reopening/restoring a blocker re-blocks; the purge
  cascades the edges away. `TaskOut.blocked_by` carries the active blocker
  titles, attached in the tasks list, task detail and today endpoints via one
  aggregated query (`_blocked.py` + `blocked_titles_map`).
- **UI**: amber `BlockedBadge` in the tasks list and today rows (blocker titles
  as tooltip); a dependencies section in the task detail (blocked-by list with
  status + remove, read-only blocking list, add-blocker select over all other
  tasks) and an inline warning when "done" is chosen while blocked. Kanban and
  calendar badges are a possible follow-up; confirm-dialogs on every done
  action were explicitly deferred.
- **Export** includes the edges (`task_dependencies` key); the import
  (issue #14) decides how to restore them.

### Subtasks (issue #12, implemented)

- **Model**: `tasks.parent_id` (self-FK, ON DELETE CASCADE, indexed). One level
  enforced at the API (`subtask_one_level`); subtasks are created via
  `POST /api/tasks/{id}/subtasks` with a title only — project/category are
  inherited, status starts at `todo`, position appends to the sibling order.
- **Visibility**: subtasks appear only in the parent's detail checklist
  (`SubtaskList` component: progress «done/total», toggle via the normal task
  patch, delete via the normal task delete, add input). Every list, board,
  today, calendar, search and the sync filter them out (`parent_id IS NULL`);
  `get_task` still finds them so the checklist can patch/delete them.
- **Guards**: planning patches (`scheduled_at`, `scheduled_all_day`, `due_date`,
  `duration_minutes`) and recurrence on a subtask answer 400
  (`subtask_no_planning` / `subtask_no_recurrence`).
- **Trash chain**: the visibility expressions unroll the two-level parent chain
  (aliased self-join in `_visibility.py`); a trashed parent hides its subtasks,
  individually stamped subtasks stay hidden after a parent restore, and the
  purge takes subtasks with their expired parent as a package.
- **No auto-done** (design review): the parent's status stays manual; the
  checklist only displays progress.

### Automatic sync + tombstones (issues #7/#9, implemented)

- **Background task**: a lifespan startup hook (`lifespan/startup/calendar_sync.py`)
  starts an asyncio loop that syncs every owner with a calendar connection once
  at API start and then every 30 minutes (fixed interval, per design review) —
  independent of any open browser. A shutdown hook cancels the task before the
  engine is disposed. Reports go to the API log only; the manual sync button
  keeps its UI report.
- **Timezone for automatic runs**: the client sends its JS `getTimezoneOffset()`
  with every manual sync; the sync persists it on the connection
  (`utc_offset_minutes`). Automatic runs reuse the stored value so all-day
  plannings land on the same local day.
- **Tombstones**: the trash purge records a `calendar_tombstones` row for every
  purged task that still carries a `calendar_event_uid` (before the row is
  hard-deleted). The sync deletes those events after the synced-tasks loop and
  removes the tombstone; a failed deletion keeps it for the next run and
  counts as failed (error entry with `task_id: null`, title = event uid).
  This closes the orphan-event gap for the purge path; only recorded
  identities are ever deleted.

### Data import (issue #14, implemented)

The counterpart to the export: backup restore and migration to a fresh
instance. Confirmed in design review:

- **Empty instance only** — the import refuses (`400 instance_not_empty`)
  while any data table holds a row (checked across all owners); it never
  touches existing data. A merge/replace strategy stays a possible future
  upgrade.
- **All or nothing** — every row is validated up front (with the SQLModel
  models themselves, so the export's full dumps round-trip through the same
  field constraints); all problems are reported at once
  (`400 invalid_export: <table>[<i>].<field>: <msg> · …`, capped at 5).
  Inserts then run in a single transaction in foreign-key order; any
  database error (dangling reference, duplicate) rolls back everything.
- **Trash 1:1** — `deleted_at` stamps travel with the rows, so the trash is
  restored exactly as it was.
- **Owner rewrite** — `owner_id` is set to the importing user on every row,
  so a backup moves between instances whose seeded user ids differ.
- **Tasks insert in topological batches** (flush between batches) so series
  templates and subtask parents land before their children; a reference to a
  task outside the backup, or a cycle, fails the import instead of silently
  dropping the reference.
- **Not imported**: `calendar_connections` (secrets — reconfigured after an
  import) and `calendar_tombstones` (sync bookkeeping, rebuilt by the next
  sync). The `user` key of the export is skipped (v1 seeds the default user).
- **UI**: settings section next to the export — styled `ImportButton`
  (hidden native input + app button + translated status text, the issue #16
  pattern), an explicit «Start import» step, translated refusal headlines
  with the server's row report shown raw beneath, and a full query
  invalidation on success. The router lives in a `data_import/` package
  declaring `segment = "import"` (a flat `import.py` would be a Python
  keyword).

### Series sync via RRULE (issue #10, implemented)

Series templates now sync to iCloud as native recurring events, per the design
review decisions:

- **One series per template** — each visible series template pushes exactly one
  all-day VEVENT with an RRULE; iCloud shows the repetition natively. The
  template row carries the sync identity (`calendar_event_uid`/`etag`/
  `calendar_synced_at`), so template edits (title, rule via `PUT .../recurrence`)
  re-push through the normal change detection.
- **All-day** — the app's occurrences carry no time of day (they spawn at
  midnight UTC from `rule.start_date`), so series events are
  `DTSTART;VALUE=DATE` + next-day `DTEND`, matching the app.
- **DTSTART is the app's first occurrence** (dateutil semantics), not
  `rule.start_date`: RFC 5545 always counts DTSTART as an occurrence, so only
  this choice makes iCloud's expansion match the app's (e.g. start Monday with
  `BYDAY=TU` → DTSTART is the Tuesday). `end_date` maps to an inclusive
  date-form `UNTIL`, `count` to `COUNT`; RFC forbids both in one rule and the
  UI never sets both — COUNT wins (API-only edge, app stays master).
- **Instances stay out in v1** — single-instance edits (moved/deleted
  occurrences) remain app-only; the drift vs. the iCloud series is the
  documented known limitation. RECURRENCE-ID/EXDATE override support stays a
  possible later upgrade. Habits are not synced (decision: tasks only).
- **Lifecycle** — a synced one-off task that becomes a series keeps its event
  UID and the PUT turns it into the series event; stopping a series removes
  the series event (the template has no own planning) while the instances,
  now one-off tasks, sync as individual events; trashing a template deletes
  the series event; the purge tombstones it like any other task.
- Templates whose rule yields no occurrence at all (unparseable or exhausted
  before it starts) are not syncable: the sync reports `invalid_rrule` and the
  deletion loop removes any existing event.

## 9. Phase 4 — multi-user design notes

- No schema changes: every table already has `owner_id` and all queries are scoped.
- The Mistral Apps dev/deployed gateway already authenticates visitors (Mistral
  sign-in wall); phase 4 wires the `current_user` dependency to the gateway's
  identity headers (the scaffold has `configure/gateway_token.py` for exactly this)
  instead of returning the seeded default user.
- `users.email`/`display_name` get populated from the identity on first request.

---

## 10. Non-functional expectations

- **Tests:** pytest for API routers (`apps/api/tests/` conventions), component tests
  for web screens; `bun run check` must pass before any phase is called done.
- **Migrations:** every schema change ships as an Alembic revision in `packages/py/db`.
- **Skills:** load the `fastapi` skill before backend work and the `tanstack-start`
  skill before frontend work (per AGENTS.md).
- **Markdown** rendering for descriptions/instructions/notes (sanitized).

## 11. Review log

Resolved during design review:

1. Standalone todos without a project — confirmed (`tasks.project_id` nullable).
2. Task statuses — `on_hold` added (same word as the project status): `backlog / todo / in_progress / on_hold / done`.
3. Standalone notes — confirmed (a note with both parents null).
4. Habits — binary `done`/`skipped` check-ins, no countable targets.
5. Calendar view — month only in v1 (week view added in phase 2.5, R4).
6. `due_date` ↔ all-day event mapping — deferred to the phase 3 build.
7. Phase 2.5 scope — ten requirements (R1–R10, §5) collected before phase 3; built in
   batches A → B → C; project images stored as Postgres BYTEA (client-side downscaled);
   habit schedule edits apply to the future only, history untouched.
8. Phase 3 scope — **one-way push** (app is the master, editing happens in the app,
   nothing read back from iCloud); a single user-picked iCloud calendar; only open
   tasks with `scheduled_at` (no `due_date`-only tasks, no series for now); manual
   sync on demand first, periodic later.
9. Trash (issue #13) — package semantics confirmed: deleting a project trashes its
   tasks/notes/links with it (restore brings the package back); scope is projects,
   tasks, notes (habits keep hard delete, categories stay untrashable); the sync
   treats trashed tasks as deleted (event removed on next sync, recreated on
   restore); automatic final deletion after 30 days.
10. Automatic sync + tombstones (issues #7/#9) — the periodic sync runs as an API
    background task (start + fixed 30-minute interval, independent of open
    browsers), reports go to the log only; the client timezone is persisted on
    the connection at every manual sync and reused by automatic runs; tombstones
    cover hard-deleted (purged) tasks so their iCloud events are still deleted.
11. Task duration (issue #8) — optional `duration_minutes` per task (1 min to
    7 days); the sync uses it as DTEND for timed plannings, NULL keeps the
    one-hour default, all-day plannings ignore it; series instances inherit the
    template's duration; edited in the task detail form.
12. Subtasks (issue #12) — one level only; pure checklist items visible solely
    in the parent's detail view (progress «done/total», toggle, add, delete);
    they inherit project/category, carry no own planning (API rejects
    scheduled/due/duration patches and recurrence on them), stay out of every
    list, board, today, calendar, search and the sync; they hide with the parent
    in the trash chain and are purged with it as a package. Known v1 limitation:
    checklists do not copy to new series instances.
13. Dependencies (issue #15) — dynamic block semantics confirmed: edges stay
    stored but only block while the blocker is visible and not done (reopening
    or restoring a blocker re-blocks; the purge cascades edges away); badges in
    the task detail, tasks list and today; inline warning instead of
    confirm-dialogs when marking a blocked task done; subtasks never take part.
14. Data import (issue #14) — empty instance only (never touches existing
    data), all-or-nothing (up-front validation with a problem report, single
    transaction, full rollback on error), trash restored 1:1 via the
    `deleted_at` stamps; `owner_id` rewritten to the importing user so backups
    move between instances; calendar connections and tombstones deliberately
    not part of the backup.
15. Series sync (issue #10) — one native all-day RRULE event per series
    template (DTSTART = the app's first occurrence so iCloud's RFC expansion
    matches the app's dateutil expansion; `end_date` → date-form UNTIL,
    `count` → COUNT, COUNT wins if both are set); instances stay out in v1 —
    single-instance edits are app-only and the drift is the documented known
    limitation (RECURRENCE-ID/EXDATE a possible later upgrade); habits are not
    synced.
