"""Build a static Pages freeze of workspace-monitor (Flask build).

Unlike the v2 screenshot gallery, this freeze is real HTML:
the Flask test client logs in as the demo admin, requests each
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

Usage, from the repo root:

    python scripts/freeze.py --out freeze-site

Local preview: serve the output directory (do not just open
the file, so relative links resolve the same way Pages does):

    python -m http.server --directory freeze-site 8000

In CI, ``.github/workflows/pages-freeze.yml`` runs this
script and deploys ``freeze-site`` to GitHub Pages.
"""

from __future__ import annotations

import argparse
import re
import shutil
import tempfile
from pathlib import Path

# (route, output file)
# Schedule is frozen once per view: the view switcher is a set
# of real links, so each view needs its own file — a single
# schedule.html with the query string stripped made every pill
# point at the same page and clicking did nothing.
PAGES = [
    ("/login", "login.html"),
    ("/", "index.html"),
    ("/attendance", "attendance.html"),
    ("/schedule", "schedule.html"),
    ("/schedule?view=fortnight", "schedule-fortnight.html"),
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

HREF_MAP = {
    "/": "index.html",
    "/login": "login.html",
    "/logout": "login.html",
    "/attendance": "attendance.html",
    "/schedule": "schedule.html",
    "/mileage": "mileage.html",
    "/directory": "directory.html",
    "/distance": "distance.html",
    "/collateral": "collateral.html",
    "/hr": "hr.html",
    "/voice": "voice.html",
    "/classroom": "classroom.html",
    "/users": "users.html",
    "/mileage/export": "mileage.csv",
    "/schedule/export.ics": "schedule.ics",
}

# Bootstrap's alert-warning, not a hardcoded pale-yellow box: its
# background/text/border come from --bs-warning-*-subtle variables,
# which Bootstrap redefines for data-bs-theme="dark". The old inline
# style (#fff8e1) was unreadable in dark mode — light text on a pale
# yellow background.
BANNER = (
    '<div class="alert alert-warning m-3" role="alert">'
    "<strong>Static demo freeze — not the live app.</strong> "
    "These pages were rendered from the fictional demo dataset. "
    "Navigation and reading work; login, clock-in/out, mileage "
    "add/upload, contact changes, and distance calculation do "
    "not submit here. Run the app locally with "
    "<code>python run_app.py</code> for the real thing.</div>"
)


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
})();
</script>"""


def rewrite_html(html: str) -> str:
    """Rewrite absolute Flask URLs to flat relative freeze URLs,
    disable forms, and inject the static-demo banner."""
    # Forms cannot submit on Pages: disable them, banner explains why.
    html = html.replace("<form", '<form onsubmit="return false;"')
    # Schedule view links (week / fortnight / month / list, plus
    # prev/next in the same view) point at their frozen file.
    # Jinja escapes the & in the query string to &amp;, so both
    # forms must be matched. This runs before the generic
    # query-string strip below, which used to collapse every
    # schedule link to schedule.html and made the pills do nothing.
    html = re.sub(
        r'href="/schedule\?view=(fortnight|month|list)(?:&amp;|&)[^"]*"',
        r'href="schedule-\1.html"',
        html,
    )
    html = re.sub(r'href="/schedule\?view=week(?:&amp;|&)[^"]*"', 'href="schedule.html"', html)
    # The .ics export link points at the frozen schedule.ics.
    html = re.sub(r'href="/schedule/export\.ics(\?[^"]*)?"', 'href="schedule.ics"', html)
    # Other query-string links (mileage filter, schedule week nav
    # without a view) point at the frozen page for that view.
    html = re.sub(
        r'href="(/schedule|/mileage|/directory|/attendance)(\?[^"]*)?"', r'href="\1"', html
    )
    html = re.sub(
        r'action="(/schedule|/mileage|/directory|/attendance)(\?[^"]*)?"', r'action="\1"', html
    )
    for route, target in HREF_MAP.items():
        html = html.replace(f'href="{route}"', f'href="{target}"')
        html = html.replace(f'action="{route}"', f'action="{target}"')
    html = html.replace('href="/static/', 'href="static/')
    html = html.replace('src="/static/', 'src="static/')
    # Any remaining internal URL is a POST-only route (clock-in,
    # clock-out, contact delete, etc.): forms are disabled in the
    # freeze, so point them at "#" rather than a dead Pages path.
    html = re.sub(r'href="/[^"]*"', 'href="#"', html)
    html = re.sub(r'action="/[^"]*"', 'action="#"', html)
    html = re.sub(r"<body([^>]*)>", r"<body\1>" + BANNER, html, count=1)
    # Frozen schedule pages filter in the browser (see above);
    # other pages have no user select and get no script.
    if 'name="user_emails"' in html:
        html = html.replace("</body>", FREEZE_FILTER_SCRIPT + "</body>", 1)
    leftover = re.findall(r'(?:href|action|src)="/(?!static)', html)
    if leftover:
        raise RuntimeError(f"Unrewritten internal links remain: {leftover}")
    return html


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
        client = app.test_client()

        login_page = client.get("/login")
        assert login_page.status_code == 200
        # Freeze the login page now: after logging in, GET /login
        # redirects to home (by design), so it cannot be frozen later.
        (out_dir / "login.html").write_text(
            rewrite_html(login_page.get_data(as_text=True)), encoding="utf-8"
        )
        print("froze /login -> login.html (pre-login)")
        match = re.search(r'name="csrf_token" value="([^"]+)"', login_page.get_data(as_text=True))
        assert match, "CSRF token not found on login page"
        login_response = client.post(
            "/login",
            data={
                "email": "admin@example.com",
                "password": "Demo1234!",
                "csrf_token": match.group(1),
            },
            follow_redirects=True,
        )
        assert (
            login_response.status_code == 200
        ), f"Freeze login failed: {login_response.status_code}"
        assert "Welcome" in login_response.get_data(
            as_text=True
        ), "Freeze login did not reach the dashboard"

        for route, filename in PAGES:
            if route == "/login":
                continue  # already frozen pre-login above
            response = client.get(route)
            assert response.status_code == 200, f"{route} returned {response.status_code}"
            (out_dir / filename).write_text(
                rewrite_html(response.get_data(as_text=True)), encoding="utf-8"
            )
            print(f"froze {route} -> {filename}")

        export = client.get("/mileage/export")
        assert export.status_code == 200
        (out_dir / "mileage.csv").write_bytes(export.data)
        print("froze /mileage/export -> mileage.csv")

        # The .ics is fetched as bytes, not run through the HTML
        # rewriter (it is not a page): the frozen Export button
        # downloads the default week's demo calendar.
        export_ics = client.get("/schedule/export.ics")
        assert export_ics.status_code == 200
        (out_dir / "schedule.ics").write_bytes(export_ics.data)
        print("froze /schedule/export.ics -> schedule.ics")

    static_src = Path(__file__).resolve().parent.parent / "workspace_monitor" / "static"
    shutil.copytree(static_src, out_dir / "static")
    print(f"wrote {out_dir / 'index.html'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
