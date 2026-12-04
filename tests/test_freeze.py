"""Freeze: the script builds a real-HTML static site whose
internal links all resolve, with the static-demo banner present
and forms disabled. No live server is involved."""

from __future__ import annotations

import re
import sys
from pathlib import Path


def _expected_files():
    """Every file the freeze writes: each page once per role
    (Admin keeps the plain name), plus the per-role exports —
    Supervisor shares the Admin csv/ics (privileged exports are
    identical), Standard gets its own. The schedule's
    previous/next anchors are pages too, so they count here."""
    from datetime import date

    import freeze

    files = {"login.html", "mileage.csv", "schedule.ics"}
    pages = freeze.PAGES + freeze.schedule_anchor_pages(date.today())
    for _, filename in pages:
        if filename == "login.html":
            continue
        for role, _ in freeze.ROLES:
            files.add(freeze.role_filename(filename, role))
    files.add("mileage-standard.csv")
    files.add("schedule-standard.ics")
    return files


def test_freeze_builds_resolvable_site(tmp_path, monkeypatch):
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    assert freeze.main() == 0

    expected = _expected_files()
    actual = {p.name for p in out_dir.iterdir() if p.is_file()}
    assert actual == expected
    assert (out_dir / "static" / "style.css").exists()

    # Only HTML pages carry the banner and links; the .csv and
    # .ics are data files, not pages.
    for page in sorted(
        expected - {"mileage.csv", "mileage-standard.csv", "schedule.ics", "schedule-standard.ics"}
    ):
        html = (out_dir / page).read_text(encoding="utf-8")
        assert "Static demo freeze" in html
        # The banner must be a theme-aware Bootstrap alert, never a
        # hardcoded pale-yellow box: #fff8e1 was unreadable in dark
        # mode (light text on a pale background).
        assert 'class="alert alert-warning' in html
        assert "#fff8e1" not in html
        assert 'onsubmit="return false;"' in html
        # No absolute internal links may survive (Pages subpath).
        assert not re.search(r'(?:href|action)="/', html), page
        for link in re.findall(r'href="([^"]+)"', html):
            if link.startswith("http") or link.startswith("#"):
                continue
            assert (out_dir / link).exists(), f"{page} links to missing {link}"
        # The banner's View-as select links to real files too
        # (only its options carry .html values).
        for value in re.findall(r'<option value="([^"]+\.html)"', html):
            assert (out_dir / value).exists(), f"{page} view-as links to missing {value}"


def test_freeze_view_as_toggle(tmp_path, monkeypatch):
    """Every page is frozen once per role, and the banner's
    View-as select links to the same page as each role. A
    Standard render genuinely contains only that user's data —
    it is a real render as that user, not JavaScript hiding."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()

    admin = (out_dir / "attendance.html").read_text(encoding="utf-8")
    assert 'id="freeze-view-as"' in admin
    assert '<option value="attendance.html" selected>Admin</option>' in admin
    assert '<option value="attendance-supervisor.html">Supervisor</option>' in admin
    assert '<option value="attendance-standard.html">Standard</option>' in admin
    standard = (out_dir / "attendance-standard.html").read_text(encoding="utf-8")
    assert '<option value="attendance-standard.html" selected>Standard</option>' in standard
    assert "user@example.com (Standard)" in standard
    # Only the Standard user's own rows, pins, and legend.
    assert "user@example.com" in standard
    assert "jane.doe@example.com" not in standard
    assert "john.smith@example.com" not in standard
    assert 'name="user_email"' not in standard
    supervisor = (out_dir / "attendance-supervisor.html").read_text(encoding="utf-8")
    assert "jane.doe@example.com (Supervisor)" in supervisor
    assert 'name="user_email"' in supervisor
    # The login page has no role switcher, and no frozen page
    # carries the live header's View-as form (it posts to
    # /view-as, which cannot work on Pages).
    login = (out_dir / "login.html").read_text(encoding="utf-8")
    assert 'id="freeze-view-as"' not in login
    for page in out_dir.glob("*.html"):
        assert "view-as-form" not in page.read_text(encoding="utf-8"), page.name
    # Standard schedule pages link to the Standard views, and
    # the Standard exports hold only the Standard user's data.
    std_week = (out_dir / "schedule-standard.html").read_text(encoding="utf-8")
    assert 'href="schedule-month-standard.html"' in std_week
    assert 'href="schedule-standard.ics"' in std_week
    assert 'href="mileage-standard.csv"' in (out_dir / "mileage-standard.html").read_text(
        encoding="utf-8"
    )
    ics = (out_dir / "schedule-standard.ics").read_bytes()
    # The .ics is the default week's export, the same query the
    # week page renders — so the counts agree on any day of the
    # week. Never hardcode the count: the seed's fortnightly
    # Weekend Support falls in the week only when today is a
    # weekend day (8 events on Sun 2026-11-29, 7 on Mon
    # 2026-11-30 — the Monday run is what caught the hardcoded
    # 8). Same trap as v3.5.1: a count the date-relative seed
    # decides must be derived, not asserted literally.
    assert ics.count(b"BEGIN:VEVENT") >= 1
    assert ics.count(b"BEGIN:VEVENT") == std_week.count('data-user-email="user@example.com"')
    assert b"Standard User (user@example.com)" in ics
    assert b"Jane Doe" not in ics
    csv = (out_dir / "mileage-standard.csv").read_text(encoding="utf-8")
    assert "user@example.com" in csv
    assert "jane.doe@example.com" not in csv


def test_freeze_forbidden_pages(tmp_path, monkeypatch):
    """Pages a role cannot see are frozen as the real 403 error
    page that role gets — not a redirect, not a blank page."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()

    for page, user in (
        ("users-supervisor.html", "jane.doe@example.com (Supervisor)"),
        ("users-standard.html", "user@example.com (Standard)"),
    ):
        html = (out_dir / page).read_text(encoding="utf-8")
        assert "403 — Not allowed" in html
        assert "This page needs the Admin role." in html
        assert f"You are signed in as {user}." in html
        assert "Back to Home" in html
    classroom = (out_dir / "classroom-standard.html").read_text(encoding="utf-8")
    assert "403 — Not allowed" in classroom
    assert "This page needs the Admin or Supervisor role." in classroom
    # Supervisors CAN see Classroom: that file is a real page.
    supervisor = (out_dir / "classroom-supervisor.html").read_text(encoding="utf-8")
    assert "Not allowed" not in supervisor


def test_stacked_cards_have_vertical_spacing():
    """AdminLTE sets .card { margin-bottom: 0 }, so stacked cards
    on every sub-page touched edge to edge. Our override (loaded
    after adminlte.min.css) must restore a gap."""
    css = (
        Path(__file__).resolve().parent.parent / "workspace_monitor" / "static" / "style.css"
    ).read_text(encoding="utf-8")
    match = re.search(r"\.card\s*\{[^}]*margin-bottom:\s*([^;]+);", css)
    assert match, "no .card margin-bottom in style.css"
    assert match.group(1).strip() not in ("0", "0px"), "card gap is zero"


def test_freeze_schedule_views_are_separate_pages(tmp_path, monkeypatch):
    """The view pills must link to real frozen files, not back to
    schedule.html: the old query-string strip collapsed every
    schedule link to the week view and the pills did nothing."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    week = (out_dir / "schedule.html").read_text(encoding="utf-8")
    # Three views now (the 2-weeks view is gone): no fortnight
    # file, link, or text anywhere in the frozen site.
    assert "fortnight" not in week
    assert not (out_dir / "schedule-fortnight.html").exists()
    assert 'href="schedule-month.html"' in week
    assert 'href="schedule-list.html"' in week
    assert "schedule-kanban" in week
    month = (out_dir / "schedule-month.html").read_text(encoding="utf-8")
    assert "month-grid" in month
    assert "Jane Doe" in month
    assert 'href="schedule.html"' in month
    lst = (out_dir / "schedule-list.html").read_text(encoding="utf-8")
    # The title is the date picker now, not an "Events … to …"
    # text — its value is the list's anchor date.
    assert 'type="date" name="week_start"' in lst
    assert 'href="schedule.html"' in lst
    # The frozen schedule pages filter in the browser (no server
    # to submit to): every event carries data-user-email and the
    # injected script hides non-matching ones on selection.
    assert 'data-user-email="jane.doe@example.com"' in week
    assert "applyFilter" in week
    # Hiding uses setProperty(..., 'important'): the month badges
    # carry Bootstrap's .d-block, which beats a plain inline
    # display: none.
    assert "setProperty('display', 'none', 'important')" in week
    assert "applyFilter" in month and "applyFilter" in lst
    # The live fetch-swap script is stripped from frozen pages
    # (Pages has no server to fetch from): no LIVE-ONLY markers,
    # no fetch, no pushState — but the #schedule-content wrapper
    # itself survives, and the frozen filter script is there.
    for page in (week, month, lst):
        assert "LIVE-ONLY-START" not in page
        assert "history.pushState" not in page
        assert 'id="schedule-content"' in page
        assert "applyFilter" in page
    # Pages without the user select get no script.
    index = (out_dir / "index.html").read_text(encoding="utf-8")
    assert "applyFilter" not in index
    # The filter script follows the toggle chips, not the old
    # multi-select, and the Export button downloads the frozen
    # .ics (the default week's demo calendar).
    assert 'input[name="user_emails"]' in week
    assert 'href="schedule.ics"' in week
    # Bytes, not read_text: text mode translates CRLF to LF.
    ics = (out_dir / "schedule.ics").read_bytes()
    assert ics.startswith(b"BEGIN:VCALENDAR\r\n")
    assert b"BEGIN:VEVENT" in ics
    assert b"SUMMARY:Regular Shift" in ics


def test_freeze_schedule_prev_next_step_to_real_weeks(tmp_path, monkeypatch):
    """Prev/next on the frozen site step to the neighbouring
    anchor for real — they used to point at the same file and
    do nothing. Two steps either side: with only ±1, the
    second click fell back to the current week and read as
    the page auto-resetting to today. Beyond ±2 the link is
    disabled with a title saying why, never a reset.
    Anchors are derived from today's date, never hardcoded
    (the seed and the freeze both anchor on today)."""
    from datetime import date, timedelta

    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    monday = date.today() - timedelta(days=date.today().weekday())
    week = (out_dir / "schedule.html").read_text(encoding="utf-8")
    assert 'href="schedule-prev.html"' in week
    assert 'href="schedule-next.html"' in week
    prev = (out_dir / "schedule-prev.html").read_text(encoding="utf-8")
    nxt = (out_dir / "schedule-next.html").read_text(encoding="utf-8")
    # The anchor weeks' titles are their date pickers now,
    # valued at the anchor Monday of each week.
    assert f'value="{(monday - timedelta(days=7)).isoformat()}"' in prev
    assert f'value="{(monday + timedelta(days=7)).isoformat()}"' in nxt
    # The neighbouring weeks link back to this week.
    assert 'href="schedule.html"' in prev
    assert 'href="schedule.html"' in nxt
    # Two steps out exist, valued at their anchors, and link
    # one step back in — the second click lands for real.
    prev2 = (out_dir / "schedule-prev2.html").read_text(encoding="utf-8")
    nxt2 = (out_dir / "schedule-next2.html").read_text(encoding="utf-8")
    assert f'value="{(monday - timedelta(days=14)).isoformat()}"' in prev2
    assert f'value="{(monday + timedelta(days=14)).isoformat()}"' in nxt2
    assert 'href="schedule-prev.html"' in prev2
    assert 'href="schedule-next.html"' in nxt2
    # The third step has nowhere to go: the link is disabled
    # with the reason in its title — it must NOT fall back to
    # schedule.html (the old auto-reset to this week). The
    # regexes below pin the nav links themselves; the sidebar
    # still links to schedule.html, so no blanket assert.
    assert re.search(
        r'<a class="btn btn-link schedule-nav disabled" href="#"'
        r' onclick="return false;" tabindex="-1" aria-disabled="true"'
        r' title="Frozen demo: only two weeks either side[^"]*">Next ›</a>',
        nxt2,
    )
    assert re.search(
        r'<a class="btn btn-link schedule-nav disabled" href="#"'
        r' onclick="return false;" tabindex="-1" aria-disabled="true"'
        r' title="Frozen demo: only two weeks either side[^"]*">‹ Previous</a>',
        prev2,
    )
    # Month and List step by their own spans, and every anchor
    # file still filters in the browser.
    from workspace_monitor.routes.schedule import _step_month

    month_prev = (out_dir / "schedule-month-prev.html").read_text(encoding="utf-8")
    month_next = (out_dir / "schedule-month-next.html").read_text(encoding="utf-8")
    # The anchor months' titles are their month pickers now,
    # valued at the anchor month of each file.
    assert f'value="{_step_month(monday, -1).strftime("%Y-%m")}"' in month_prev
    assert f'value="{_step_month(monday, 1).strftime("%Y-%m")}"' in month_next
    assert 'href="schedule-month.html"' in month_prev
    assert 'href="schedule-month.html"' in month_next
    list_prev = (out_dir / "schedule-list-prev.html").read_text(encoding="utf-8")
    list_next = (out_dir / "schedule-list-next.html").read_text(encoding="utf-8")
    # The list titles are their date pickers now, valued at
    # the anchor date of each file.
    assert f'value="{(monday - timedelta(days=30)).isoformat()}"' in list_prev
    assert f'value="{(monday + timedelta(days=30)).isoformat()}"' in list_next
    for page in (prev, nxt, prev2, nxt2, month_prev, month_next, list_prev, list_next):
        assert "applyFilter" in page
        assert "LIVE-ONLY-START" not in page


def test_freeze_schedule_editor_text_is_honest(tmp_path, monkeypatch):
    """The frozen Filters card must not promise the editor:
    the live instruction ("Click a day to add an event…")
    is replaced with the read-only line, since the frozen
    copy has no editor controls at all."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    for name in ("schedule.html", "schedule-month.html", "schedule-list.html"):
        html = (out_dir / name).read_text(encoding="utf-8")
        assert "Click a day to add an event" not in html
        assert "The schedule editor needs the live app" in html
    # The Standard render's read-only line was already true
    # and is untouched.
    std = (out_dir / "schedule-standard.html").read_text(encoding="utf-8")
    assert "Read-only calendar for your role" in std


def test_freeze_attendance_works_in_browser(tmp_path, monkeypatch):
    """The frozen attendance page runs its whole filter form
    in the browser: the freeze renders EVERY row (75, not
    just page 1) and the script applies the User, Search,
    Status, Sort, and Show controls over the full set, then
    paginates with a Load more button it creates itself. The
    live app's inline onchange submit is stripped — a
    programmatic submit would bypass the freeze's onsubmit
    guard and reload the page, losing the selection."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    html = (out_dir / "attendance.html").read_text(encoding="utf-8")
    assert 'onchange="this.form.submit()"' not in html
    assert 'id="attendance-filters"' in html
    assert "getElementById('user_email')" in html
    assert 'id="attendance-showing"' in html
    # All 75 seeded rows are in the file (15 users x 5 days),
    # each carrying its user for the script to match.
    assert html.count('data-user-email="') == 75
    assert "attendance-load-more" in html
    # The script applies the controls, paginates, and rewrites
    # the Showing line in the live format.
    assert "No records match these filters." in html
    assert "day-group-header" in html
    # The script rewrites each day-group header's count to
    # the day's total under the current filters (matching
    # rows, not just the rows Load more has revealed): the
    # frozen all-users total would otherwise survive a
    # filter — "Tuesday, December 1, 2026 — 15 records"
    # under Amanda's single row.
    assert "matching.indexOf(next) !== -1" in html
    assert "record' + (count === 1 ? '' : 's')" in html
    # Standard's render has no User dropdown, but the script
    # still runs: search, status, sort, show, and Load more
    # work over their own 5 rows (the user check is skipped
    # when the select is absent).
    standard = (out_dir / "attendance-standard.html").read_text(encoding="utf-8")
    assert 'id="user_email"' not in standard
    assert "attendance-load-more" in standard
    assert standard.count('data-user-email="') == 5


def test_freeze_mileage_filter_and_directory_search(tmp_path, monkeypatch):
    """The frozen mileage page filters by user in the browser
    (rows carry data-user-email, totals recompute from the
    visible rows) and the frozen directory page searches in
    the browser — both forms are dead on Pages otherwise."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    mileage = (out_dir / "mileage.html").read_text(encoding="utf-8")
    assert "getElementById('mileage-user-filter')" in mileage
    assert 'id="mileage-totals"' in mileage
    assert mileage.count('data-user-email="') == 4
    # Standard has no User filter (privileged only), so no script.
    standard = (out_dir / "mileage-standard.html").read_text(encoding="utf-8")
    assert 'id="mileage-user-filter"' not in standard
    assert "getElementById('mileage-user-filter')" not in standard
    directory = (out_dir / "directory.html").read_text(encoding="utf-8")
    assert "getElementById('directory-search')" in directory
    assert "No contacts match this search." in directory
    # The delete confirm modal freezes too, and the freeze
    # simulates its confirm (row removed, demo note) — the
    # script is present, and the search re-queries rows so
    # a removed row stops counting as visible.
    assert 'id="contact-delete-modal"' in directory
    assert directory.count('contact-delete"') == 17
    assert "freeze-demo-note" in directory
    assert "Re-query, don't reuse the load-time list" in directory
    # The add form is a modal now, opened by the + at the
    # right of the contacts card.
    assert 'id="contact-add-modal"' in directory
    assert directory.count('contact-add"') == 1


def test_freeze_schedule_date_navigates(tmp_path, monkeypatch):
    """The frozen schedule date input navigates to the anchor
    file containing the picked date — it did nothing before
    (the live fetch that re-anchors the view has no server
    here). The browser check proves the navigation; here the
    script's presence is asserted."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    week = (out_dir / "schedule.html").read_text(encoding="utf-8")
    assert "dateInput.addEventListener('change'" in week
    assert "a.schedule-nav" in week


def test_freeze_schedule_has_no_editor(tmp_path, monkeypatch):
    """The editor is LIVE-ONLY: the frozen schedule shows no
    modal, no "+" buttons, and no clickable events (there is
    no server to submit to), but the title date picker is
    still there — the frozen date navigation needs it."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    for name in ("schedule.html", "schedule-month.html", "schedule-list.html"):
        html = (out_dir / name).read_text(encoding="utf-8")
        assert "event-editor-modal" not in html
        assert "event-add" not in html
        assert "event-open" not in html
        assert 'name="week_start"' in html
    month = (out_dir / "schedule-month.html").read_text(encoding="utf-8")
    assert 'type="month" name="week_start"' in month


def test_freeze_users_modal_and_banner(tmp_path, monkeypatch):
    """Unlike the schedule editor, the users modal IS frozen:
    opening and filling it is pure client-side, so it works on
    the static demo; the editor's submits stay inert, and the
    banner says user changes do not submit here. The status
    confirm goes further: the freeze simulates it (row and
    button flip, demo note) instead of doing nothing."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    html = (out_dir / "users.html").read_text(encoding="utf-8")
    assert 'id="user-editor-modal"' in html
    assert 'user-add"' in html
    assert html.count('user-edit"') == 15
    assert "user changes" in html
    # The status toggle + confirm modal freeze too, and the
    # freeze simulates the confirm: the script that flips
    # the row and the button is present.
    assert 'id="user-status-modal"' in html
    assert html.count('user-status-toggle"') == 15
    assert html.count(">Suspend</button>") == 15
    assert "freeze-demo-note" in html
    # The color picker is a live input, so its displayed
    # value can drift from the dot beside it — the freeze
    # script syncs the dot as the picker moves.
    assert "syncDot" in html
    assert "Color for Jane Doe" in html


def test_freeze_home_shows_demo_data(tmp_path, monkeypatch):
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    html = (out_dir / "index.html").read_text(encoding="utf-8")
    assert "System Administrator" in html
    assert "Attendance records" in html


def test_freeze_modal_pages_carry_their_modals(tmp_path, monkeypatch):
    """The Collateral, HR, Voice, and Mileage modals freeze
    too: the open/fill scripts ship to the static pages (the
    submits are inert there, like every frozen form), and the
    per-row Edit/Delete buttons keep their counts. Standard
    renders have no privileged modals."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    collateral = (out_dir / "collateral.html").read_text(encoding="utf-8")
    for modal in ("item-add-modal", "item-edit-modal", "item-delete-modal", "mailout-add-modal"):
        assert f'id="{modal}"' in collateral
    assert collateral.count('item-edit"') == 3
    assert collateral.count('item-delete"') == 3
    assert collateral.count('item-add"') == 1
    assert collateral.count('mailout-add"') == 1
    standard = (out_dir / "collateral-standard.html").read_text(encoding="utf-8")
    assert 'id="item-add-modal"' not in standard
    hr = (out_dir / "hr.html").read_text(encoding="utf-8")
    for modal in ("job-add-modal", "job-edit-modal", "job-delete-modal"):
        assert f'id="{modal}"' in hr
    assert hr.count('job-edit"') == 2
    assert hr.count('job-delete"') == 2
    voice = (out_dir / "voice.html").read_text(encoding="utf-8")
    assert 'id="voice-log-add-modal"' in voice
    assert 'id="voice-log-delete-modal"' in voice
    assert voice.count('voice-log-delete"') == 2
    mileage = (out_dir / "mileage.html").read_text(encoding="utf-8")
    assert 'id="mileage-add-modal"' in mileage
    assert 'id="mileage-upload-modal"' in mileage
    assert mileage.count('mileage-add"') == 1
    assert mileage.count('mileage-upload"') == 1
    assert 'id="mileage-user-filter"' in mileage
    assert mileage.count('data-user-email="') == 4


def test_freeze_classroom_shows_sample_courses(tmp_path, monkeypatch):
    """The frozen Classroom page shows the labeled samples —
    the freeze renders with no token, so the demo site gets
    a complete-looking Classroom page. The Standard render
    is the 403 page, with no samples on it."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    classroom = (out_dir / "classroom.html").read_text(encoding="utf-8")
    assert "Sample data" in classroom
    assert "Demo Training" in classroom
    assert "Safety 101" in classroom
    assert "Demo Refresher" in classroom
    assert "Not connected" in classroom
    standard = (out_dir / "classroom-standard.html").read_text(encoding="utf-8")
    assert "Sample data" not in standard
    assert "Demo Training" not in standard


def test_freeze_tables_carry_the_sorter(tmp_path, monkeypatch):
    """The sorter ships to the frozen demo: the whole static/
    tree is copied, so sort.js is a real file in the freeze
    and every frozen page loads it. The two no-sort tables
    stay marked on the frozen pages too."""
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    freeze.main()
    assert (out_dir / "static" / "sort.js").exists()
    directory = (out_dir / "directory.html").read_text(encoding="utf-8")
    assert 'src="static/sort.js"' in directory
    assert "<th data-no-sort></th>" in directory
    attendance = (out_dir / "attendance.html").read_text(encoding="utf-8")
    assert 'class="table table-striped table-hover" data-no-sort' in attendance
    month = (out_dir / "schedule-month.html").read_text(encoding="utf-8")
    assert 'class="table table-bordered month-grid" data-no-sort' in month
