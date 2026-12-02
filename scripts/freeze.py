"""Build a static Pages freeze of workspace-monitor (Flask build).

Unlike the v2 screenshot gallery, this freeze is real HTML:
the Flask test client logs in as a demo user, requests each
page, and writes the rendered templates to ``freeze-site/``.
Visitors can click through home, attendance, schedule,
mileage, directory, distance, collateral, HR, Voice,
Classroom, and Users pages and read the demo
data — navigation, tables, and the Leaflet maps work in the
browser (map tiles and Leaflet come from their CDNs; the
AdminLTE shell itself is vendored under static/vendor/, so
its CSS/JS are copied into freeze-site/static/ with the rest
of the static files and need no network).

What still does not work, because Pages has no server:
login/logout, clock-in/out, mileage add/upload, contact
add/delete, and distance calculation. Forms in the frozen
copy are disabled and a banner says so; nothing is faked
as interactive. The frozen database is a throwaway temp
file seeded with the fictional demo dataset, never the
user's real database.

Per-role views: every page is frozen once per role (Admin,
Supervisor, Standard), by logging in as that role's demo
user — real rendered HTML, not JavaScript hiding. A Standard
render genuinely contains only that user's rows, pins, and
events, the way the live app serves them. The banner on
every frozen page carries a "View as" select that links to
the same page as each role, so visitors can see what a
lower role sees. Pages a role cannot see (Users for anyone
but Admin, Classroom for Standard) are frozen as the real
403 error page that role gets. The login page is frozen
once, pre-login, with no role switcher. The live app's
header View-as form is stripped from frozen pages — the
banner select is its frozen equivalent.

Usage, from the repo root:

    python scripts/freeze.py --out freeze-site

Local preview: serve the output directory (do not just open
the file, so relative links resolve the same way Pages does):

    python -m http.server --directory freeze-site 8000

In CI, ``.github/workflows/pages.yml`` runs this
script and deploys ``freeze-site`` to GitHub Pages.
"""

from __future__ import annotations

import argparse
import re
import shutil
import tempfile
from datetime import date, timedelta
from pathlib import Path

# (route, output file) for the Admin render. Other roles get
# the same name with -supervisor / -standard before the
# extension (attendance-standard.html). Schedule is frozen
# once per view (week / month / list): the view switcher is
# a set of real links, so each view needs its own file — a
# single schedule.html with the query string stripped made
# every pill point at the same page and clicking did nothing.
# The previous/next anchors live in schedule_anchor_pages
# below, so the content card's prev/next step for real
# instead of pointing at the same file.
PAGES = [
    ("/login", "login.html"),
    ("/", "index.html"),
    ("/attendance", "attendance.html"),
    ("/schedule", "schedule.html"),
    ("/schedule?view=month", "schedule-month.html"),
    ("/schedule?view=list", "schedule-list.html"),
    ("/mileage", "mileage.html"),
    ("/directory", "directory.html"),
    ("/distance", "distance.html"),
    ("/collateral", "collateral.html"),
    ("/hr", "hr.html"),
    ("/voice", "voice.html"),
    ("/classroom", "classroom.html"),
    ("/users", "users.html"),
]

# (role, demo user). All three demo accounts share the demo
# password; each render is that user, so the frozen pages
# show exactly what the live app shows them.
ROLES = [
    ("admin", "admin@example.com"),
    ("supervisor", "jane.doe@example.com"),
    ("standard", "user@example.com"),
]
ROLE_LABELS = {"admin": "Admin", "supervisor": "Supervisor", "standard": "Standard"}
DEMO_PASSWORD = "Demo1234!"

PAGE_FILES = dict(PAGES)


def schedule_anchor_pages(today: date) -> list[tuple[str, str]]:
    """Previous/next schedule files, two pairs per view.

    The live app's prev/next step by the view's span, so the
    frozen copy needs the neighbouring anchors rendered too —
    otherwise prev/next point at the same file and do nothing.
    Two steps either side, because one step is where the
    demo's edge showed: with only ±1, the second click had
    nowhere to go and fell back to the current week, which
    read as the page auto-resetting to today. Beyond ±2 the
    prev/next links are disabled (see rewrite_html) instead
    of resetting. The anchors come from the route's own
    _view_range, so the frozen files are exactly the weeks
    the live buttons link to; the current anchor is Monday
    of this week, the same default the route uses.
    """
    from workspace_monitor.routes.schedule import _view_range

    anchor = today - timedelta(days=today.weekday())
    pages: list[tuple[str, str]] = []
    for view in ("week", "month", "list"):
        _, _, prev_anchor, next_anchor = _view_range(view, anchor)
        _, _, prev2_anchor, _ = _view_range(view, prev_anchor)
        _, _, _, next2_anchor = _view_range(view, next_anchor)
        stem = "schedule" if view == "week" else f"schedule-{view}"
        pages.append(
            (f"/schedule?view={view}&week_start={prev2_anchor.isoformat()}", f"{stem}-prev2.html")
        )
        pages.append(
            (f"/schedule?view={view}&week_start={prev_anchor.isoformat()}", f"{stem}-prev.html")
        )
        pages.append(
            (f"/schedule?view={view}&week_start={next_anchor.isoformat()}", f"{stem}-next.html")
        )
        pages.append(
            (f"/schedule?view={view}&week_start={next2_anchor.isoformat()}", f"{stem}-next2.html")
        )
    return pages


def role_filename(filename: str, role: str) -> str:
    """Per-role file: Admin keeps the plain name, other roles
    get -supervisor / -standard before the extension."""
    if role == "admin":
        return filename
    stem, dot, ext = filename.rpartition(".")
    return f"{stem}-{role}.{ext}"


def role_href_map(role: str, pages: list[tuple[str, str]] | None = None) -> dict[str, str]:
    """Route -> frozen file for one role, so navigating a
    frozen page stays in the same role view. /login and
    /logout always point at the single frozen login page."""
    mapping = {
        "/": role_filename("index.html", role),
        "/login": "login.html",
        "/logout": "login.html",
    }
    for route, filename in pages if pages is not None else PAGES:
        if route == "/login":
            continue
        mapping[route] = role_filename(filename, role)
    return mapping


def _schedule_key(view: str, week_start: str) -> tuple[str, str]:
    """(view, week_start) lookup key. Month anchors are the
    1st of the month either way: the route accepts any day in
    the month, so a link may carry the Monday (the
    current-week anchor) or the 1st for the same month —
    both must map to the same frozen file."""
    if view == "month":
        return (view, week_start[:7] + "-01")
    return (view, week_start)


def schedule_files_for_role(
    role: str, pages: list[tuple[str, str]], today: date
) -> dict[tuple[str, str], str]:
    """(view, week_start) -> frozen file for one role.

    The schedule's prev/next and pill links carry a
    week_start; this maps each one to its frozen file, so
    the link rewrite can send a prev/next click to the
    neighbouring anchor instead of the current file. The
    bare /schedule route is the current week.
    """
    import urllib.parse

    anchor = today - timedelta(days=today.weekday())
    mapping: dict[tuple[str, str], str] = {}
    for route, filename in pages:
        if not route.startswith("/schedule"):
            continue
        query = urllib.parse.parse_qs(urllib.parse.urlparse(route).query)
        view = query.get("view", ["week"])[0]
        week_start = query.get("week_start", [anchor.isoformat()])[0]
        mapping[_schedule_key(view, week_start)] = role_filename(filename, role)
    return mapping


def banner_html(role: str | None = None, role_links: dict[str, str] | None = None) -> str:
    """The static-demo banner.

    Bootstrap's alert-warning, not a hardcoded pale-yellow box:
    its background/text/border come from --bs-warning-*-subtle
    variables, which Bootstrap redefines for data-bs-theme="dark".
    The old inline style (#fff8e1) was unreadable in dark mode —
    light text on a pale yellow background.

    On a page frozen as a role the banner also carries the
    View-as select: real links to the same page rendered as
    each role. The login page gets the plain banner (role None).
    """
    text = (
        '<div class="alert alert-warning m-3" role="alert">'
        "<strong>Static demo freeze — not the live app.</strong> "
        "These pages were rendered from the fictional demo dataset. "
        "Navigation and reading work; login, clock-in/out, mileage "
        "add/upload, contact changes, user changes, and distance "
        "calculation do not submit here. Run the app locally with "
        "<code>python run_app.py</code> for the real thing."
    )
    if role is not None and role_links:
        options = "".join(
            f'<option value="{role_links[r]}"{" selected" if r == role else ""}>'
            f"{ROLE_LABELS[r]}</option>"
            for r, _ in ROLES
        )
        # Label + select in one nowrap span: the pair wraps to
        # the next line together, never split apart.
        text += (
            ' <span class="d-inline-flex align-items-center gap-1 text-nowrap">'
            '<label class="mb-0" for="freeze-view-as">View as:</label>'
            ' <select id="freeze-view-as" class="form-select form-select-sm'
            ' d-inline-block w-auto" onchange="location = this.value"'
            ' aria-label="View the frozen demo as a role">'
            f"{options}</select></span>"
        )
    return text + "</div>"


# The Pages freeze cannot submit the user filter (there is no
# server), so the frozen schedule pages filter in the browser
# instead: every event carries data-user-email, and this script
# hides the ones that do not match the checked chips (all shown
# when none is picked). It only runs where the filter chips exist.
FREEZE_FILTER_SCRIPT = """<script>
(function () {
  var boxes = document.querySelectorAll('input[name="user_emails"]');
  if (!boxes.length) return;
  function applyFilter() {
    var chosen = Array.prototype.filter.call(boxes, function (b) { return b.checked; })
      .map(function (b) { return b.value; });
    document.querySelectorAll('[data-user-email]').forEach(function (el) {
      // setProperty with 'important': the month badges carry
      // Bootstrap's .d-block (display: block !important),
      // which beats a plain inline display: none.
      if (!chosen.length
        || chosen.indexOf(el.getAttribute('data-user-email')) !== -1) {
        el.style.removeProperty('display');
      } else {
        el.style.setProperty('display', 'none', 'important');
      }
    });
    document.querySelectorAll('.day-card .card-body').forEach(function (body) {
      var events = body.querySelectorAll('[data-user-email]');
      if (!events.length) return;
      var anyVisible = Array.prototype.some.call(events, function (el) {
        return el.style.display !== 'none';
      });
      var note = body.querySelector('.freeze-no-events');
      if (!anyVisible && !note) {
        note = document.createElement('p');
        note.className = 'text-muted mb-0 freeze-no-events';
        note.textContent = 'No events.';
        body.appendChild(note);
      } else if (anyVisible && note) {
        note.remove();
      }
    });
  }
  boxes.forEach(function (b) { b.addEventListener('change', applyFilter); });
  var form = boxes[0].closest('form');
  if (form) form.addEventListener('submit', function (e) { applyFilter(); });
  // The date input: picking a date navigates to the frozen
  // anchor file that contains it (prev / current / next),
  // since the live fetch that re-anchors the view has no
  // server here. A date outside the frozen ±1 span stays
  // put, and the field is reset to the anchor so it never
  // shows a date the page is not showing. The anchor is the
  // input's value at load; the prev/next hrefs are the nav
  // links already on the page.
  var dateInput = document.querySelector('input[name="week_start"]');
  if (dateInput) {
    var anchorValue = dateInput.value;
    var navs = document.querySelectorAll('a.schedule-nav');
    var path = location.pathname.split('/').pop();
    var view = path.indexOf('month') !== -1 ? 'month'
      : path.indexOf('list') !== -1 ? 'list' : 'week';
    function parseDate(s) {
      var p = s.split('-');
      // The month view's title picker is a month input, so
      // its value is "YYYY-MM" — read it as the 1st.
      if (p.length === 2) return new Date(+p[0], +p[1] - 1, 1);
      if (p.length !== 3) return null;
      return new Date(+p[0], +p[1] - 1, +p[2]);
    }
    dateInput.addEventListener('change', function () {
      var picked = parseDate(dateInput.value);
      var anchor = parseDate(anchorValue);
      if (!picked || !anchor || navs.length < 2) { dateInput.value = anchorValue; return; }
      var target = null;
      if (view === 'month') {
        var diff = (picked.getFullYear() - anchor.getFullYear()) * 12
          + (picked.getMonth() - anchor.getMonth());
        if (diff === -1) target = navs[0].getAttribute('href');
        else if (diff === 1) target = navs[1].getAttribute('href');
      } else {
        var span = view === 'list' ? 30 : 7;
        var days = Math.round((picked - anchor) / 86400000);
        if (days >= -span && days < 0) target = navs[0].getAttribute('href');
        else if (days >= span && days < span * 2) target = navs[1].getAttribute('href');
      }
      if (target) location.href = target;
      else dateInput.value = anchorValue;
    });
  }
})();
</script>"""


# The frozen attendance page cannot submit its filter form
# (there is no server), so the whole form works in the
# browser instead: the freeze renders EVERY row (see main(),
# per_page=100) and this script applies the User, Search,
# Status, Sort, and Show controls over the full set, then
# paginates it in per_page chunks with a Load more button it
# creates itself. Day headers with no visible row hide too,
# and the "Showing X of Y" line is rewritten in the live
# format ("Showing 20 of 75 records."). Sorts by user or
# location flatten the table (headers hidden, rows re-appended
# in order); chronological sorts restore the day grouping.
# Limits, same as the live app's own: frozen search matches
# the email and location cells only — the full name the live
# search also matches is not rendered in the rows. The map
# pins do not follow the filter (they come from the embedded
# markers list); the table is what the filter narrows.
FREEZE_ATTENDANCE_FILTER_SCRIPT = """<script>
(function () {
  var form = document.getElementById('attendance-filters');
  if (!form) return;
  var userSelect = document.getElementById('user_email');
  var searchInput = document.getElementById('q');
  var statusSelect = document.getElementById('status');
  var sortSelect = document.getElementById('sort');
  var perPageSelect = document.getElementById('per_page');
  var showing = document.getElementById('attendance-showing');
  var table = document.querySelector('table');
  if (!table) return;
  var rows = Array.prototype.slice.call(
    document.querySelectorAll('tr[data-user-email]'));
  if (!rows.length) return;
  var firstTbody = table.querySelector('tbody');
  // Each row remembers its home tbody and its place in it,
  // so a chronological sort can put the grouping back.
  rows.forEach(function (row, i) {
    row._home = row.parentElement;
    row._index = i;
  });
  var originalOrder = rows.slice();
  var shown = 0;
  var matching = [];
  var loadMore = null;
  function rowMatches(row) {
    var cells = row.querySelectorAll('td');
    var user = userSelect ? userSelect.value : '';
    if (user && row.getAttribute('data-user-email') !== user) return false;
    var q = searchInput ? searchInput.value.trim().toLowerCase() : '';
    if (q) {
      var haystack = ((cells[0] ? cells[0].textContent : '') + ' '
        + (cells[3] ? cells[3].textContent : '')).toLowerCase();
      if (haystack.indexOf(q) === -1) return false;
    }
    var status = statusSelect ? statusSelect.value : 'all';
    if (status !== 'all') {
      var clockOut = cells[2] ? cells[2].textContent.trim() : '';
      if (status === 'open' && clockOut) return false;
      if (status === 'closed' && !clockOut) return false;
    }
    return true;
  }
  function sortRows(list) {
    var sort = sortSelect ? sortSelect.value : 'newest';
    if (sort === 'oldest') return list.slice().reverse();
    if (sort === 'user' || sort === 'location') {
      var col = sort === 'user' ? 0 : 3;
      return list.slice().sort(function (a, b) {
        var ta = a.querySelectorAll('td')[col].textContent.trim();
        var tb = b.querySelectorAll('td')[col].textContent.trim();
        return ta < tb ? -1 : ta > tb ? 1 : 0;
      });
    }
    return list.slice();
  }
  function applyVisibility() {
    var sort = sortSelect ? sortSelect.value : 'newest';
    var flat = sort === 'user' || sort === 'location';
    // Flat sorts: visible rows move into the first tbody in
    // order; hidden rows stay where they are (invisible).
    // Chronological sorts: every row goes home first.
    if (flat) {
      matching.slice(0, shown).forEach(function (row) {
        firstTbody.appendChild(row);
      });
    } else {
      originalOrder.forEach(function (row) {
        row._home.appendChild(row);
      });
    }
    rows.forEach(function (row) {
      row.style.display = 'none';
    });
    matching.slice(0, shown).forEach(function (row) {
      row.style.display = '';
    });
    document.querySelectorAll('tr.day-group-header').forEach(function (header) {
      if (flat) { header.style.display = 'none'; return; }
      var next = header.nextElementSibling;
      var anyVisible = false;
      // The header's count is the day's total under the
      // current filters — the same number the live app
      // renders — not the frozen all-users total, and not
      // just the rows Load more has revealed so far. Count
      // matching rows, not visible ones: with per_page=20
      // a 15-row day shows 5 rows on page 1 but its header
      // still reads 15. The count is rewritten from the
      // label each time, so clearing the filter restores
      // the original totals.
      var count = 0;
      while (next && !next.classList.contains('day-group-header')) {
        if (matching.indexOf(next) !== -1) count++;
        if (next.style.display !== 'none') anyVisible = true;
        next = next.nextElementSibling;
      }
      var th = header.querySelector('th');
      if (th) {
        var label = th.textContent.split(' — ')[0];
        th.textContent = label + ' — ' + count + ' record' + (count === 1 ? '' : 's');
      }
      header.style.display = anyVisible ? '' : 'none';
    });
    if (showing) {
      showing.textContent = matching.length === 0
        ? 'No records match these filters.'
        : 'Showing ' + Math.min(shown, matching.length)
          + ' of ' + matching.length + ' records.';
    }
    if (loadMore) {
      loadMore.style.display = matching.length > shown ? '' : 'none';
    }
  }
  function applyAll(reset) {
    var perPage = perPageSelect ? parseInt(perPageSelect.value, 10) || 20 : 20;
    matching = sortRows(originalOrder.filter(rowMatches));
    if (reset) shown = perPage;
    else shown = Math.min(shown + perPage, matching.length);
    applyVisibility();
  }
  function ensureLoadMore() {
    if (loadMore || !showing) return;
    loadMore = document.createElement('a');
    loadMore.id = 'attendance-load-more';
    loadMore.className = 'btn btn-outline-primary';
    loadMore.href = '#';
    loadMore.textContent = 'Load more';
    loadMore.addEventListener('click', function (e) {
      e.preventDefault();
      applyAll(false);
    });
    showing.parentNode.insertBefore(loadMore, showing.nextSibling);
  }
  // The frozen page renders with per_page=100 (every row);
  // start at the live default of 20.
  if (perPageSelect) perPageSelect.value = '20';
  ensureLoadMore();
  applyAll(true);
  [userSelect, statusSelect, sortSelect, perPageSelect].forEach(function (el) {
    if (el) el.addEventListener('change', function () { applyAll(true); });
  });
  var filterButton = form.querySelector('button[type="submit"]');
  if (filterButton) {
    filterButton.addEventListener('click', function () { applyAll(true); });
  }
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    applyAll(true);
  });
})();
</script>"""


# The frozen mileage page cannot submit its User filter
# (there is no server), so the dropdown filters the loaded
# rows in the browser instead: every row carries
# data-user-email, and this script hides the ones that do
# not match (all shown when "All" is picked). The totals
# line is recomputed from the visible rows, since the live
# page recomputes it per filter. The frozen page holds all
# 4 demo rows (the route's default limit is 100), so no
# pagination is involved. Runs only where the filter select
# exists — the Standard render has none.
FREEZE_MILEAGE_FILTER_SCRIPT = """<script>
(function () {
  var select = document.getElementById('mileage-user-filter');
  if (!select) return;
  var rows = document.querySelectorAll('tr[data-user-email]');
  if (!rows.length) return;
  var totals = document.getElementById('mileage-totals');
  var originalTotals = totals ? totals.innerHTML : '';
  function applyFilter() {
    var chosen = select.value;
    var miles = 0;
    var entries = 0;
    var verified = 0;
    rows.forEach(function (row) {
      var show = !chosen || row.getAttribute('data-user-email') === chosen;
      row.style.display = show ? '' : 'none';
      if (!show) return;
      entries++;
      var cells = row.querySelectorAll('td');
      miles += parseFloat(cells[4].textContent) || 0;
      if (cells[6] && cells[6].textContent.trim() === 'verified') verified++;
    });
    if (totals) {
      if (!chosen) totals.innerHTML = originalTotals;
      else totals.innerHTML = 'Total Miles: ' + miles.toFixed(1)
        + ' &nbsp; Entries: ' + entries + ' &nbsp; Verified: ' + verified;
    }
  }
  select.addEventListener('change', applyFilter);
  var form = select.closest('form');
  if (form) form.addEventListener('submit', function (e) {
    e.preventDefault();
    applyFilter();
  });
})();
</script>"""


# The frozen directory page cannot submit its search form
# (there is no server), so the Search button filters the
# loaded contacts in the browser instead: a row stays when
# its name, title, or email contains the query
# (case-insensitive), matching the live search. The frozen
# page holds all 17 demo contacts (the route's default
# limit is 100), so no pagination is involved. A "no
# contacts match" note appears when nothing does.
FREEZE_DIRECTORY_SEARCH_SCRIPT = """<script>
(function () {
  var input = document.getElementById('directory-search');
  if (!input) return;
  // The page has exactly one table: the contacts table (the
  // search form sits in its own card above it).
  var table = document.querySelector('table');
  if (!table) return;
  var rows = document.querySelectorAll('table tbody tr');
  if (!rows.length) return;
  var note = null;
  function applySearch() {
    var q = input.value.trim().toLowerCase();
    var visible = 0;
    // Re-query, don't reuse the load-time list: the delete
    // demo script can remove a row after load, and a removed
    // row must not count as visible (it would suppress the
    // "no contacts match" note for its own name).
    document.querySelectorAll('table tbody tr').forEach(function (row) {
      var cells = row.querySelectorAll('td');
      var haystack = [0, 1, 2].map(function (i) {
        return cells[i] ? cells[i].textContent : '';
      }).join(' ').toLowerCase();
      var show = !q || haystack.indexOf(q) !== -1;
      row.style.display = show ? '' : 'none';
      if (show) visible++;
    });
    if (visible === 0 && !note) {
      note = document.createElement('p');
      note.className = 'text-muted';
      note.textContent = 'No contacts match this search.';
      table.parentNode.insertBefore(note, table.nextSibling);
    } else if (visible > 0 && note) {
      note.remove();
      note = null;
    }
  }
  var form = input.closest('form');
  if (form) form.addEventListener('submit', function (e) {
    e.preventDefault();
    applySearch();
  });
})();
</script>"""


# The frozen users page simulates the status toggle in the
# browser: the confirm has no server to post to, so it flips
# the row's Status cell and the button itself (Suspend <>
# Activate, warning <> success, still the fixed 75px) and
# shows a note saying the change is demo-only. Reload
# restores the seeded rows — the frozen site is static
# files, nothing persists. The modal's own open/fill script
# already ships in the template; this only handles the
# confirm. The editor modal's submits stay inert: Add/Edit
# is not simulated.
FREEZE_USER_STATUS_DEMO_SCRIPT = """<script>
(function () {
  var form = document.getElementById('user-status-form');
  if (!form) return;
  var modalEl = document.getElementById('user-status-modal');
  var note = null;
  function showNote(text) {
    // Look up by id first: the color demo script shares this
    // page and its own note helper, so a note created by one
    // must be reused by the other, not duplicated.
    note = document.getElementById('freeze-demo-note');
    if (!note) {
      note = document.createElement('div');
      note.id = 'freeze-demo-note';
      note.className = 'alert alert-info alert-dismissible fade show';
      note.setAttribute('role', 'alert');
      note.innerHTML = '<span class="freeze-demo-note-text"></span>' +
        '<button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>';
      var table = document.querySelector('table');
      if (table) table.parentNode.insertBefore(note, table);
    }
    note.querySelector('.freeze-demo-note-text').textContent = text;
  }
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var email = document.getElementById('user-status-email').value;
    var btn = null;
    document.querySelectorAll('.user-status-toggle').forEach(function (b) {
      if (b.dataset.email === email) btn = b;
    });
    if (!btn) return;
    var suspending = btn.dataset.action === 'suspend';
    var row = btn.closest('tr');
    if (row) row.querySelectorAll('td').forEach(function (td) {
      var t = td.textContent.trim();
      if (t === 'Active' || t === 'Suspended') {
        td.textContent = suspending ? 'Suspended' : 'Active';
      }
    });
    btn.dataset.action = suspending ? 'reactivate' : 'suspend';
    btn.textContent = suspending ? 'Activate' : 'Suspend';
    btn.classList.remove(suspending ? 'btn-warning' : 'btn-success');
    btn.classList.add(suspending ? 'btn-success' : 'btn-warning');
    if (window.bootstrap && modalEl) {
      bootstrap.Modal.getOrCreateInstance(modalEl).hide();
    }
    showNote('Demo change — ' + btn.dataset.fullName + ' is now ' +
      (suspending ? 'Suspended' : 'Active') +
      '. Reload the page to restore the seeded demo data.');
  });
})();
</script>"""


# The frozen users page simulates the color picker too:
# the picker is a live input, so picking a color changes
# its displayed value while the dot beside it stays at the
# old color. This syncs the dot as the picker moves, and
# the change event shows the same demo note as the status
# toggle (reload restores the seed). The live app needs
# none of this: picking submits the form and the reload
# renders dot and picker from the stored color.
FREEZE_USER_COLOR_DEMO_SCRIPT = """<script>
(function () {
  var note = null;
  function showNote(text) {
    note = document.getElementById('freeze-demo-note');
    if (!note) {
      note = document.createElement('div');
      note.id = 'freeze-demo-note';
      note.className = 'alert alert-info alert-dismissible fade show';
      note.setAttribute('role', 'alert');
      note.innerHTML = '<span class="freeze-demo-note-text"></span>' +
        '<button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>';
      var table = document.querySelector('table');
      if (table) table.parentNode.insertBefore(note, table);
    }
    note.querySelector('.freeze-demo-note-text').textContent = text;
  }
  function syncDot(input) {
    var form = input.closest('form');
    var dot = form ? form.querySelector('.user-dot') : null;
    if (dot) dot.style.backgroundColor = input.value;
  }
  document.querySelectorAll('input[type="color"]').forEach(function (input) {
    input.addEventListener('input', function () { syncDot(input); });
    input.addEventListener('change', function () {
      syncDot(input);
      var row = input.closest('tr');
      var name = row ? row.querySelector('td').textContent.trim() : 'The user';
      showNote('Demo change — ' + name + "'s color is now " + input.value.toUpperCase() +
        '. Reload the page to restore the seeded demo data.');
    });
  });
})();
</script>"""


# The frozen directory page simulates the delete the same
# way: the confirm removes the row and shows a note saying
# reload restores it. The modal only opens from a row's
# Delete button, so the script remembers the last one
# clicked and removes its row.
FREEZE_DIRECTORY_DELETE_DEMO_SCRIPT = """<script>
(function () {
  var form = document.getElementById('contact-delete-form');
  if (!form) return;
  var modalEl = document.getElementById('contact-delete-modal');
  var note = null;
  function showNote(text) {
    // Look up by id first, like the users-page scripts: a
    // note created by one demo script is reused, not duplicated.
    note = document.getElementById('freeze-demo-note');
    if (!note) {
      note = document.createElement('div');
      note.id = 'freeze-demo-note';
      note.className = 'alert alert-info alert-dismissible fade show';
      note.setAttribute('role', 'alert');
      note.innerHTML = '<span class="freeze-demo-note-text"></span>' +
        '<button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>';
      var table = document.querySelector('table');
      if (table) table.parentNode.insertBefore(note, table);
    }
    note.querySelector('.freeze-demo-note-text').textContent = text;
  }
  var lastBtn = null;
  document.addEventListener('click', function (event) {
    var btn = event.target.closest('.contact-delete');
    if (btn) lastBtn = btn;
  });
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (!lastBtn) return;
    var row = lastBtn.closest('tr');
    var name = lastBtn.dataset.fullName;
    if (row) row.remove();
    lastBtn = null;
    if (window.bootstrap && modalEl) {
      bootstrap.Modal.getOrCreateInstance(modalEl).hide();
    }
    showNote('Demo change — ' + name +
      ' was removed from the directory. Reload the page to restore the seeded demo data.');
  });
})();
</script>"""


def rewrite_html(
    html: str,
    role: str | None = None,
    role_links: dict[str, str] | None = None,
    href_map: dict[str, str] | None = None,
    mileage_export: str = "mileage.csv",
    schedule_export: str = "schedule.ics",
    schedule_files: dict[tuple[str, str], str] | None = None,
) -> str:
    """Rewrite absolute Flask URLs to flat relative freeze URLs,
    disable forms, and inject the static-demo banner."""
    # The live header's View-as form is Admin-only and posts to
    # /view-as: it cannot work on Pages (and form.submit()
    # bypasses the onsubmit guard below), so strip it — the
    # banner's View-as select is the frozen equivalent.
    html = re.sub(r'<form id="view-as-form".*?</form>', "", html, flags=re.S)
    # The attendance dropdowns auto-submit live via inline
    # onchange="this.form.submit()": a programmatic submit
    # bypasses the onsubmit guard below and would reload the
    # frozen page (losing the selection), so strip it — the
    # frozen attendance filter script listens to the User
    # dropdown instead.
    html = html.replace(' onchange="this.form.submit()"', "")
    # The live schedule script fetches filtered pages from the
    # server to refresh just the content card; Pages has no
    # server, so strip it — the frozen pages filter in the
    # browser via FREEZE_FILTER_SCRIPT instead (and the
    # onsubmit guard below would block its fallback submit
    # anyway). The markers live in templates/schedule.html.
    html = re.sub(r"<!-- LIVE-ONLY-START -->.*?<!-- LIVE-ONLY-END -->", "", html, flags=re.S)
    # The editor's instruction in the Filters card promises
    # click-to-add/edit, but the frozen copy has no editor —
    # the controls are stripped by the LIVE-ONLY pass above.
    # Say so instead of leaving a promise the page cannot
    # keep. (The Standard render's "Read-only calendar for
    # your role" is already true on the freeze, so it stays.)
    html = html.replace(
        "Click a day to add an event, or an event to edit or delete it.",
        "The schedule editor needs the live app — this preview is read-only.",
    )
    # The editor's clickable events (event-open + the
    # data-event-* attributes the editor script reads) are
    # live-only too: without the script the class is a dead
    # affordance — a pointer cursor on an event that does
    # nothing — so strip the class, the attributes, and the
    # button/tabindex affordances with it.
    html = re.sub(r' class="event-open"', "", html)
    html = html.replace(" event-open", "")
    html = re.sub(r' data-event-(?:id|user|title|type|date|start|end)="[^"]*"', "", html)
    html = html.replace(' tabindex="0" role="button"', "")
    # Forms cannot submit on Pages: disable them, banner explains why.
    html = html.replace("<form", '<form onsubmit="return false;"')
    # Schedule view links (week / month / list, plus prev/next
    # in the same view) point at their frozen file for this
    # role. Jinja escapes the & in the query string to &amp;,
    # so both forms must be matched. This runs before the
    # generic query-string strip below, which used to collapse
    # every schedule link to schedule.html and made the pills do
    # nothing.
    suffix = "" if role in (None, "admin") else f"-{role}"
    if schedule_files is not None:
        # Prev/next first: these are the only links with the
        # schedule-nav class. A week_start inside the frozen
        # set goes to its file; outside it (beyond the ±2
        # anchors) the link is disabled with a title saying
        # why — it must never fall back to the current file,
        # which read as the page auto-resetting to this week.
        # This runs before the generic pass below, whose
        # hrefs no longer match a rewritten nav link.
        def _schedule_nav(match):
            view, week_start, label = match.group(1), match.group(2), match.group(3)
            target = schedule_files.get(_schedule_key(view, week_start))
            if target is not None:
                return f'<a class="btn btn-link schedule-nav" href="{target}">{label}</a>'
            span = {"week": "two weeks", "month": "two months", "list": "two months"}.get(
                view, "two steps"
            )
            return (
                '<a class="btn btn-link schedule-nav disabled" href="#"'
                ' onclick="return false;" tabindex="-1" aria-disabled="true"'
                f' title="Frozen demo: only {span} either side — run the live app to go further.">'
                f"{label}</a>"
            )

        html = re.sub(
            r'<a class="btn btn-link schedule-nav" href="/schedule\?view=(week|month|list)(?:&amp;|&)week_start=(\d{4}-\d{2}-\d{2})[^"]*">(‹ Previous|Next ›)</a>',
            _schedule_nav,
            html,
        )

        # Anchor-aware: a link's week_start picks its file, so
        # prev/next step to the neighbouring anchor instead of
        # the current file. What is left here are the view
        # pills and Clear, whose week_start is always the
        # current anchor — a week_start outside the frozen set
        # falls back to the current file for that view.
        def _schedule_href(match):
            view, week_start = match.group(1), match.group(2)
            target = schedule_files.get(_schedule_key(view, week_start))
            if target is None:
                stem = "schedule" if view == "week" else f"schedule-{view}"
                target = f"{stem}{suffix}.html"
            return f'href="{target}"'

        html = re.sub(
            r'href="/schedule\?view=(week|month|list)(?:&amp;|&)week_start=(\d{4}-\d{2}-\d{2})[^"]*"',
            _schedule_href,
            html,
        )
    else:
        html = re.sub(
            r'href="/schedule\?view=(month|list)(?:&amp;|&)[^"]*"',
            f'href="schedule-\\1{suffix}.html"',
            html,
        )
        html = re.sub(
            r'href="/schedule\?view=week(?:&amp;|&)[^"]*"',
            f'href="schedule{suffix}.html"',
            html,
        )
    # The export links point at this role's frozen files: a
    # Standard render must not offer the Admin export.
    html = re.sub(r'href="/schedule/export\.ics(\?[^"]*)?"', f'href="{schedule_export}"', html)
    html = re.sub(r'href="/mileage/export(\?[^"]*)?"', f'href="{mileage_export}"', html)
    # Other query-string links (mileage filter, schedule week nav
    # without a view) point at the frozen page for that view.
    html = re.sub(
        r'href="(/schedule|/mileage|/directory|/attendance)(\?[^"]*)?"', r'href="\1"', html
    )
    html = re.sub(
        r'action="(/schedule|/mileage|/directory|/attendance)(\?[^"]*)?"', r'action="\1"', html
    )
    for route, target in (href_map or {}).items():
        html = html.replace(f'href="{route}"', f'href="{target}"')
        html = html.replace(f'action="{route}"', f'action="{target}"')
    html = html.replace('href="/static/', 'href="static/')
    html = html.replace('src="/static/', 'src="static/')
    # Any remaining internal URL is a POST-only route (clock-in,
    # clock-out, contact delete, etc.): forms are disabled in the
    # freeze, so point them at "#" rather than a dead Pages path.
    html = re.sub(r'href="/[^"]*"', 'href="#"', html)
    html = re.sub(r'action="/[^"]*"', 'action="#"', html)
    html = re.sub(r"<body([^>]*)>", r"<body\1>" + banner_html(role, role_links), html, count=1)
    # Frozen schedule pages filter in the browser (see above);
    # other pages have no user chips and get no script.
    if 'name="user_emails"' in html:
        html = html.replace("</body>", FREEZE_FILTER_SCRIPT + "</body>", 1)
    # Frozen attendance pages filter in the browser too (see
    # above): the whole filter form + Load more work over the
    # full row set. The marker is the form's id — the schedule
    # chips are the plural user_emails, so the two never clash.
    if 'id="attendance-filters"' in html:
        html = html.replace("</body>", FREEZE_ATTENDANCE_FILTER_SCRIPT + "</body>", 1)
    # Frozen mileage pages filter by user in the browser (see
    # above); the marker is the filter select's id — the
    # Add-mileage form's own user_email select has no id.
    if 'id="mileage-user-filter"' in html:
        html = html.replace("</body>", FREEZE_MILEAGE_FILTER_SCRIPT + "</body>", 1)
    # Frozen directory pages search in the browser (see above).
    if 'id="directory-search"' in html:
        html = html.replace("</body>", FREEZE_DIRECTORY_SEARCH_SCRIPT + "</body>", 1)
    # Frozen users pages simulate the status toggle in the
    # browser (see above): the confirm flips the row and the
    # button, with a note saying reload restores the seed.
    # The marker is the status form's id.
    if 'id="user-status-form"' in html:
        html = html.replace("</body>", FREEZE_USER_STATUS_DEMO_SCRIPT + "</body>", 1)
        html = html.replace("</body>", FREEZE_USER_COLOR_DEMO_SCRIPT + "</body>", 1)
    # Frozen directory pages simulate the delete the same
    # way: the confirm removes the row, with a note saying
    # reload restores it. The marker is the delete form's id.
    if 'id="contact-delete-form"' in html:
        html = html.replace("</body>", FREEZE_DIRECTORY_DELETE_DEMO_SCRIPT + "</body>", 1)
    leftover = re.findall(r'(?:href|action|src)="/(?!static)', html)
    if leftover:
        raise RuntimeError(f"Unrewritten internal links remain: {leftover}")
    return html


def _login_client(app, email: str):
    """A test client logged in as one demo user."""
    client = app.test_client()
    page = client.get("/login")
    assert page.status_code == 200
    match = re.search(r'name="csrf_token" value="([^"]+)"', page.get_data(as_text=True))
    assert match, "CSRF token not found on login page"
    response = client.post(
        "/login",
        data={"email": email, "password": DEMO_PASSWORD, "csrf_token": match.group(1)},
        follow_redirects=True,
    )
    assert response.status_code == 200, f"Freeze login failed for {email}: {response.status_code}"
    assert "Welcome" in response.get_data(
        as_text=True
    ), f"Freeze login for {email} did not reach the dashboard"
    return client


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the workspace-monitor static freeze.")
    parser.add_argument("--out", default="freeze-site", help="Output directory for the static site")
    args = parser.parse_args()

    from workspace_monitor import create_app
    from workspace_monitor.config import Settings

    out_dir = Path(args.out)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    # The full page list: the static PAGES plus the schedule's
    # previous/next anchors, so prev/next step for real.
    today = date.today()
    pages = PAGES + schedule_anchor_pages(today)
    page_files = dict(pages)

    with tempfile.TemporaryDirectory(prefix="workspace-monitor-freeze-") as tmp:
        db_path = Path(tmp) / "freeze.db"
        settings = Settings(
            secret_key="freeze-secret-not-a-real-secret",
            db_path=db_path,
            auto_seed=True,
            login_max_failures=1000,
            login_window_seconds=900,
            api_timeout_seconds=10,
            port=5000,
        )
        app = create_app(settings)
        clients = {role: _login_client(app, email) for role, email in ROLES}

        # Freeze the login page now, pre-login: after logging in,
        # GET /login redirects to home (by design), so it cannot
        # be frozen later. One file, no role switcher.
        anon = app.test_client()
        login_page = anon.get("/login")
        assert login_page.status_code == 200
        (out_dir / "login.html").write_text(
            rewrite_html(login_page.get_data(as_text=True), href_map=role_href_map("admin", pages)),
            encoding="utf-8",
        )
        print("froze /login -> login.html (pre-login)")

        # Render every page as every role. 200 is the page; 403
        # is the real error page that role gets (Users for anyone
        # but Admin, Classroom for Standard) — frozen as that
        # role's file for the page. Anything else is a bug.
        renders: dict[tuple[str, str], tuple[int, str]] = {}
        for role, _ in ROLES:
            for route, _ in pages:
                if route == "/login":
                    continue
                # Attendance is frozen with every row
                # (per_page=100): the frozen page paginates in
                # the browser, so it needs the full set, not
                # just page 1 — the script hides the rest and
                # reveals it with Load more.
                fetch_route = "/attendance?per_page=100" if route == "/attendance" else route
                response = clients[role].get(fetch_route)
                assert response.status_code in (
                    200,
                    403,
                ), f"{route} as {role} returned {response.status_code}"
                renders[(route, role)] = (
                    response.status_code,
                    response.get_data(as_text=True),
                )
                print(
                    f"froze {route} as {role} -> "
                    f"{role_filename(page_files[route], role)} "
                    f"({response.status_code})"
                )

        # Exports are fetched per role too: a privileged export
        # holds every row, a Standard one only their own. Byte-
        # identical exports share one file (Supervisor == Admin).
        exports: dict[tuple[str, str], bytes] = {}
        for role, _ in ROLES:
            export = clients[role].get("/mileage/export")
            assert export.status_code == 200
            exports[("mileage", role)] = export.data
            export_ics = clients[role].get("/schedule/export.ics")
            assert export_ics.status_code == 200
            exports[("schedule", role)] = export_ics.data
        export_files: dict[tuple[str, str], str] = {}
        for kind, base in (("mileage", "mileage.csv"), ("schedule", "schedule.ics")):
            written: set[str] = set()
            for role, _ in ROLES:
                if exports[(kind, role)] == exports[(kind, "admin")]:
                    export_files[(kind, role)] = base
                else:
                    export_files[(kind, role)] = role_filename(base, role)
                fname = export_files[(kind, role)]
                if fname not in written:
                    (out_dir / fname).write_bytes(exports[(kind, role)])
                    written.add(fname)
                    print(f"froze /{kind}/export as {role} -> {fname}")

        for (route, role), (_status, raw) in renders.items():
            filename = role_filename(page_files[route], role)
            role_links = {r: role_filename(page_files[route], r) for r, _ in ROLES}
            (out_dir / filename).write_text(
                rewrite_html(
                    raw,
                    role=role,
                    role_links=role_links,
                    href_map=role_href_map(role, pages),
                    mileage_export=export_files[("mileage", role)],
                    schedule_export=export_files[("schedule", role)],
                    schedule_files=schedule_files_for_role(role, pages, today),
                ),
                encoding="utf-8",
            )

    static_src = Path(__file__).resolve().parent.parent / "workspace_monitor" / "static"
    shutil.copytree(static_src, out_dir / "static")
    print(f"wrote {out_dir / 'index.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
