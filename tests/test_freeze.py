"""Freeze: the script builds a real-HTML static site whose
internal links all resolve, with the static-demo banner present
and forms disabled. No live server is involved."""

from __future__ import annotations

import re
import sys
from pathlib import Path


def test_freeze_builds_resolvable_site(tmp_path, monkeypatch):
    repo_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(repo_root / "scripts"))
    import freeze

    out_dir = tmp_path / "freeze-site"
    monkeypatch.setattr(sys, "argv", ["freeze.py", "--out", str(out_dir)])
    assert freeze.main() == 0

    expected = {
        "index.html",
        "login.html",
        "attendance.html",
        "schedule.html",
        "schedule-fortnight.html",
        "schedule-month.html",
        "schedule-list.html",
        "mileage.html",
        "directory.html",
        "distance.html",
        "collateral.html",
        "hr.html",
        "voice.html",
        "classroom.html",
        "users.html",
        "mileage.csv",
        "schedule.ics",
    }
    actual = {p.name for p in out_dir.iterdir() if p.is_file()}
    assert expected.issubset(actual)
    assert (out_dir / "static" / "style.css").exists()

    # Only HTML pages carry the banner and links; the .csv and
    # .ics are data files, not pages.
    for page in expected - {"mileage.csv", "schedule.ics"}:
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
    assert 'href="schedule-fortnight.html"' in week
    assert 'href="schedule-month.html"' in week
    assert 'href="schedule-list.html"' in week
    assert "schedule-kanban" in week
    fortnight = (out_dir / "schedule-fortnight.html").read_text(encoding="utf-8")
    assert fortnight.count('class="card day-card h-100"') == 14
    assert 'href="schedule.html"' in fortnight
    month = (out_dir / "schedule-month.html").read_text(encoding="utf-8")
    assert "month-grid" in month
    assert "Jane Doe" in month
    assert 'href="schedule.html"' in month
    lst = (out_dir / "schedule-list.html").read_text(encoding="utf-8")
    assert "Events " in lst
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
    assert "applyFilter" in fortnight and "applyFilter" in month and "applyFilter" in lst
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
