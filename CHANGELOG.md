# Changelog

## 3.8.1 — 2026-12-11

### Fixed

- **Passwords over 72 bytes are refused with a form error**
  on user create and admin reset. bcrypt only hashes the
  first 72 bytes, and bcrypt 5 (Dependabot PR #1) raises
  `ValueError` beyond that instead of silently truncating —
  without the guard, an admin setting a longer password
  would have hit a 500 after the bump. The limit is bytes,
  not characters; exactly 72 bytes still works, and login
  with an overlong password fails cleanly as invalid.

## 3.8.0 — 2026-12-11

### Added

- **Theme picker with five palettes.** The binary Dark/Light
  button is now the standard top-bar picker: one icon button
  (sun = Light, moon = Dark, half-circle = Auto) opening a
  dropdown with Mode (Light/Dark/Auto, Auto follows the OS
  live) and Palette (Slate, Ocean, Forest, Ember, Plum — each
  with light and dark variants and swatches; palette picks
  keep the menu open for live preview). Stored values are the
  mode and palette (`wm-theme-mode` / `wm-theme-palette`); a
  pre-v3.8 `wm-theme` choice migrates automatically, and with
  no stored choice the mode is Auto. Palette tokens are the
  canonical set shared with the project templates, mapped onto
  Bootstrap/AdminLTE variables in `static/style.css` — the
  AdminLTE shell itself is unchanged. Every palette/mode
  text, muted, link, button, and sidebar pairing meets WCAG
  AA, guarded by computed-contrast tests. The picker is
  keyboard-operable (arrows, Home/End, Escape) and works the
  same on the frozen Pages demo.
- **Thin themed scrollbars** with a stable gutter, site-wide,
  thumb color from the active palette.
- **Favicon, skip links, `aria-current="page"`** on the active
  sidebar link, and the app version in the footer.
- **Next-available-port serving.** The configured port is a
  preference: if it is taken, the next free port is used and
  the actual URL is logged loudly. Startup never fails on a
  taken port and never kills whatever holds it.
- **Grouped monthly Dependabot** for GitHub Actions and pip,
  `docs/workflows.md` (every workflow/action with vendor,
  link, and typical usage), and `CONTRIBUTING.md`.
- **Standard screenshot set** (`screenshots/` desktop/mobile ×
  dark/light plus `manifest.json` with the capture commit) and
  a refreshed per-page gallery, both captured from the frozen
  demo by the new `tools/capture_screenshots.py`.

### Fixed

- **Package data:** `static/*.js` and `static/*.svg` now ship
  in an installed package — previously `sort.js` (and now
  `theme.js` / `favicon.svg`) would have been missing outside
  a repo checkout.
- **README truth pass:** real CI/Pages badges, schedule editor
  and modal/sortable-table features documented, correct test
  count, American spelling in current docs and comments
  (changelog history untouched), and the Home page closing
  line lists every sidebar page.

## 3.7.19 — 2026-12-03

### Added

- **Tables sort by clicking a column header — on by
  default.** One shared script (`static/sort.js`, loaded
  on every page) makes every data table sortable:
  Directory, roster, job postings, Users, Collateral items
  and mail-out history, Mileage, Voice logs, the schedule
  list view, and the Classroom coursework tables. Click
  cycles ascending, descending, then back to the page's
  original order; the sorted header shows ▲/▼ and carries
  `aria-sort`, and headers are keyboard-operable
  (Enter/Space). Numbers sort numerically (currency and
  commas stripped), ISO dates sort chronologically,
  everything else sorts as case-insensitive text, and
  empty values always sort last. Last login sorts on the
  raw ISO time stored in the cell's `data-sort`
  attribute, not the friendly display text.
- **Two tables deliberately do not sort:** the attendance
  records (already sorted server-side through its Sort
  dropdown, with day-group headers and its own frozen
  filter script) and the schedule month grid (a calendar,
  not a list) carry `data-no-sort`. Button and
  color-picker columns (Users Color and every Actions
  column) carry `data-no-sort` on their headers. Sorting
  only reorders rows in the browser, so it works the same
  on the live app and on the frozen Pages demo, and the
  frozen filter scripts keep working on the sorted rows.

## 3.7.18 — 2026-12-03

### Changed

- **Classroom shows sample courses when no token is
  configured.** Two fictional courses ("Demo Training"
  with "Safety 101" and "Read the staff handbook", "Demo
  Refresher" with "Customer service refresher") render
  under a "Sample data" banner that says plainly this is
  not your real data, with the setup steps kept underneath.
  A real token still shows only real courses — the samples
  never mix with live data — and a rejected or expired
  token shows the error, never samples. The frozen Pages
  demo gets a complete-looking Classroom page the same
  way. This replaces the old rule (no courses shown, none
  invented): the samples are labeled fiction, like the
  rest of the demo seed.

## 3.7.17 — 2026-12-03

### Changed

- **Collateral, Mileage, HR, and Voice get the same
  modal treatment as Users and Directory.** Every inline
  Add card is a + button on its table card now, every
  Update card is a per-row Edit button opening a modal
  prefilled from that row, and every direct-submit Delete
  asks first via a confirm modal. No route changed — all
  the POST endpoints already existed.
  - Collateral: + on Items (Add item), Edit per row
    (stock/status only — name and type stay uneditable,
    so mail-out history stays unambiguous), Delete
    confirm per row, + on Mail-out history (Record a
    mail-out, with an item dropdown instead of a typed
    ID).
  - Mileage: + and an upload icon, both top-right on
    Your Recorded Mileage (Add mileage, Upload CSV /
    Excel). The Filter form, Export link, and the frozen
    filter hooks are untouched; the modals are for every
    user, not just privileged ones.
  - HR: + on Job descriptions (Add a job), Edit per row
    (status, posting URL, applications — the only fields
    the update endpoint takes), Delete confirm per row.
    The roster card has no forms and is unchanged.
  - Voice: + on the Call & voicemail log (Log a call),
    Delete confirm per row. No Edit modal — the log has
    no update endpoint.
  The modal open/fill scripts ship to the frozen Pages
  demo, like the Users and Directory modals; only the
  submits are inert there.

## 3.7.16 — 2026-12-02

### Changed

- **The color dot follows the picker on the frozen demo.**
  The picker is a live input, so picking a color changed
  its displayed value while the dot beside it stayed at
  the old color (blue dot, red picker). A freeze script
  syncs the dot as the picker moves, and shows the same
  demo note as the status toggle when the pick commits
  ("Demo change — Amanda Scott's color is now #FF0000.
  Reload the page to restore the seeded demo data."). The
  live app needs none of this: picking submits the form
  and the reload renders dot and picker from the stored
  color — a test now pins that a fresh render agrees. The
  two note helpers share one note element, looked up by
  id, so suspending a user and then picking a color never
  stacks two notes.
- **"Colour" is "Color" now.** American spelling across
  the user-facing strings (column header, intro text,
  aria-labels, flash messages, map key) and the code
  comments and docs around them. CHANGELOG history entries
  keep their original wording.

## 3.7.15 — 2026-12-02

### Security

- **Dependency bumps clear all five open Dependabot alerts.**
  Flask 3.1.0 → 3.1.3 (fallback signing key, fixed in 3.1.1;
  missing `Vary: Cookie` on the session, fixed in 3.1.3),
  requests 2.32.3 → 2.34.2 (.netrc credentials leak via
  malicious URLs, fixed in 2.32.4; insecure temp file reuse
  in `extract_zipped_paths()`, fixed in 2.33.0), pytest
  8.3.4 → 9.2.0 (vulnerable tmpdir handling, fixed in
  9.0.3). None of the five was practically exploitable in
  this app — pytest is dev-only, the .netrc leak needs a
  `~/.netrc` with credentials, the Flask key issue needs
  key rotation configured, and there is no shared cache
  here — but the bumps are three one-line pin changes and
  the full suite passes on the new versions. No app code
  changed.

## 3.7.14 — 2026-12-02

### Changed

- **The frozen demo plays the suspend and delete through.**
  On the Pages site the Suspend confirm now flips the row —
  Status Active ↔ Suspended, button Suspend ↔ Activate
  (still the fixed 75px, warning ↔ success) — and the
  Delete confirm removes the row, each with a note saying
  it is a demo change and reload restores the seeded data.
  Nothing is saved: the frozen site is static files, so a
  refresh brings every row back. The editor modals' submits
  stay inert, and the live app is unchanged — it already
  does the real thing server-side. The frozen directory
  search re-queries rows on each filter, so a removed row
  stops counting as visible.
- **Add contact is a modal now, like Add user.** The
  "Organization Directory Management" card with the inline
  form is gone; a + sits at the right of the "Personal &
  Workspace Contacts" card and opens one shared modal with
  the same fields (Owner email, Full name, Job title,
  Email, Phone, Category) and the same endpoint, so the
  owner check still applies. The permission line ("Admins
  may create contacts for anyone…") moved into the modal.
  Opening works on the frozen demo; the submit stays inert
  there, like the users editor modal.

## 3.7.13 — 2026-12-02

### Changed

- **Deleting a contact asks first.** Each Directory row has
  a Delete button that opens a confirm modal naming the
  person ("Delete Amanda Scott (amanda.s@example.com)?
  This cannot be undone.") instead of submitting
  straight away. Cancel leaves the contact listed; the
  confirm posts to the same delete endpoint as before,
  so the owner check still applies. Same pattern as the
  Users status modal, including opening on the frozen
  demo with only the submit inert. No fixed width was
  needed here: the label never changes, so there is
  nothing to keep steady.

## 3.7.12 — 2026-12-02

### Changed

- **Suspend is a toggle with a confirm, not a direct
  submit.** Each row has one status button — Suspend
  (yellow) when active, Activate (green) when suspended —
  and clicking it opens a confirm modal naming the person
  ("Suspend Jane Doe (jane.doe@example.com)? They will
  not be able to sign in until they are activated
  again."). Cancel leaves them untouched; the modal's
  confirm posts to the same suspend/reactivate endpoints
  as before, so the self-suspend guard still applies.
- **The button never shifts the row:** both labels share
  a 75px min-width — the measured width of the wider
  label ("Suspend", 74.8px; "Activate" is 70.3px) at
  btn-sm size. Min-width, not width, so a font that
  renders a pixel wider grows the button instead of
  clipping it.

## 3.7.11 — 2026-12-02

### Changed

- **The Filters/Legend row no longer sits on the content
  card.** Both cards are `h-100`, which swallows their
  bottom margin, so the row itself now carries `mb-3` —
  16px of air above the calendar card, same fix as the
  attendance top row.
- **Day cards read as separate cards:** the kanban grid
  gap is 1rem (was 0.5rem), so the 8px sliver that
  vanished in dark mode is a clear 16px now.
- **Filter chips are readable:** unchecked chips and the
  Clear button use the theme's secondary text colour
  instead of the raw outline-secondary grey — 7.31:1
  contrast in dark mode, 6.73:1 in light (was 3.29:1).
  Checked chips still fill grey, and hover still shows
  Bootstrap's white-on-grey.
- **Calendar Legend is bigger, no bullets:** the list
  markers are gone (the badge is the marker) and the
  list is a size up, so the badges read 15px instead
  of 12px.

## 3.7.10 — 2026-12-01

### Changed

- **Password fields have an eye toggle.** The Add password
  field and the Reset section's New + Confirm fields each
  carry a show/hide button (eye / eye-slash) so a typed
  password can be checked before submitting. Each field
  toggles on its own. Reopening the modal re-masks and
  clears the passwords — one left unmasked never stays
  visible, and the reset form no longer keeps a typed
  password from a previous open.

## 3.7.9 — 2026-12-01

### Changed

- **Users colour picker saves itself:** the per-row
  Save button is gone. Picking a colour submits at
  once, like the filter dropdowns and the View-as
  select already do. The Reset button still appears
  only when a custom colour is set. On the frozen demo
  the picker stays inert — the freeze strips the
  auto-submit, like every other frozen form.
- **Edit buttons are blue now** (`btn-outline-primary`)
  instead of the grey outline that read as disabled
  next to Suspend's yellow.
- **Theme toggle is a sun/moon icon** instead of the
  Light/Dark text: a sun shows in dark mode, a moon in
  light mode — the icon is the mode the button switches
  to, same as the old label. Logout stays the quiet
  grey outline in the header.

## 3.7.8 — 2026-12-01

### Changed

- **Users page: Add, Update, and Reset are modals now.**
  The three form cards are gone. A **+** button sits at
  the right of the All users header and opens an Add user
  modal; every row has an **Edit** button beside Suspend
  that opens the same modal prefilled with that user's
  name, department, title, and role (the email is the
  update key, so it shows as read-only text). The Edit
  modal has a **Reset password** button that reveals the
  new-password fields in place — no more typing an email
  into a separate card. The same endpoints serve the
  modals; no route changed. The card macro's
  `header_actions_html` now also renders on plain headers
  (it used to be nav-only), with the same `ms-auto` rule
  that keeps the info button flush right.
- **Last login is readable:** the stored UTC timestamp
  now shows as local Virginia time, e.g. "Dec 1, 2026,
  2:51 AM EST" (EDT in summer), with the raw UTC value
  on hover and "Never" for accounts that have never
  signed in.
- **Frozen demo banner** now says user changes do not
  submit here. The modal itself is frozen too — opening
  and filling it is pure client-side, so it works on the
  static demo; only the submits are inert, like every
  other frozen form.

### Fixed

- The shared card macro no longer puts `d-flex` on
  schedule nav headers: Bootstrap's `d-flex` is
  `!important` and would have overridden the header's
  grid, breaking the centred prev/picker/next group.
  Caught by the schedule header test; the first full
  run's piped gate masked the failure, so this fix
  lands as a second commit on top of the same version.

## 3.7.7 — 2026-12-01

### Added

- **`SECURITY.md`:** vulnerabilities go through GitHub's
  private vulnerability reporting, not public issues. It
  also says the documented demo password (`Demo1234!`) is
  not a finding, and only the latest commit on `main` is
  supported. (Private vulnerability reporting itself is a
  repository setting — enable it on the Security tab.)

## 3.7.6 — 2026-12-01

### Changed

- **Clock in / out card, reordered to read top to bottom:**
  Location name first, Latitude + Longitude side by side,
  the address search with Find address and Use my location
  on its row, the clock-in status as a heading (green while
  clocked in, muted while out), then Clock In / Clock Out
  last. The body is a flex column that spreads the rows
  down the card's full height, so the card fills the space
  beside the map instead of clustering at the top. On a
  phone the search row wraps (input on top, buttons below)
  and Latitude + Longitude stay side by side.
- **Card macro gains `body_cls`:** extra classes on the
  card body, for the clock card's flex column.

### Fixed

- **The search row wrapped at desktop.** Bootstrap's
  `form-control` is `width: 100%`, and as a flex item that
  claims the whole line and wraps the buttons below it.
  The input's `flex-basis` is 0 now, so it grows to fill
  what is left after the (small) buttons.
- **41px of dead space below the buttons.** AdminLTE puts
  a clearfix `::after` on `.card-body`; inside a flex body
  the pseudo-element becomes a flex item and eats one
  gap's share at the bottom — the same trap as
  `.card-header::after` on the schedule nav, fixed the
  same way (`content: none` on flex bodies only). A
  trailing whitespace text node was suspected first and
  ruled out by measurement: the node is gone from the
  rendered HTML and the gap did not move.

## 3.7.5 — 2026-12-01

### Changed

- **Schedule layout: Filters and Calendar Legend share a
  row.** Filters takes 75% (`col-lg-9`), the legend the
  remaining 25% (`col-lg-3`), equal height, above the
  content card; the legend used to sit full-width below
  it. On mobile they stack.
- **The content card's header is one centred group plus
  actions.** ‹ Previous, the date picker, and Next › sit
  together in the middle; Export (.ics) and Print moved
  from the Filters card to the header's right end. The
  export link now lives inside `#schedule-content`, so it
  swaps with the content on a refresh and always carries
  the fresh view's URL (the old sync-from-the-fetched-page
  step is gone). On a narrow screen the header stacks:
  the group on top, the actions centred below it.

### Fixed

- **Mobile header centring.** The centred group measured
  10px right of centre at 390px: a `1fr` grid track is
  `minmax(auto, 1fr)` and will not shrink below the
  group's min-content, so the over-wide group overflowed
  its track instead of centring. The mobile gaps and
  picker cap are trimmed until the group fits, and the
  desktop picker cap now sits before the mobile block in
  the stylesheet — same specificity, so the later rule
  wins, and the mobile 148px cap was losing to the
  desktop 170px cap until the order was fixed.

## 3.7.4 — 2026-12-01

### Fixed

- **Frozen day-group headers kept the all-users count
  under a filter.** Filtering the frozen attendance page
  to one user hid the other rows but left each header at
  "— 15 records" while the footer said "Showing 5 of 5
  records." The live app was already right (its grouped
  query reuses the page's WHERE); the frozen filter
  script only hid headers with no visible row and never
  rewrote their counts. The script now rewrites each
  header to the day's total under the current filters —
  matching rows, not just the rows Load more has
  revealed, so a half-shown day still reads its full
  total — and clearing the filter restores the original
  totals.

## 3.7.3 — 2026-12-01

### Fixed

- **Date-fragile month test (test-only, no app change).**
  `test_month_is_a_calendar_grid` failed on 2026-12-01 —
  the third instance of the v3.5.1/v3.6.1 trap. It
  expected the month picker to read today's month, but
  the month grid follows the anchor (Monday of the
  current week): today is Tuesday 2026-12-01, Monday was
  2026-11-30, so the grid is November, with December's
  first days in its last row. The test now derives the
  expected month and grid weeks from the anchor Monday.
  The app is correct and consistent — the month view
  follows the same anchor as the week view, and the grid
  spans Monday to Sunday so it always contains today.

## 3.7.2 — 2026-11-30

### Fixed

- **Frozen prev/next no longer auto-reset to this week.**
  With only ±1 anchors, the second click had nowhere to go
  and fell back to the current week's file — it read as the
  page jumping back to 11/30/2026. The freeze now renders
  ±2 anchors per view (week/month/list), and beyond them
  the prev/next link is disabled with a title saying why
  ("Frozen demo: only two weeks either side — run the live
  app to go further.") instead of resetting. The live app
  never had this bug — its prev/next step without limit —
  and the frozen date picker still covers one step either
  side (it resets the field outside that span, as before).
- **Frozen Filters card no longer promises the editor.**
  The live instruction ("Click a day to add an event, or
  an event to edit or delete it.") showed on the frozen
  site, where the editor controls are stripped and nothing
  is clickable. The freeze now rewrites it to "The
  schedule editor needs the live app — this preview is
  read-only." The live editor itself works (verified: a
  click on an event opens the editor modal).
- **Month-anchor mismatch found while fixing the above:**
  a month link may carry the Monday or the 1st for the
  same month, and the frozen mapping only knew the
  Monday — the October page's Next link wrongly disabled
  itself. Month keys are now normalized to the 1st in
  `schedule_files_for_role` and in both link rewrites.

## 3.7.1 — 2026-11-30

### Changed

- **Pages deploy now uses the shared gh-actions workflows.**
  `.github/workflows/pages-freeze.yml` is gone, replaced by
  `pages.yml` — a ~20-line caller of
  `enonymous1/gh-actions/.github/workflows/pages-deploy.yml@v1`
  (runtime python, `pip install -e .`,
  `python scripts/freeze.py --out freeze-site`,
  artifact `freeze-site`). Same split build/deploy, same
  action versions, same 7-day retention; the test suite
  still runs separately in `ci.yml`. The workflow file is
  identical between the `v1` tag (v0.2.5) and v0.3.0 on
  gh-actions' remote, so `@v1` is the current workflow.
- **New `screenshots.yml`: the live site is shot after
  every successful deploy.** A `workflow_run` trigger on
  "Deploy to GitHub Pages" (plus `workflow_dispatch`)
  calls `enonymous1/gh-actions/.github/workflows/screenshot.yml@v1`
  with five shots — home, attendance, schedule, schedule
  month, users — desktop + mobile, light + dark, full
  page. The PNGs land in a `screenshots` artifact
  (plus `manifest.json`) for review, not in the repo.
  The shots show the frozen Admin renders (the
  unsuffixed files).

## 3.7.0 — 2026-11-30

### Added

- **The schedule date picker moved into the content card's
  header: the title IS the picker.** A date input in
  week/list views, a month input in month view, sitting
  between ‹ Previous and Next › (centred, 0.0 px off).
  It is still part of the Filters form via
  `form="schedule-filters"`, so a change refreshes just
  the content card with no full-page reload; the live
  refresh script is delegated on the document now (an
  external input's change does not bubble to its form)
  and normalizes a month picker's "YYYY-MM" to the 1st
  in the URL, like prev/next produce. The Filters card
  is now just view, users, and actions.
- **Schedule editor: add, edit, and delete events.**
  Admin/Supervisor only (Standard stays read-only).
  Click a day's "+" button to add (date prefilled,
  09:00–17:00 default), or click an event to edit or
  delete it (confirm on delete). One Bootstrap modal;
  new endpoints `POST /schedule/events/new`,
  `/schedule/events/<id>/edit`, `/schedule/events/<id>/delete`
  (validated: person exists, title present, known type,
  end after start; same-day events only; redirect back
  to the same view and anchor). The modal and its script
  are LIVE-ONLY, so the frozen Pages copy shows no
  editor at all — and the freeze strips the clickable
  `event-open` class and its `data-event-*` attributes
  too, so no frozen event looks clickable and does
  nothing. The frozen title picker still navigates
  (month values read as the 1st).

### Fixed

- The editor script built its Bootstrap Modal at parse
  time, but the bundle loads at the end of the body —
  the constructor threw and the modal never opened.
  The Modal is built lazily on first open now.

## 3.6.6 — 2026-11-30

### Added

- **Clock-in location name is now an editable dropdown of
  known locations.** The clock-in form's Location name
  field takes a datalist fed by the places people have
  clocked in at before (most recent coordinates per name);
  picking one fills the latitude and longitude in the
  same tap, so regular sites need no hand-typed
  coordinates and no more "Stafford Hub" vs "stafford
  hub" duplicates. Typing a new name leaves the
  coordinates alone. Standard users see only their own
  rows' locations. Works on the frozen Pages copy too —
  the list and the fill are all in the page.
- **Clock-in address search.** A "Find address" box under
  the clock-in form looks the typed address up (Nominatim,
  the same service as the Distance page) via a new
  `GET /attendance/geocode` endpoint and fills the
  coordinates, sets the location name to the typed
  address, and pans the map to it. On the frozen Pages
  copy there is no server, so the button says so
  ("Address lookup needs the live app — run it
  locally.") instead of failing silently.

## 3.6.5 — 2026-11-30

### Fixed

- **Frozen Pages audit: every read-only control that looked
  live but did nothing now works in the browser.** Audited
  all 20 frozen pages (every form, button, select, input,
  and link). The broken class was the read-only GET
  controls — the data was already on the page, only the
  server round-trip was missing.
  - **Attendance Load more** (the report): the freeze now
    renders every row (per_page=100) and the frozen page
    paginates in the browser — 20 at a time, Load more
    reveals the next chunk, the "Showing X of Y" line
    follows in the live format, the button hides at 75.
  - **Attendance filter form, whole:** User, Search,
    Status, Sort, and Show all work in the browser over
    the full row set (one unified script replaces the
    v3.6.4 User-only filter). Sorts by user/location
    flatten the table; chronological sorts restore the
    day grouping. Frozen search matches email and
    location only — the full name the live search also
    matches is not rendered in the rows.
  - **Mileage User filter:** rows carry `data-user-email`
    and the dropdown filters them in the browser; the
    totals line recomputes from the visible rows.
  - **Directory Search:** the Search button filters the
    contacts in the browser (name/title/email), with a
    "No contacts match this search." note when empty.
  - **Schedule date input:** picking a date navigates to
    the frozen anchor file containing it (prev/current/
    next, per view); a date outside the frozen ±1 span
    stays put and the field resets to the anchor.
- **Inert by design (unchanged, and the banner already
  says so):** every POST form — login, clock in/out,
  mileage add/upload, contact add/delete, collateral,
  HR, users, voice, and the distance calculator, which
  needs the live Nominatim/OSRM API (adding a network
  call to the freeze would risk the Pages deploy). The
  Logout button is a POST too; the banner's View-as
  select is the frozen way to switch identity. The one
  `href="#"` on every page is AdminLTE's sidebar toggle,
  which works. Theme toggle, View-as, nav, home links,
  schedule pills/prev/next/chips/Clear/Export/Print,
  and the map + modal + locate/home all already worked
  and were spot-checked again.

## 3.6.4 — 2026-11-30

### Changed

- **Attendance dropdowns auto-apply live; the frozen Pages
  demo filters and steps for real.** The User, Status,
  Sort, and Show dropdowns submit on change (the same
  one-line pattern as the header's View-as select), so no
  Filter click is needed for any of them; the Filter button
  stays for the Search box, which does not auto-apply
  (typing would reload on every keystroke). On the frozen
  site the User dropdown filters the loaded rows in the
  browser instead — every data row carries `data-user-email`,
  the script hides non-matching rows and day headers with
  no visible row, and rewrites the "Showing X of Y" line
  while a user is picked (that count is the unfiltered
  total); the map pins do not follow the filter, only the
  table does. The live inline `onchange` submit is stripped
  from frozen pages — a programmatic submit bypasses the
  freeze's onsubmit guard and would reload the page, losing
  the selection. Schedule prev/next step for real on the
  frozen site now: the freeze renders the previous and next
  anchors for each view (week ±7 days, month ±1, list ±30),
  27 schedule files instead of 9, and the link rewrite maps
  each prev/next URL to its anchor file by week_start. The
  freeze is 62 files (was 44).

## 3.6.3 — 2026-11-30

### Changed

- **Schedule: 2-weeks view dropped, prev/next moved, filters
  auto-apply with a content-only refresh.** The view switcher
  is Week / Month / List now — the fortnight view, its route
  branch, its freeze files, and its tests are gone (an old
  `?view=fortnight` URL falls back to week). Previous/next
  moved out of the Filters card into the content card's
  header as link buttons — ‹ Previous on the left, the title
  ("Week of …" / month / date range) truly centred, Next ›
  on the right, via a three-column grid — and the labels
  lost the view word ("Previous week" / "Previous month" /
  "Previous 30 days"), so the buttons stay one fixed width
  in every view. The Show button is gone: a chip toggle or
  a date change refreshes just the content card — the page
  is fetched in the background, the `#schedule-content`
  region is swapped, and the URL is pushed — with no
  full-page reload, no scroll reset, and no reload of the
  filters or sidebar. The date input and the Export (.ics)
  link are synced from the fetched page, Back/forward works
  through popstate, and a failed fetch falls back to a plain
  form submit; with JavaScript off, a noscript Apply button
  submits the form the old way (Enter in the date field
  still works via a visually-hidden submit). The frozen Pages
  copy strips the live fetch script and keeps its
  client-side chip filter; the freeze is 44 files now
  (was 47).

## 3.6.2 — 2026-11-30

### Added

- **Attendance records grouped by day:** when sorted newest
  or oldest, the table now renders one shaded header row
  per day — "Monday, November 30, 2026 — 15 records" —
  above that day's rows, so the date change is visible
  instead of a silent roll from one day's rows into the
  next. The count is the day's total under the current
  filters (one grouped query reusing the page's WHERE),
  not just the rows on this page, so a day split across
  pages repeats its header on the next page with the same
  total. Sorted by user or location the same day would
  recur under different people, so those sorts stay flat.
  Header band uses Bootstrap's tertiary background, so it
  follows the light/dark theme (verified in a real
  browser, both themes, plus mobile). The frozen Pages
  render carries the same headers.

## 3.6.1 — 2026-11-29

### Fixed

- **Date-fragile freeze test (test-only, no app change):**
  `test_freeze_view_as_toggle` asserted the Standard `.ics`
  holds exactly 8 events — true on Sundays, false on
  Mondays. The seed's fortnightly Weekend Support falls in
  the default week only when today is a weekend day, so the
  Standard user has 8 events on Sun 2026-11-29 and 7 on Mon
  2026-11-30; the app is correct on both days, the hardcoded
  count was the bug (same trap as v3.5.1). The test now
  asserts the `.ics` count equals the count of the Standard
  user's events rendered on the frozen week page — the same
  query, so the counts agree on any day. Proved with a
  fake-day harness pinning `date.today()` to both days:
  Sunday 8 == 8, Monday 7 == 7.

## 3.6.0 — 2026-11-29

### Added

- **View-as (live app):** Admins get a "View as" select in the
  header to preview the app as Supervisor or Standard, the
  way business-hub does it. The choice lives in the session
  and is applied in the one place every route reads the role
  from, so all visibility rules, the nav, and admin-only
  pages follow it with no per-route changes. It is a
  downgrade only: the email never changes, so a previewing
  Admin sees their own rows under Standard rules, never
  another user's data. A yellow "Viewing as …" badge marks
  the preview, and choosing Admin clears it. Non-admins
  cannot set it (403), and the preview clears on logout.
- **View-as (Pages freeze):** every page is now frozen once
  per role — Admin, Supervisor, Standard — by logging in as
  that role's demo user, so a Standard render genuinely
  contains only that user's rows, pins, and events (real
  rendered HTML, not JavaScript hiding). The banner on every
  frozen page carries a "View as" select linking to the same
  page as each role, and navigating a frozen page stays in
  the same role view. Pages a role cannot see (Users for
  anyone but Admin, Classroom for Standard) are frozen as
  the real 403 page that role gets. The frozen mileage CSV
  and schedule .ics are per-role too (Standard: 2 rows, 8
  events), so a Standard page never offers the Admin export.
  The freeze now builds 47 files, up from 16.
- **Reusable error page:** 403 and 404 now render one
  shared template inside the app shell (nav, theme, logout,
  a way home) instead of Flask's bare default page. A 403
  names the role the page needs and who you are signed in
  as; a 404 names the missing path. An unauthenticated user
  hitting a role-gated page is redirected to login with
  `?next=` and an explanation, and lands on the page they
  asked for after logging in.

### Fixed

- **Open redirect on login:** `?next=` is now honoured only
  for same-site paths — a crafted login link can no longer
  bounce a user off-site after login.
- **Header crowding:** the header could wrap and overlap at
  1280px once the View-as select joined it. The brand and
  the user/role text never wrap now, and the identity text is
  shown from the xl breakpoint up.

## 3.5.4 — 2026-11-29

### Fixed

- **Info button now sits at the right edge of the map card
  header.** It was landing mid-header: AdminLTE's
  `.card-header::after` clearfix is a zero-width flex item,
  so `justify-content-between` treats it as a third item and
  parks the button in the middle. The button now carries
  `ms-auto`, which pushes it flush right (16px from the edge,
  the header padding).
- **Gap restored between the top cards and the records card.**
  It was 0px, not the usual 16px: the `h-100` cards swallow
  their `margin-bottom` into the row, so the row itself now
  carries `mb-3`.

## 3.5.3 — 2026-11-29

### Changed

- **Map legend moved into a modal:** the legend sat under the
  map and made the map card twice as tall as the clock card.
  It now lives in a "Clock-in map key" modal, opened by an
  "i" button at the top right of the map card's header. The
  pins themselves are clickable for name, email, and time, so
  nothing is lost by moving it.
- **Top cards are equal height:** both cards now stretch to
  the row height (`h-100`), so the clock card is exactly as
  tall as the map card (514px each in a real browser at
  1280px). The card macro gained optional `cls` and
  `info_modal` parameters for this; other pages are
  unaffected.

## 3.5.2 — 2026-11-29

### Changed

- **Clock in/out and the map are side by side:** the two
  cards share one row, half-width each on wide screens, and
  stack on narrow ones (below 992px). With no pins to show
  the clock card takes the full width. The records table
  stays full-width underneath.

### Added

- **GPS button on the map:** a crosshair control under the
  home button, sharing the "Use my location" behaviour — it
  fills the clock-in latitude and longitude, pans the map to
  where you are (zoom 13), and drops a "You are here" marker
  that moves instead of duplicating on repeat. "Use my
  location" now calls the same function, so it pans the map
  too. Works on the frozen site as well (geolocation and the
  pan run in the browser; Clock In itself still does not
  submit there).

## 3.5.1 — 2026-11-29

### Fixed

- **Pill test only passed on weekends:** the demo seed creates
  a Weekend Support event only when today is a weekend
  (offsets 0 and 14 share today's weekday), so the kanban
  pill test failed on a Monday with no weekend pill to assert
  on. The test now inserts its own Weekend Support on this
  week's Sunday. Two more date-fragile tests fixed in the same
  pass: the month-grid test computed its row count from the
  calendar instead of hardcoding November 2026 (6 rows), and
  the .ics tests use Monday of the current week instead of a
  hardcoded 2026-11-23 that the seed would stop covering.
  No app code changed.

## 3.5.0 — 2026-11-29

### Added

- **Multi-user filter chips:** the Schedule filter is now one
  toggle chip per user (colour dot + name) instead of a
  Ctrl+click multi-select box. Click each person to add or
  remove them, then Show. The chips work on the frozen site
  too, filtering in the browser as soon as you click one.
- **Clear:** a Clear button next to Show drops the user
  filter (and only the user filter) — on the frozen site it
  reloads the page, which shows everyone again.
- **Export (.ics):** an Export button downloads the current
  schedule view as an .ics file — same view, anchor, and user
  filter as the page, so filter to one person and send them
  their calendar. The frozen site downloads the default
  week's demo calendar (`schedule.ics`).
- **Print:** a Print button prints the schedule with the
  sidebar, header, footer, and filters hidden, black text on
  white (dark-mode light text would vanish on paper), and
  day-cards kept whole across pages. Print to PDF from the
  browser for a PDF copy.
- **Assignable user colours:** the Users tab has a Colour
  column with a colour picker per user. The stored colour
  overrides the palette for that user only — map pins,
  schedule dots, and filter chips all follow it — and Reset
  restores the palette colour. Stored as `users.color`
  (added in place to existing databases).

## 3.4.3 — 2026-11-29

### Fixed

- **Filter users did nothing on the Pages site:** the freeze
  disables form submission (there is no server), so Show
  never ran. The frozen schedule pages now filter in the
  browser: every event carries `data-user-email` and an
  injected script hides the ones that do not match the
  selection, applying on selection change and on Show. The
  live app was never broken — its filter runs server-side
  (verified: Jane-only drops Monday from 8 events to 2).

### Changed

- **Kanban pills show the shift, not the type:** the Work /
  Meeting / On-Call words are dropped from the week and
  2-week pills and the pill text is the shift title
  (Regular Shift, Project Sync, Weekend Support), coloured
  by type like the month badges. The time range stays on the
  line below; the full range is the pill's tooltip. The
  Calendar Legend card still explains the colours.
- **Previous / Next are buttons now** (`btn-outline-secondary`)
  instead of plain text links.

## 3.4.2 — 2026-11-29

### Changed

- **Schedule events show the person, not a bare email:** each
  event now leads with the person's full name, bold, with
  their per-user colour dot — the same colour as their
  attendance map pin, from the same roster-order palette
  (now shared code in `workspace_monitor/user_colors.py`).
  The email wrapped mid-word in the narrow day-cards and
  said nothing at a glance. List keeps the email as a muted
  second line under the name; month badges show the name on
  its own line under the time and title. The type badges are
  unchanged — their colour still carries the kind of work.

## 3.4.1 — 2026-11-29

### Fixed

- **Schedule view pills did nothing on the Pages freeze:**
  the freeze stripped every schedule link's query string, so
  all four pills pointed at `schedule.html` (the week view).
  The freeze now builds all four views as separate files
  (`schedule.html`, `schedule-fortnight.html`,
  `schedule-month.html`, `schedule-list.html`) and the
  switcher and previous/next links point at the right file.

### Changed

- **Week and 2 weeks are kanban boards now:** one card per
  day, seven across (two rows for 2 weeks), wrapping sooner
  on narrower screens. The flat chronological table is the
  List view, which is what that layout always was. Month is
  unchanged (a real calendar grid).

## 3.4.0 — 2026-11-29

### Added

- **Schedule views:** the Schedule page now has four views,
  switched by pills that keep the user filter — Week (one row
  per day, the default), 2 weeks (two week tables), Month (a
  real calendar grid, Monday first, out-of-month days muted,
  events as time + title badges coloured by type), and List
  (a flat chronological table for 30 days from the anchor).
  Previous/next steps by the view's span (week, 2 weeks,
  month, 30 days). Standard users still see only their own
  events in every view. All four views are server-rendered,
  so the Pages freeze keeps working (it freezes the default
  week view).
- **Home cards link to their pages:** each Home small-box now
  has an AdminLTE "More info" footer link to the page it
  counts (Users, Attendance, Mileage). The Users link is
  Admin-only, like the page — anyone else would land on a
  403, so they get no link.

## 3.3.1 — 2026-11-29

### Changed

- **Map pins are pins again:** v3.3.0 drew per-user colours as
  Leaflet circle dots, which read as dots rather than
  locations. Markers are back to `L.marker` with a pin-shaped
  SVG icon coloured per user (same 20-colour roster palette,
  same legend and table dots). The SVG is a data URI, so the
  Pages freeze stays self-contained with no extra assets.
- **Map reset button:** a home button (top left, under the
  zoom controls) restores the initial centre and zoom after
  the map has been panned or zoomed.

## 3.3.0 — 2026-11-29

### Added

- **Attendance records are filterable:** search by name, email
  or location, filter by user (Admin/Supervisor only —
  Standard users always see only their own rows) and by
  open/closed status, sort by newest/oldest, user A–Z or
  location A–Z, page size 10/20/50/100 (default 20), and a
  server-side "Load more" with a "Showing X of Y records"
  count.
- **Per-user map pins:** each user gets one colour from a
  20-colour palette by roster order, used for their Leaflet
  pin, their table dot and their legend entry, so pins are
  distinguishable at a glance. (A first attempt coloured by
  email hash and gave three demo users the same teal.)

### Changed

- **Clock In / Out buttons:** they now share one toolbar —
  Clock In (green), Use my location (outline), Clock Out
  (red) — via the HTML `form` attribute, so Clock Out no
  longer lands alone on a second line. Each button is
  disabled when it does not apply (Clock In while clocked
  in, Clock Out while not), and the card states plainly
  whether you are clocked in.
- **Pages workflow is split** into build and deploy jobs, per
  the standing rule: a single job that uploads and deploys
  hits the "Found 0 artifact(s)" transient, and re-running a
  failed deploy re-uploads a second artifact that
  deploy-pages refuses. Actions bumped to current majors
  (checkout v7, setup-python v7, configure-pages v6,
  upload-pages-artifact v5, deploy-pages v5; CI likewise
  checkout v7 / setup-python v7). All five tags verified
  against the real action repos before shipping.

## 3.2.1 — 2026-11-06

### Fixed

- **Freeze banner in dark mode:** the "Static demo freeze"
  banner was a hardcoded pale-yellow box (`#fff8e1`), which
  was unreadable in dark mode — light text on a pale
  background. It is now Bootstrap's `alert-warning`, whose
  colours follow `data-bs-theme`, so it reads in light and
  dark alike.
- **Stacked cards touched:** AdminLTE sets
  `.card { margin-bottom: 0 }`, so the vertical card stacks
  on every sub-page had no gap between them. `style.css`
  (loaded after `adminlte.min.css`) now restores
  `.card { margin-bottom: 1rem }`.

## 3.2.0 — 2026-11-02

### Changed

- **AdminLTE 4 shell:** the whole app now renders in an
  AdminLTE 4.10.0 shell on Bootstrap 5.3.8 (vanilla JS, no
  jQuery, MIT) with a collapsible sidebar grouped as Main /
  People / Operations, role-gated exactly as before (Users
  Admin-only, Classroom Admin/Supervisor). Every page's
  sections are AdminLTE cards via a reusable Jinja macro
  (`templates/components/cards.html`: `card()` and
  `widget_card()`), and Home's three counts are AdminLTE
  small-box widgets. All tables use Bootstrap table styling
  and all forms use Bootstrap controls; routes, session
  auth, CSRF, SQLite schema, and demo data are unchanged.
- **Theme via `data-bs-theme`:** the light/dark toggle now
  flips Bootstrap/AdminLTE's `data-bs-theme` instead of a
  custom `data-theme`. Behaviour is unchanged: system
  preference by default, saved choice wins, no flash before
  load, and the saved `wm-theme` localStorage key carries
  over from v3.0.1/v3.1.0.
- **Vendor, don't CDN, the shell:** AdminLTE, Bootstrap,
  and Bootstrap Icons are vendored under
  `static/vendor/` (with a `THIRD_PARTY_NOTICES.md`
  recording their MIT licences), so the app and the Pages
  freeze work offline. Leaflet maps on Attendance/Distance
  still use their CDN, as before.
- **Screenshots:** all README screenshots re-captured
  from the real Flask app on the demo dataset, showing the
  AdminLTE shell.

### Still open (unchanged)

- Schedule write endpoints, mileage approval workflow,
  audit log, self-service password reset (admin reset
  above is not self-service), Alembic migrations.

## 3.1.0 — 2026-11-02

### Added

- **Users (Admin only):** `/users` — list internal login
  accounts, create users (bcrypt, min 8 characters), update
  role/department/title, suspend/reactivate, and
  admin-initiated password reset. No delete (suspend
  instead, so history stays intact); admins cannot suspend
  themselves and the last Admin cannot be demoted.
  External people stay in Directory, not here.
- **Collateral:** `/collateral` — CRUD for pamphlets,
  business cards, and flyers (quantity, reorder level,
  unit cost, vendor, status), a below-reorder-level list,
  and a mail-out log that reduces stock by recipients
  sent. Items with mail-out history cannot be deleted.
- **HR & hiring:** `/hr` — employee roster (pay-cycle
  hours Admin-only; Supervisors see the roster without
  pay data; Standard users see only their own row),
  job-description CRUD, and links to the Indeed
  Employer Dashboard and Indeed's post-a-job page.
  No Indeed sync (partner approval required) and no
  scraping — application counts are manual.
- **Voice (manual only):** `/voice` — staff-entered
  call/voicemail log with an open follow-up count and a
  link to Google Voice. No live sync: Google Voice has
  no public API, and the page says so.
- **Classroom (read-only, Admin/Supervisor only):**
  `/classroom` — with
  `WORKSPACE_MONITOR_CLASSROOM_TOKEN` set, lists courses
  and coursework live from the Classroom API (read-only
  scopes, nothing stored in this app's database);
  without a token it shows setup steps, never fake
  courses. Live Google verification is still the owner's
  gate (their Cloud project and token).
- Pages freeze now covers all 12 frozen files (11 content
  pages + login), including the five new ones; demo seed
  includes collateral, job postings, and voice logs.

### Still open (unchanged)

- Schedule write endpoints, mileage approval workflow,
  audit log, self-service password reset (admin reset
  above is not self-service), Alembic migrations.

## 3.0.1 — 2026-10-31

### Added

- Light/dark theme: pages follow the device's
  `prefers-color-scheme` by default, and a Dark/Light button in
  the header toggles it. The toggle saves to `localStorage`
  (`wm-theme`); a saved choice always beats the system
  preference, and with no saved choice the page keeps
  following system changes. The theme is set before the
  stylesheet loads, so there is no light flash on a
  dark-preferring device. It works on the login page and on
  the static Pages freeze too. All colours are CSS variables;
  Leaflet map tiles stay light (they come from OpenStreetMap).

## 3.0.0 — 2026-10-31

### Changed — BREAKING: Flask rebuild, supersedes the FastAPI + Streamlit build

- **Stack:** Flask + Jinja2, app factory, one process
  (`workspace_monitor` top-level package, no `sys.path` hacks),
  replacing FastAPI + Streamlit (two processes). The database
  schema, demo seed (15 users, 75 attendance rows), role
  rules, and feature set are carried over unchanged; only the
  web layer changed. FastAPI endpoints (`/api/*`, `/docs`) and
  Streamlit pages are removed.
- **Auth:** server-side Flask sessions (signed cookie holding
  only the email, re-checked against the database on every
  request) + per-session CSRF tokens on all POST forms,
  replacing JWTs. Logout clears the session; no token
  revocation table is needed. Failed-login rate limiting
  (5 per IP per 15 minutes) and suspended-user blocking are
  kept.
- **Pages freeze:** `scripts/freeze.py` replaces the v2
  screenshot gallery. The Flask test client renders real HTML
  for login, home, attendance, schedule, mileage, directory,
  and distance (plus `mileage.csv`) from a throwaway demo
  database — no browser, no running server. Navigation and
  reading work on Pages; forms are disabled and a banner says
  so. The workflow no longer installs Playwright/Chromium.
- **Schedule:** server-rendered week view instead of a
  JavaScript calendar widget, which is what makes the freeze
  work (the table is in the HTML).
- **Mileage bulk upload:** still one transaction, now via
  CSV/Excel parsing in the Flask route (no pandas, no per-row
  HTTP requests).
- **Screenshots:** all README screenshots re-captured from
  the real Flask app on the demo dataset, including a new
  directory shot; distance shot is a real Nominatim/OSRM
  route (43.11 miles, 62.66 minutes).
- **Tests:** 21 tests via the Flask test client (throwaway
  app + database per test), covering the same ground as v2
  plus CSRF and the freeze build. The stale-cache bug that
  cleared the session on every login, and the empty-token
  CSRF bypass (empty form token matching an empty session
  token), were both found by these tests and fixed.
- **Dependencies:** Flask, bcrypt, openpyxl, polyline,
  requests, email-validator only. FastAPI, uvicorn, PyJWT,
  Streamlit, streamlit-calendar, streamlit-js-eval, and pandas
  are gone.

### Still open (unchanged from v2)

- Schedule write endpoints, mileage approval workflow, audit
  log, password reset, Alembic migrations, single settings
  object for the database path (currently env-driven at
  import for the database module, config-driven in the app).

## 2.2.1 — 2026-10-31

### Fixed

- README Architecture diagram did not render on GitHub: the
  Mermaid labels contained literal `\n` sequences, which
  GitHub's Mermaid parser rejects (parse error at the
  `API["FastAPI backend..."]` node). All labels are now
  single-line, with no `\n` in the diagram. No code changed.


## 2.2.0 — 2026-10-31

### Added

- Pages screenshot freeze: `scripts/capture_freeze.py` runs the
  real app against the demo seed, screenshots sign-in, home,
  attendance, schedule, mileage, directory, and distance pages,
  and builds a static gallery (`freeze-site/index.html`).
  `.github/workflows/pages-freeze.yml` runs it on every push to
  `main` and deploys to GitHub Pages. The gallery is viewing
  only — it is not the interactive app. One-time setup: repo
  Settings → Pages → Source: GitHub Actions; published URL is
  https://enonymous1.github.io/workspace-monitor/
- `freeze-site/` is gitignored (generated by CI, never committed).

### Notes

- Freeze screenshots are cropped above the map sections on the
  attendance and distance pages: Streamlit's Mapbox tiles fail
  in headless capture, and the captions say so. The route
  result itself (e.g. 43.11 miles Stafford → Culpeper) is real
  Nominatim/OSRM output, not mocked.
- CI for the freeze needs Playwright + Chromium; the regular
  test workflow (`ci.yml`) is unchanged and does not run the
  freeze.


## 2.1.0 — 2026-10-31

Staff-review implementation (from the 2026-10-31 staff review,
delivered separately and not part of this repo). Verified:
ruff clean, ruff format clean, 39/39 pytest tests pass from
a fresh extraction.

### Breaking changes

- **Auto-seed is now opt-in.** `WORKSPACE_MONITOR_AUTO_SEED`
  defaults to `0`; a fresh database is empty until you run
  `python scripts/seed_demo.py` (or set the variable to `1`
  for a demo run). v2.0 seeded any empty database by default,
  which could silently put demo users into a production DB.
- **Pre-v2.1 JWTs are rejected.** Tokens issued before this
  release have no `jti` and cannot be revoked; they are
  refused outright. Re-login after upgrading (old tokens
  expire within 8 hours anyway).
- **Posting `status` on mileage is now a 422.** v2.0 accepted
  it and silently dropped it; the create schema forbids extra
  fields so the contract is explicit.

### Security

- `POST /api/logout` revokes the token's `jti` server-side;
  revoked tokens are rejected on every request.
- Failed-login rate limiting per IP (5 failures in 15
  minutes → 429; configurable via
  `WORKSPACE_MONITOR_LOGIN_MAX_FAILURES` /
  `WORKSPACE_MONITOR_LOGIN_WINDOW_SECONDS`). This is
  per-process — production deployments should also
  rate-limit at the reverse proxy.
- Clock-in/out timestamps are UTC, not naive local time.

### Added

- `GET /api/stats` — dashboard counts via `COUNT(*)`, fixing
  home-page metrics that previously capped at the list limit
  of 100 rows.
- `POST /api/mileage/bulk` — up to 500 entries in one
  transaction, replacing the frontend's one-request-per-row
  upload (which left half-imported files on failure).
- `GET /api/schedule` now accepts `start`/`end` date filters.
- Typed `AuthContext` (frozen dataclass) replaces the untyped
  auth `dict`; shared `Pagination` dependency replaces seven
  copy-pasted limit/offset blocks.
- Frontend `ApiError` taxonomy: 401 → "session expired",
  429 → rate-limit message, backend-down → a clear message;
  raw exception text is no longer shown to users.
- Distance page: Nominatim/OSRM calls now have 10 s timeouts,
  use HTTPS for OSRM, and cache only successes (failures are
  no longer cached for an hour).
- Indexes on all list-query columns, a partial unique index
  on open attendance shifts (concurrent clock-ins now fail
  closed), WAL mode, and per-connection foreign-key
  enforcement. `ruff format` is now enforced in CI.

### Fixed

- `hr_data.clock_in_status` is derived from open attendance
  shifts instead of a stale stored flag that clock-in/out
  never updated.
- Successful logins now update `last_login_time` (v2.0 left
  the seed timestamp in place).
- Mileage bulk upload normalizes Excel timestamps to
  `YYYY-MM-DD` (v2.0 stored them as datetime strings) and
  validates required columns before uploading.
- Attendance page uses the shared `api_client` for backend
  calls instead of raw `requests` (the last page still doing
  so); mileage date and contact email are validated by
  Pydantic (`date` type, `EmailStr`); route polylines are
  capped at 1,000,000 characters.
- `pyproject.toml` version and the FastAPI app version are
  pinned together by `tests/test_version.py`, so a bump in
  one place cannot drift from the other.

### Still open (not in this release)

- Full router + repository split (endpoints still live in
  `main.py`, now with typed auth and pagination), Alembic
  migrations (the hand-rolled `ALTER TABLE` check in
  `init_db` remains), a single settings object (config is
  still read from `os.environ` in several modules), the
  `src/` + `sys.path` package layout, and a schedule/mileage
  approval workflow. These are the next review items, not
  hidden gaps — see the review's §3.2 order.

## 2.0.0 — 2026-10-26

Full modernization of the v1 FastAPI + Streamlit dashboard. The
stack is unchanged (Streamlit kept, rather than rewritten in
Flask/Jinja, to keep the change reviewable); everything below is
what was actually changed and verified.

### Breaking changes

- **Login now requires a password.** `POST /api/login` takes
  `email` + `password` and returns a signed JWT. v1 accepted an
  email alone and returned the literal token `email:role`; those
  tokens are now rejected with 401.
- **Demo credentials are explicit.** All demo users share
  `Demo1234!` unless `WORKSPACE_MONITOR_DEMO_PASSWORD` is set
  before seeding. Do not seed demo data in production.
- **The database file is no longer tracked.** `monitor.db` was
  committed in v1; it is gitignored now and created/seeded at
  runtime. Existing deployments should delete the tracked copy
  and let the backend recreate it, or keep it and run the
  automatic `password_hash` column migration (see below).
- **Tokens are no longer persisted in browser localStorage.**
  Closing the tab logs you out.

### Security fixes

- Real auth: bcrypt password hashes + HS256 JWTs
  (`WORKSPACE_MONITOR_SECRET_KEY`, ephemeral per-process secret
  when unset, with a warning). Every request re-validates the
  user against the database (unknown/suspended users get 401).
- One `Role` enum (`Admin`/`Supervisor`/`Standard`) with
  case-insensitive normalization, fixing v1's case bugs:
  admin-only views in attendance, schedule, and mileage compared
  against lowercase `"admin"` and never matched, and contact
  create/delete denied real Admins for the same reason.
- Mileage attribution: standard users are always recorded as
  themselves, regardless of `user_email` in the request body.
- Coordinate validation on clock-in/out (latitude/longitude
  ranges) and `miles > 0` on mileage entries.
- Nominatim User-Agent is now an honest app identifier instead
  of a browser string.

### Fixed

- Schedule Previous/Next buttons: they read the view-mode radio's
  variable before the widget was created, so clicking them raised
  a NameError on that rerun. The persisted radio value is now
  read before the buttons.
- Distance calculator auth: it read session key `token` while
  every other page used `auth_token`, so its API calls went out
  unauthenticated. All pages now share `utils.api_client`.
- Schedule admin filter no longer uses a hardcoded 4-user list;
  it fetches the user list from the API (same for mileage).
- `run_app.py`: waits for `/health` instead of sleeping 2s, and
  terminates both child processes on Ctrl+C (v1 orphaned them).
- README converted from UTF-16LE (which git treated as binary)
  to UTF-8, and rewritten as a landing page.
- Home dashboard is no longer a stub: it shows live user,
  attendance, and pending-mileage counts, or a backend-unreachable
  warning.

### Structure / hygiene

- Restored `.gitignore` (v1's last commit deleted it) and removed
  tracked `__pycache__/` and `monitor.db` from version control.
- Added `.gitattributes` (LF line endings), `pyproject.toml`
  (pinned dependencies, ruff, pytest config), and a pinned
  `requirements.txt` that now includes the previously missing
  `pandas`, `polyline`, `streamlit-js-eval`, `streamlit-calendar`,
  and `openpyxl` — a fresh v1 install could not run the pages.
- Schema and seed split: `init_db()` creates tables only and
  adds `password_hash` to a pre-v2 database; `seed_demo_data()`
  (also `scripts/seed_demo.py`) inserts one deterministic dataset
  and is a no-op on a non-empty database. v1 seeded randomly on
  every empty database.
- List endpoints accept `limit` (1–500, default 100) and `offset`.
- Added `GET /health`, a startup lifespan (schema + optional
  auto-seed), and `GET /` unchanged.
- Tests: 24 pytest tests (auth unit tests, API behaviour
  including forged tokens, role visibility, mileage spoofing,
  contact permissions, clock-in/out rules, route-cache
  round-trip, seed idempotence, frontend client headers),
  plus ruff and GitHub Actions CI. One test caught a real v2 bug
  during development: normalizing a `Role` enum re-stringified
  it to `"Role.ADMIN"` and demoted privileged users — fixed, with
  a regression test.
- MIT LICENSE (holder enonymous1).

### Not changed

- Feature set: attendance, schedule, mileage, directory, and
  distance calculator behave as in v1 for legitimate users.
- The Google/ADP-flavoured model names are kept for
  compatibility, with a note that they describe local rows, not
  live integrations — v1 never called Google or ADP, and v2
  doesn't either.
- Distance routing still uses the public Nominatim/OSRM demo
  endpoints; it is not a production routing service.
