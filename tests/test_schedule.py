"""Schedule views: week (default), fortnight, month grid, list."""

from __future__ import annotations

import re
from datetime import date

from tests.conftest import login


def _html(client, path="/schedule"):
    return client.get(path).get_data(as_text=True)


def _day_cards(html):
    # Kanban day cards: one per day, header "Mon 2026-11-23".
    return re.findall(
        r'<div class="card day-card h-100">.*?<strong>(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) \d{4}-\d{2}-\d{2}</strong>',
        html,
        re.S,
    )


def _week_cards(html):
    return re.findall(r"Week of (\d{4}-\d{2}-\d{2})", html)


def test_default_view_is_week(client):
    login(client)
    html = _html(client)
    assert "Week of" in html
    # Kanban: 7 day-cards in one board, not 7 table rows.
    assert len(_day_cards(html)) == 7
    assert "schedule-kanban" in html
    assert len(_week_cards(html)) == 1
    # The switcher offers all four views, week active.
    for label in ("Week", "2 weeks", "Month", "List"):
        assert f">{label}<" in html
    assert 'nav-link active" href="/schedule?view=week' in html


def test_fortnight_is_two_rows_of_seven_day_cards(client):
    login(client)
    html = _html(client, "/schedule?view=fortnight")
    assert len(_day_cards(html)) == 14
    cards = _week_cards(html)
    assert len(cards) == 2
    assert (date.fromisoformat(cards[1]) - date.fromisoformat(cards[0])).days == 7
    assert "Previous 2 weeks" in html and "Next 2 weeks" in html


def test_month_is_a_calendar_grid(client):
    login(client)
    today = date.today()
    html = _html(client, "/schedule?view=month")
    assert today.strftime("%B %Y") in html
    # Seven weekday columns, Mon first.
    assert (
        "<th>Mon</th><th>Tue</th><th>Wed</th><th>Thu</th><th>Fri</th><th>Sat</th><th>Sun</th>"
        in html
    )
    # Grid rows: November 2026 starts on a Sunday, so the grid
    # runs 6 rows (Oct 26 – Dec 6).
    grid = re.search(r'<table class="table table-bordered month-grid">(.*?)</table>', html, re.S)
    assert grid
    assert len(re.findall(r"<tr>", grid.group(1))) == 7  # header + 6 weeks
    assert len(re.findall(r"<td", grid.group(1))) == 42
    # Seeded events show as time + title badges.
    assert "09:00 Regular Shift" in html
    assert "11:00 Project Sync" in html
    assert "Previous month" in html and "Next month" in html


def test_list_is_flat_and_chronological(client):
    login(client)
    html = _html(client, "/schedule?view=list")
    assert "Events " in html
    times = re.findall(r"<td>(\d{4}-\d{2}-\d{2})</td>\s*<td>(\d{2}:\d{2})", html)
    assert times, "no list rows"
    assert times == sorted(times)
    assert len(times) > 7, "list should cover more than one week"
    assert "Previous 30 days" in html and "Next 30 days" in html


def test_events_show_person_name_not_bare_email(client):
    """The person is the event's identity: full name, bold, with
    their map-pin colour dot. The email wrapped mid-word in the
    narrow day-cards and said nothing at a glance; type is
    already carried by the badge colour, so it stays as-is."""
    from workspace_monitor.database import DEMO_USERS
    from workspace_monitor.user_colors import build_user_colors

    login(client)
    expected = build_user_colors([email for email, *_ in DEMO_USERS])
    for view in ("week", "fortnight", "month", "list"):
        html = _html(client, f"/schedule?view={view}")
        assert "Jane Doe" in html
        assert "John Smith" in html
    # The name is bold and the dot carries the user's colour in
    # the kanban and list views. Month badges show the name as
    # plain text inside the badge — no dot there, the name
    # already identifies the person.
    for view in ("week", "fortnight", "list"):
        html = _html(client, f"/schedule?view={view}")
        assert ">Jane Doe</strong>" in html
        assert expected["jane.doe@example.com"] in html
    # Kanban names wrap between words, never mid-word.
    week = _html(client, "/schedule?view=week")
    assert '<strong class="event-name">Jane Doe</strong>' in week
    # Kanban and month show the name, not the email, on the event
    # itself (the filter dropdown still lists emails — that is
    # the select, not an event).
    week = _html(client, "/schedule?view=week")
    kanban = re.search(r'<div class="schedule-kanban">(.*?)</div>\s*</div>', week, re.S)
    assert kanban
    assert "jane.doe@example.com" not in kanban.group(1)
    month = _html(client, "/schedule?view=month")
    grid = re.search(r'<table class="table table-bordered month-grid">(.*?)</table>', month, re.S)
    assert grid
    assert "Jane Doe" in grid.group(1)
    assert "jane.doe@example.com" not in grid.group(1)
    # List keeps the email, as muted second line under the name.
    lst = _html(client, "/schedule?view=list")
    assert ">Jane Doe</strong><br>" in lst
    assert "jane.doe@example.com" in lst
    # The same user keeps the same colour on the schedule and
    # on the attendance map.
    assert expected["admin@example.com"] != expected["jane.doe@example.com"]


def test_invalid_view_falls_back_to_week(client):
    login(client)
    html = _html(client, "/schedule?view=banana")
    assert len(_day_cards(html)) == 7
    assert 'nav-link active" href="/schedule?view=week' in html


def test_switcher_and_prev_next_preserve_user_filter(client):
    login(client)
    html = _html(client, "/schedule?view=week&user_emails=admin%40example.com")
    assert "user_emails=admin%40example.com" in html
    assert "Previous week" in html


def test_standard_user_sees_only_own_events_in_all_views(client):
    login(client, "user@example.com")
    for view in ("week", "fortnight", "month", "list"):
        html = _html(client, f"/schedule?view={view}")
        assert "admin@example.com" not in html
        assert "user@example.com" in html
