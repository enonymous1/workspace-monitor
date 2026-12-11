# workspace-monitor

[![CI](https://github.com/enonymous1/workspace-monitor/actions/workflows/ci.yml/badge.svg)](https://github.com/enonymous1/workspace-monitor/actions/workflows/ci.yml)
[![Pages](https://github.com/enonymous1/workspace-monitor/actions/workflows/pages.yml/badge.svg)](https://github.com/enonymous1/workspace-monitor/actions/workflows/pages.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A workspace dashboard for small teams: geolocation attendance, a schedule calendar with an event editor, a mileage log with bulk upload, a directory, collateral and HR tracking, a voice-call log, a read-only Classroom view, and a driving-distance calculator. Flask + Jinja2, one process, SQLite, AdminLTE 4 shell (vendored, no CDN).

Live demo: https://enonymous1.github.io/workspace-monitor/

This is v3. It replaces the v2 FastAPI + Streamlit build with the same features, the same role rules, and the same demo dataset — in the Flask stack used by the author's other projects. If you are reading this after v2, the API endpoints and Streamlit pages are gone; everything below is the Flask app.

## Live preview (static freeze)

https://enonymous1.github.io/workspace-monitor/

GitHub Pages serves static files only, so the preview is a **real-HTML freeze**, not the live app: CI renders each page from the demo dataset and deploys it. Navigation and reading work — you can click through every page and read the demo data, including the Leaflet maps. Search, filters, and table sorting work in the browser, and a few actions (suspend/activate, directory delete, color pick) simulate in place with a demo note; reload restores the seed. Real forms do not submit there: no login, clock-in/out, mileage add/upload, contact changes, schedule editing, or distance calculation. A banner on every frozen page says so. Run the app locally for the real thing.

Every frozen page is rendered once per role (Admin, Supervisor, Standard), and the banner carries a **View as** select that links to the same page as each role, so you can see what a lower role sees — a Standard attendance page genuinely shows only that user's rows, pins, and events. Pages a role cannot see (Users, Classroom for Standard) show the real 403 page instead.

One-time Pages setup: Settings → Pages → Build and deployment → Source: **GitHub Actions**. The deploy workflow (`pages.yml`, via `enonymous1/gh-actions`) then publishes on every push to `main`, and `screenshots.yml` shoots the live site after each successful deploy.

Local freeze preview:

```powershell
python scripts/freeze.py --out freeze-site
python -m http.server --directory freeze-site 8000
```

## Features

- **Home dashboard** — real `COUNT(*)` totals (users visible, attendance records, pending mileage), not capped list lengths. Each card links to the page it counts (Users, Attendance, Mileage); the Users link is Admin-only, like the page.
- **Attendance** — clock in/out with browser geolocation, history table, and a Leaflet map of clock-in locations. The clock card and the map sit side by side on wide screens and stack on narrow ones, at equal height; the map has home and "show my location" buttons (the latter fills the clock-in coordinates and pans to you), and an "i" button that opens the map key (color to person) as a modal. Clock-in is atomic: at most one open shift per user, enforced by a partial unique index as well as a pre-check. The records table is searchable (name, email, location) and filterable by user (Admin/Supervisor) and open/closed status, sortable, with a 10/20/50/100 page size and load more. The user, status, sort, and page-size dropdowns apply as soon as you pick (the Filter button stays for search text); on the frozen Pages demo the User dropdown filters the loaded rows in the browser instead, since there is no server to submit to. Map pins are color-coded per user, with a legend and matching dots in the table.
- **Schedule** — server-rendered views (Monday–Sunday, user filter for privileged users, optional start/end filters): Week (a kanban board of 7 day-cards, the default), Month (a real calendar grid), and List (a flat chronological table for 30 days). Every event shows the person's full name — bold, with their per-user color dot (the same color as their attendance map pin) — so the person is visible at a glance; each event's pill is colored by its type of work and its text is the shift itself (the Work / Meeting / On-Call words are dropped, the color is the tell). Filter with one toggle chip per user (color dot + name) — a chip toggle or a date change refreshes just the schedule, no full-page reload and no Show button — Clear to drop the filter, Export (.ics) to download exactly what is shown, and Print for a paper copy. Previous/next are link buttons in the content card's header (‹ Previous left, the title centered, Next › right) that step by the view's span, and the view switcher keeps the user filter. The Pages freeze builds all three views as separate pages, plus the previous and next anchors for each, so the switcher and prev/next work there too, and the user filter works in the browser on the frozen site (there is no server to submit to). Admins and Supervisors can add, edit, and delete events from the week/list views (same-day events, modal editor); Standard users get the read-only page. The frozen demo shows the schedule read-only.
- **Mileage** — manual entry, CSV/Excel bulk upload, and CSV export. Bulk upload validates all rows first, then inserts in one transaction — a bad row rejects the whole file, nothing is half-imported. New entries are always `pending`; `status` is never accepted from a form.
- **Directory** — searchable contacts. Admins may create/delete any contact; other users may only create/delete their own. Supervisors see all contacts but cannot manage others'.
- **Distance calculator** — Nominatim geocoding + OSRM routing, cached in the local database (repeated lookups never re-hit the public demo endpoints). Real example from the demo: Stafford Courthouse → Culpeper Courthouse, 43.11 miles, 62.66 minutes.
- **Roles** — Admin, Supervisor, Standard (case-insensitive, one enum). Admins and Supervisors see all users' rows; Standard users always see only their own, even if they pass another user's email in a filter. Mileage and contacts are always attributed to the session user for Standard users. Admins can preview the app as a lower role with the **View as** select in the header (a yellow "Viewing as …" badge marks the preview); it is a downgrade only — the email never changes, so a previewing Admin sees their own rows under Standard rules.
- **Error pages** — 403 and 404 render one shared page inside the app shell, naming the role the page needs (or the missing path) and who you are signed in as, with a way home. An unauthenticated user hitting a role-gated page is sent to login with an explanation and lands on the page they asked for afterwards; `?next=` is honored only for same-site paths.
- **Users (Admin only)** — list internal login accounts, create users, change role/department/title, suspend/reactivate, and admin-reset a password. Each user has a color (map pin, schedule dot, filter chip) that defaults to the roster palette and can be reassigned here, or reset back to the palette. There is no delete: suspend instead, so history stays intact. Admins cannot suspend themselves, and the last Admin cannot be demoted. External people stay in Directory, not here.
- **Collateral** — CRUD for pamphlets, business cards, and flyers (quantity, reorder level, unit cost, vendor, status), with a below-reorder-level list and a mail-out log that reduces stock by recipients sent. An item with mail-out history cannot be deleted — archive it instead.
- **HR & hiring** — employee roster (pay-cycle hours are Admin-only), job-description CRUD (title, description, location, pay range, status, posting URL, manual application count), and links out to the Indeed Employer Dashboard and Indeed's post-a-job page. There is no Indeed sync: Indeed's posting APIs need partner approval, so posting happens in Indeed itself.
- **Voice (manual only)** — Google Voice has no public API, so this page cannot pull calls, texts, or voicemails. It is a staff-entered call/voicemail log with an open follow-up count, plus a link to Google Voice for the real inbox.
- **Classroom (read-only, Admin/Supervisor only)** — if `WORKSPACE_MONITOR_CLASSROOM_TOKEN` is set, lists courses and coursework live from the Classroom API (read-only scopes only, nothing is stored in this app's database). If no token is set, the page shows two labeled sample courses above the setup steps. Most useful for staff training/onboarding courses.
- **AdminLTE shell** — collapsible sidebar grouped as Main / People / Operations, AdminLTE cards on every page (reusable Jinja macro in `templates/components/cards.html`), and small-box widgets on Home. AdminLTE 4.10.0 + Bootstrap 5.3.8 are vendored under `static/vendor/` (see `THIRD_PARTY_NOTICES.md`), so the app works offline.
- **Theme** — a top-bar picker with Mode (Light / Dark / Auto, where Auto follows your device live) and Palette (Slate, Ocean, Forest, Ember, Plum — each with light and dark variants, previewable live; the menu stays open while you try them). Your mode and palette are saved in the browser (`wm-theme-mode` / `wm-theme-palette`); a pre-v3.8 `wm-theme` choice migrates automatically. Implemented as Bootstrap's resolved `data-bs-theme` plus palette tokens mapped onto Bootstrap/AdminLTE variables, set before the stylesheets load so there is no flash. Every palette/mode pairing meets WCAG AA contrast, guarded by computed-contrast tests. Thin themed scrollbars with a stable gutter run site-wide.
- **Sortable tables** — every data table sorts by clicking a column header (ascending, descending, back to the page's original order), on the live app and the frozen demo alike. The attendance records (already sorted server-side) and the schedule month grid (a calendar) deliberately do not sort.
- **Modal editing** — Users, Directory, Collateral, Mileage, HR, and Voice share one treatment: a + button to add, per-row Edit modals prefilled from the row, and confirm modals for deletes (Directory's names the contact; Suspend is a confirm toggle).

## Screenshots

Real output from the frozen demo on the fictional demo dataset (not mockups), captured with `python tools/capture_screenshots.py`; `screenshots/manifest.json` records the commit they were taken at. The standard set is the home page at desktop/mobile sizes in dark/light (Auto theme, default Slate palette); the gallery below is every page at 1280×900 light.

| Desktop dark | Desktop light |
| --- | --- |
| ![Desktop dark](screenshots/desktop-dark.png) | ![Desktop light](screenshots/desktop-light.png) |

| Mobile dark | Mobile light |
| --- | --- |
| ![Mobile dark](screenshots/mobile-dark.png) | ![Mobile light](screenshots/mobile-light.png) |

![Sign in](docs/assets/login.png)
![Home dashboard](docs/assets/home-dashboard.png)
![Attendance](docs/assets/attendance-admin.png)
![Schedule](docs/assets/schedule-calendar.png)
![Mileage](docs/assets/mileage-view.png)
![Directory](docs/assets/directory.png)
![Distance route](docs/assets/distance-route.png)
![Users](docs/assets/users.png)
![Collateral](docs/assets/collateral.png)
![HR & hiring](docs/assets/hr.png)
![Voice](docs/assets/voice.png)
![Classroom](docs/assets/classroom.png)

## Prerequisites

- Python 3.11+
- No other services. The database is SQLite; Nominatim/OSRM are only used by the distance calculator.

## Installation

```powershell
git clone https://github.com/enonymous1/workspace-monitor.git
cd workspace-monitor
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
```

## Local development

```powershell
# Seed the demo dataset (idempotent: a no-op if users already exist)
python scripts/seed_demo.py

# Run the app (prefers http://127.0.0.1:5000; if taken, the
# next free port is used and the actual URL is logged)
python run_app.py
```

Demo login: `admin@example.com` / `Demo1234!` (also `jane.doe@example.com` Supervisor, `user@example.com` Standard). All 15 demo users share that password unless you set `WORKSPACE_MONITOR_DEMO_PASSWORD` before seeding. **Never seed demo data in production.**

Or, without seeding first, auto-seed on start (demo only):

```powershell
$env:WORKSPACE_MONITOR_AUTO_SEED = "1"
python run_app.py
```

## Configuration

| Variable | Default | Purpose |
| --- | --- | --- |
| `WORKSPACE_MONITOR_SECRET_KEY` | ephemeral per-process (with a warning) | Flask session secret. Set it for stable logins. |
| `WORKSPACE_MONITOR_DB` | `workspace_monitor/monitor.db` | SQLite path. Gitignored; never commit a `.db` file. |
| `WORKSPACE_MONITOR_PORT` | `5000` | Preferred port for `run_app.py`; if taken, the next free port is used and logged. |
| `WORKSPACE_MONITOR_DEMO_PASSWORD` | `Demo1234!` | Password for all demo users, read at seed time. |
| `WORKSPACE_MONITOR_AUTO_SEED` | `0` | `1` seeds the demo dataset on start (demo only). |
| `WORKSPACE_MONITOR_LOGIN_MAX_FAILURES` / `WORKSPACE_MONITOR_LOGIN_WINDOW_SECONDS` | `5` / `900` | Failed-login rate limit per IP (15 minutes). |
| `WORKSPACE_MONITOR_API_TIMEOUT` | `10` | Seconds for Nominatim/OSRM requests. |
| `WORKSPACE_MONITOR_CLASSROOM_TOKEN` | *(unset)* | Short-lived Google Classroom OAuth access token (read-only scopes). When unset, the Classroom page shows labeled sample courses above the setup steps. Never commit it. |

## Architecture

```mermaid
flowchart LR
    Browser --> Flask["Flask app (home + 10 pages)"]
    Flask -->|Session cookie| SQLite[(SQLite workspace_monitor/monitor.db)]
    Flask -.->|distance page only| Nominatim["Nominatim (geocoding)"]
    Flask -.->|distance page only| OSRM["OSRM (routing)"]
    Seed["scripts/seed_demo.py"] --> SQLite
    Freeze["scripts/freeze.py"] --> Pages["GitHub Pages (static HTML)"]
```

<!-- VISUAL 2 — exported SVG of the diagram above, for docs/. -->
![Architecture diagram: Flask app, SQLite, and external geocoding/routing services](docs/assets/architecture.svg)

Layout: `workspace_monitor/` is a top-level package (no `sys.path` hacks) — `create_app` factory in `__init__.py`, one blueprint per feature under `routes/`, Jinja templates under `templates/`, the palette stylesheet plus theme/table-sort scripts under `static/`, SQLite schema + deterministic seed in `database.py`, bcrypt auth + roles in `auth.py`, Nominatim/OSRM + route cache in `services.py`, and the static freeze in `scripts/freeze.py`.

Authentication is a server-side Flask session: the signed cookie holds only the email, every request re-checks the user in the database (so suspension and role changes take effect immediately), logout clears the session, and all POST forms carry a per-session CSRF token. There is no JWT and no token revocation table in v3.

## Deployment

`run_app.py` uses Flask's development server. For real use, run behind a WSGI server and a reverse proxy, for example:

```powershell
pip install waitress
waitress-serve --listen=127.0.0.1:5000 workspace_monitor:create_app
```

Then put a reverse proxy in front for HTTPS, and rate-limit `POST /login` there as well as in the app (the in-process limiter resets on restart and does not span workers).

### Before real use by a business

This is demo-grade, not a production HR system yet. Before real employees use it, close these gaps (they are the same in any stack):

- Set a real `WORKSPACE_MONITOR_SECRET_KEY` and never seed demo data in production.
- Add self-service password reset (admin reset exists), an audit log, and the mileage approval workflow (approve/reject).
- Decide and document a geolocation consent and retention policy — clock-in locations are stored indefinitely today.
- Back up the SQLite file, and decide who may export mileage/directory data.
- Do not rely on Nominatim/OSRM demo endpoints as a production routing dependency; they have a usage policy (roughly 1 request/second).

## Tests

```powershell
pip install -e ".[test]"
pip install ruff==0.8.4
ruff check workspace_monitor tests scripts run_app.py
ruff format --check workspace_monitor tests scripts run_app.py
python -m pytest -q
```

Tests use a throwaway Flask app and database per test (144 tests): login/logout, role visibility and View-as, clock-in/out and double clock-in, schedule views and editor, mileage attribution and all-or-nothing bulk upload, directory permissions, modal pages, sortable tables, theme palettes with computed WCAG contrast, distance caching (with mocked Nominatim/OSRM), CSRF, rate limiting, suspension, seed counts, the freeze build, workflow/docs guards, the screenshot manifest, and version agreement. CI runs the same gates on Python 3.11 and 3.12, plus a freeze check.

## Known limitations

- Mileage has no approve/reject workflow; there is no self-service password reset or audit log yet. Schedule editing is live-only (the frozen demo is read-only) and same-day only.
- No database migrations (Alembic) yet: schema changes are `CREATE TABLE IF NOT EXISTS` only.
- The in-process login rate limiter resets on restart; production deployments need proxy-level limiting too.
- Maps need internet (Leaflet + OpenStreetMap tiles from CDNs); without it the map area is grey but the tables still work.
- Distance routing depends on public Nominatim/OSRM demo endpoints.

## License

MIT — see [LICENSE](LICENSE).
