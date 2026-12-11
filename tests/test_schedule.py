"""Schedule views: week (default), month grid, list. The
2-weeks view was dropped in v3.6.3: week / month / list only.
Filters auto-apply (a chip toggle or date change refreshes
just the content card, no full-page reload); prev/next are
link buttons in the content card's header, ‹ Previous on
the left, the title centered, Next › on the right."""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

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


def test_date_picker_is_the_content_card_title(client):
    """The date picker moved out of the Filters card into the
    content card's header: the title IS the picker. It is
    still part of the filters form via form="schedule-filters",
    so a change still refreshes the content card."""
    login(client)
    monday = _monday()
    html = _html(client, f"/schedule?view=week&week_start={monday}")
    content = html.split('id="schedule-content"', 1)[1]
    match = re.search(
        r'<input type="date" name="week_start" value="(\d{4}-\d{2}-\d{2})"'
        r' form="schedule-filters"',
        content,
    )
    assert match and match.group(1) == monday
    # The Filters form itself holds no date input anymore.
    form = re.search(r'<form[^>]*id="schedule-filters"[^>]*>(.*?)</form>', html, re.S)
    assert form and 'name="week_start"' not in form.group(1)
    # Month view: the title picker is a month input.
    month = _html(client, "/schedule?view=month&week_start=2026-12-15")
    mcontent = month.split('id="schedule-content"', 1)[1]
    assert re.search(
        r'<input type="month" name="week_start" value="2026-12"' r' form="schedule-filters"',
        mcontent,
    )
    # List view: a date input again.
    lst = _html(client, f"/schedule?view=list&week_start={monday}")
    lcontent = lst.split('id="schedule-content"', 1)[1]
    assert re.search(
        r'<input type="date" name="week_start" value="' + monday + r'"' r' form="schedule-filters"',
        lcontent,
    )


def test_schedule_editor_endpoints(client):
    """Create / edit / delete: Admin and Supervisor only,
    validated (person exists, title present, known type,
    end after start), redirecting back to the same view and
    anchor. Standard users get 403 on all three."""
    login(client, "jane.doe@example.com")  # Supervisor
    monday = _monday()
    base = f"/schedule?view=week&week_start={monday}"
    created = client.post(
        "/schedule/events/new",
        data={
            "user_email": "john.smith@example.com",
            "event_title": "Test Shift",
            "event_type": "Work",
            "date": monday,
            "start_time": "08:00",
            "end_time": "12:00",
            "view": "week",
            "week_start": monday,
        },
    )
    assert created.status_code == 302
    assert created.headers["Location"].endswith(base)
    html = _html(client, base)
    assert "Test Shift" in html
    event_id = re.search(r'data-event-id="(\d+)"[^>]*data-event-title="Test Shift"', html)
    assert event_id, "created event carries no editor data attributes"
    event_id = event_id.group(1)

    edited = client.post(
        f"/schedule/events/{event_id}/edit",
        data={
            "user_email": "john.smith@example.com",
            "event_title": "Test Shift Renamed",
            "event_type": "Meeting",
            "date": monday,
            "start_time": "08:00",
            "end_time": "12:00",
            "view": "week",
            "week_start": monday,
        },
    )
    assert edited.status_code == 302
    assert "Test Shift Renamed" in _html(client, base)
    assert "Test Shift</span>" not in _html(client, base)

    # Validation: end before start, unknown type, missing
    # title, unknown person — all flash an error and change
    # nothing (the renamed event is still there).
    for bad in (
        {"end_time": "07:00"},
        {"event_type": "Not a type"},
        {"event_title": ""},
        {"user_email": "nobody@example.com"},
    ):
        data = {
            "user_email": "john.smith@example.com",
            "event_title": "Test Shift Renamed",
            "event_type": "Meeting",
            "date": monday,
            "start_time": "08:00",
            "end_time": "12:00",
            "view": "week",
            "week_start": monday,
        }
        data.update(bad)
        response = client.post(f"/schedule/events/{event_id}/edit", data=data)
        assert response.status_code == 302
    assert "Test Shift Renamed" in _html(client, base)

    # Unknown event ids 404; Standard users 403.
    assert client.post("/schedule/events/99999/edit", data={}).status_code == 404
    assert client.post("/schedule/events/99999/delete", data={}).status_code == 404
    login(client, "user@example.com")
    assert client.post("/schedule/events/new", data={}).status_code == 403
    assert client.post(f"/schedule/events/{event_id}/edit", data={}).status_code == 403
    assert client.post(f"/schedule/events/{event_id}/delete", data={}).status_code == 403

    login(client)
    deleted = client.post(
        f"/schedule/events/{event_id}/delete",
        data={"view": "week", "week_start": monday},
    )
    assert deleted.status_code == 302
    assert "Test Shift Renamed" not in _html(client, base)


def test_editor_modal_only_for_privileged(client):
    """The editor modal, the "+" buttons, and the clickable
    events exist for Admin/Supervisor only; Standard users
    get the read-only page with none of them."""
    login(client)
    html = _html(client, "/schedule?view=week")
    assert 'id="event-editor-modal"' in html
    assert "event-add" in html
    assert "event-open" in html
    assert "Click a day to add an event" in html
    assert 'id="event-editor-form"' in html
    assert 'data-new-url="/schedule/events/new"' in html

    login(client, "user@example.com")
    html = _html(client, "/schedule?view=week")
    assert 'id="event-editor-modal"' not in html
    assert "event-add" not in html
    assert "event-open" not in html
    assert "Read-only calendar for your role" in html


def test_default_view_is_week(client):
    login(client)
    html = _html(client)
    # The title is the date picker now: its value is the
    # week's Monday, not a "Week of …" text.
    assert re.search(
        r'<input type="date" name="week_start" value="\d{4}-\d{2}-\d{2}"',
        html,
    )
    # Kanban: 7 day-cards in one board, not 7 table rows.
    assert len(_day_cards(html)) == 7
    assert "schedule-kanban" in html
    # One title picker (the modal's hidden week_start is
    # type="hidden", so only the picker matches this).
    assert html.count('type="date" name="week_start"') == 1
    # The switcher offers three views, week active; the
    # 2-weeks view is gone (v3.6.3).
    for label in ("Week", "Month", "List"):
        assert f">{label}<" in html
    assert "2 weeks" not in html
    assert "fortnight" not in html
    assert 'nav-link active" href="/schedule?view=week' in html


def test_month_is_a_calendar_grid(client):
    login(client)
    today = date.today()
    # The month grid follows the anchor — Monday of this
    # week — not today: on a month-boundary week (today is
    # Tuesday 2026-12-01, Monday was 2026-11-30) the grid is
    # November, with December's first days in its last row.
    # Derive the expected month from the anchor, never from
    # today (the v3.5.1/v3.6.1 trap, third instance).
    from datetime import timedelta

    monday = today - timedelta(days=today.weekday())
    html = _html(client, "/schedule?view=month")
    # The title is the month picker now: its value is the
    # anchor month, not a "November 2026" text.
    assert f'value="{monday.strftime("%Y-%m")}"' in html
    assert 'type="month" name="week_start"' in html
    # Seven weekday columns, Mon first.
    assert (
        "<th>Mon</th><th>Tue</th><th>Wed</th><th>Thu</th><th>Fri</th><th>Sat</th><th>Sun</th>"
        in html
    )
    # Grid rows: however many whole weeks the month spans,
    # computed from the calendar, never hardcoded to one month.
    import calendar as calendar_module

    first_weekday, days_in_month = calendar_module.monthrange(monday.year, monday.month)
    weeks = (first_weekday + days_in_month + 6) // 7
    grid = re.search(
        r'<table class="table table-bordered month-grid"[^>]*>(.*?)</table>', html, re.S
    )
    assert grid
    assert len(re.findall(r"<tr>", grid.group(1))) == weeks + 1  # header + weeks
    assert len(re.findall(r"<td", grid.group(1))) == weeks * 7
    # Seeded events show as time + title badges.
    assert "09:00 Regular Shift" in html
    assert "11:00 Project Sync" in html
    # The nav labels carry no view word anymore: fixed
    # "‹ Previous" / "Next ›" in every view.
    assert "‹ Previous</a>" in html and "Next ›</a>" in html
    assert "Previous month" not in html and "Next month" not in html


def test_list_is_flat_and_chronological(client):
    login(client)
    html = _html(client, "/schedule?view=list")
    assert "Events " in html
    times = re.findall(r"<td>(\d{4}-\d{2}-\d{2})</td>\s*<td>(\d{2}:\d{2})", html)
    assert times, "no list rows"
    assert times == sorted(times)
    assert len(times) > 7, "list should cover more than one week"
    assert "‹ Previous</a>" in html and "Next ›</a>" in html
    assert "Previous 30 days" not in html and "Next 30 days" not in html


def test_events_show_person_name_not_bare_email(client):
    """The person is the event's identity: full name, bold, with
    their map-pin color dot. The email wrapped mid-word in the
    narrow day-cards and said nothing at a glance; type is
    already carried by the badge color, so it stays as-is."""
    from workspace_monitor.database import DEMO_USERS
    from workspace_monitor.user_colors import build_user_colors

    login(client)
    expected = build_user_colors([email for email, *_ in DEMO_USERS])
    for view in ("week", "month", "list"):
        html = _html(client, f"/schedule?view={view}")
        assert "Jane Doe" in html
        assert "John Smith" in html
    # The name is bold and the dot carries the user's color in
    # the kanban and list views. Month badges show the name as
    # plain text inside the badge — no dot there, the name
    # already identifies the person.
    for view in ("week", "list"):
        html = _html(client, f"/schedule?view={view}")
        assert ">Jane Doe</strong>" in html
        assert expected["jane.doe@example.com"] in html
    # Kanban names wrap between words, never mid-word.
    week = _html(client, "/schedule?view=week")
    assert '<strong class="event-name">Jane Doe</strong>' in week
    # Kanban events show the name, not the email, as visible
    # text (the filter dropdown still lists emails — that is
    # the select, not an event). Event blocks are <p> elements
    # with no nested <p>, so they scope exactly; the old
    # schedule-kanban div extraction stopped at the first
    # day-card and proved nothing. Tags are stripped first, so
    # the data-user-email attribute the freeze filter matches
    # on does not count as visible text.
    blocks = re.findall(r'<p class="mb-2[^"]*"[^>]*>(.*?)</p>', week, re.S)
    assert blocks
    texts = [re.sub(r"<[^>]+>", "", block) for block in blocks]
    assert all("jane.doe@example.com" not in text for text in texts)
    assert any("Jane Doe" in text for text in texts)
    month = _html(client, "/schedule?view=month")
    grid = re.search(
        r'<table class="table table-bordered month-grid"[^>]*>(.*?)</table>', month, re.S
    )
    assert grid
    grid_text = re.sub(r"<[^>]+>", "", grid.group(1))
    assert "Jane Doe" in grid_text
    assert "jane.doe@example.com" not in grid_text
    # List keeps the email, as muted second line under the name.
    lst = _html(client, "/schedule?view=list")
    assert ">Jane Doe</strong><br>" in lst
    assert "jane.doe@example.com" in lst
    # The same user keeps the same color on the schedule and
    # on the attendance map.
    assert expected["admin@example.com"] != expected["jane.doe@example.com"]


def test_kanban_pill_text_is_the_shift_not_the_type(client):
    """The pill's color is the type (same as the month badges):
    the legend words Work / Meeting / On-Call are dropped from
    the kanban pills and the pill text is the shift itself.
    The time range stays on the line below the pill."""
    login(client)
    # The demo seed only creates a Weekend Support when today is
    # a weekend (offsets 0 and 14 share today's weekday), so on a
    # weekday there is no weekend pill to assert on. Insert one
    # on this week's Sunday, so the test does not depend on what
    # day it runs.
    from datetime import timedelta

    from workspace_monitor.database import get_db_connection

    anchor = date.today() - timedelta(days=date.today().weekday())
    sunday = anchor + timedelta(days=6)
    conn = get_db_connection(db_path=client.application.config["WM_DB_PATH"])
    try:
        conn.execute(
            "INSERT INTO schedule (user_email, event_title, start_time, end_time, event_type)"
            " VALUES (?, 'Weekend Support', ?, ?, 'On-Call')",
            ("jane.doe@example.com", f"{sunday} 10:00:00", f"{sunday} 14:00:00"),
        )
        conn.commit()
    finally:
        conn.close()
    week = _html(client, "/schedule?view=week")
    # Badge texts on the week page: the kanban pills plus the
    # legend card's one entry per type. If the pills still
    # carried the type, Work / Meeting / On-Call would appear
    # once per event, not once (the legend) each.
    badges = re.findall(r'<span class="badge[^>]*>([^<]+)</span>', week)
    for shift in ("Regular Shift", "Project Sync", "Weekend Support"):
        assert shift in badges
    for legend_word in ("Work", "Meeting", "On-Call", "Out of Office"):
        assert badges.count(legend_word) == 1, legend_word
    # The pills carry the type color: blue shift, green sync,
    # amber weekend support.
    assert re.search(
        r'<span class="badge bg-primary d-block text-start text-wrap mt-1"[^>]*>Regular Shift</span>',
        week,
    )
    assert re.search(
        r'<span class="badge bg-success d-block text-start text-wrap mt-1"[^>]*>Project Sync</span>',
        week,
    )
    assert re.search(
        r'<span class="badge bg-warning text-dark d-block text-start text-wrap mt-1"[^>]*>Weekend Support</span>',
        week,
    )
    # The time range stays on the line below the pill.
    blocks = re.findall(r'<p class="mb-2[^"]*"[^>]*>(.*?)</p>', week, re.S)
    assert blocks
    assert any("09:00–17:00" in block for block in blocks)
    assert any("11:00–12:00" in block for block in blocks)
    # The legend card still explains the colors.
    assert "Calendar Legend" in week


def test_schedule_events_carry_user_email_for_freeze_filter(client):
    """Every event carries data-user-email, which the frozen
    site's in-browser filter matches on (the live app filters
    server-side and ignores the attribute)."""
    login(client)
    for view in ("week", "month", "list"):
        html = _html(client, f"/schedule?view={view}")
        assert html.count('data-user-email="jane.doe@example.com"') > 0, view


def test_prev_next_are_link_buttons_in_the_content_card(client):
    """Prev/next live in the content card's header, not the
    Filters card: ‹ Previous, the date picker, and Next ›
    as one centered group, with Export and Print at the
    header's right. The labels carry no view word, so the
    buttons stay one width in every view; Clear is the only
    outline-secondary button left in the Filters card."""
    login(client)
    html = _html(client, "/schedule?view=week")
    assert "Previous week" not in html and "Next week" not in html
    prev = re.search(
        r'class="btn btn-link schedule-nav" href="(/schedule\?view=week[^"]*)">‹ Previous</a>',
        html,
    )
    nxt = re.search(
        r'class="btn btn-link schedule-nav" href="(/schedule\?view=week[^"]*)">Next ›</a>',
        html,
    )
    assert prev and nxt
    # Order in the markup: Previous, then the centered
    # title (the date picker now), then Next, then Export
    # and Print — all inside the one content card's header.
    title = html.index('name="week_start"')
    export = html.index('id="schedule-export"')
    printing = html.index('onclick="window.print()"')
    assert prev.start() < title < nxt.start() < export < printing
    assert html.count('class="btn btn-link schedule-nav"') == 2
    assert html.count('class="card-header card-header-schedule-nav"') == 1
    # Export/Print moved out of the Filters card: neither
    # appears before the content card starts.
    before_content = html.split('id="schedule-content"', 1)[0]
    assert "schedule-export" not in before_content
    assert "window.print()" not in before_content
    # Clear is still an outline-secondary button in the form.
    assert re.search(
        r'class="btn btn-outline-secondary" href="/schedule\?view=week[^"]*">Clear</a>',
        html,
    )


def test_filters_and_legend_share_a_row(client):
    """Filters takes 75% (col-lg-9), the Calendar Legend the
    remaining 25% (col-lg-3), side by side above the content
    card — the legend used to sit full-width below it. Both
    cards are h-100 so the row is one height."""
    login(client)
    html = _html(client, "/schedule?view=week")
    filters_at = html.index(">Filters</h3>")
    legend_at = html.index(">Calendar Legend</h3>")
    content_at = html.index('id="schedule-content"')
    assert html.index("col-lg-9") < filters_at
    assert filters_at < html.index("col-lg-3") < legend_at < content_at
    assert html.count('class="card h-100"') == 2


def test_schedule_top_row_has_a_gap_and_readable_chips(client):
    """The Filters/Legend row must not sit flush on the content
    card: both cards are h-100, which swallows their bottom
    margin, so the row itself carries mb-3 (same fix as the
    attendance top row). The day-card grid gap is 1rem, not
    the 0.5rem that read as touching in dark mode. The filter
    chips and Clear use the theme's secondary text color,
    not the raw outline-secondary grey. The legend has no
    bullets and reads a size up."""
    from pathlib import Path

    login(client)
    html = _html(client, "/schedule?view=week")
    row_at = html.index('<div class="row mb-3">')
    content_at = html.index('id="schedule-content"')
    assert row_at < content_at
    assert '<ul class="list-unstyled d-grid gap-2 mb-0 fs-5">' in html
    css = (
        Path(__file__).resolve().parent.parent / "workspace_monitor" / "static" / "style.css"
    ).read_text(encoding="utf-8")
    kanban = css.split(".schedule-kanban {")[1].split("}")[0]
    assert "gap: 1rem;" in kanban
    assert (
        "#schedule-filters .btn-check:not(:checked) + label.btn-outline-secondary:not(:hover)"
        in css
    )
    assert "#schedule-filters a.btn-outline-secondary:not(:hover)" in css


def test_invalid_view_falls_back_to_week(client):
    login(client)
    html = _html(client, "/schedule?view=banana")
    assert len(_day_cards(html)) == 7
    assert 'nav-link active" href="/schedule?view=week' in html
    # The dropped fortnight view falls back the same way.
    html = _html(client, "/schedule?view=fortnight")
    assert len(_day_cards(html)) == 7
    assert 'nav-link active" href="/schedule?view=week' in html


def test_switcher_and_prev_next_preserve_user_filter(client):
    login(client)
    html = _html(client, "/schedule?view=week&user_emails=admin%40example.com")
    assert "user_emails=admin%40example.com" in html
    # The prev link itself carries the filter.
    match = re.search(r'class="btn btn-link schedule-nav" href="([^"]*)">‹ Previous</a>', html)
    assert match and "user_emails=admin%40example.com" in match.group(1)


def test_filters_auto_apply_without_a_show_button(client):
    """No Show button anymore: a chip toggle or a date change
    refreshes just the content card (the script fetches the
    filtered page and swaps #schedule-content, pushing the new
    URL), with a plain form submit as the fallback and a
    noscript Apply button when JavaScript is off."""
    login(client)
    html = _html(client, "/schedule?view=week")
    assert ">Show</button>" not in html
    assert 'id="schedule-filters"' in html
    assert 'id="schedule-content"' in html
    assert 'id="schedule-export"' in html
    assert "LIVE-ONLY-START" in html and "LIVE-ONLY-END" in html
    assert "fetch(" in html
    assert "history.pushState" in html
    assert "popstate" in html
    assert "form.submit()" in html
    # The month picker's "YYYY-MM" value is normalized to
    # the 1st in the refresh URL, like prev/next produce.
    assert 'start + "-01"' in html
    assert (
        '<noscript><button type="submit" class="btn btn-primary">Apply filters</button></noscript>'
        in html
    )
    # The hidden submit keeps Enter working in the date field.
    assert 'type="submit" class="visually-hidden" tabindex="-1"' in html
    # The export link lives in the content header now, so it
    # swaps with the content and always carries the fresh
    # view's URL — no sync needed.
    assert "schedule-export" in html


def test_filter_is_toggle_chips_not_a_multiselect(client):
    """One chip per user (dot + name); click to add or remove
    and the schedule refreshes — no Show button, no
    Ctrl+click multi-select box anymore."""
    login(client)
    html = _html(client, "/schedule?view=week")
    assert 'name="user_emails" multiple' not in html
    assert html.count('type="checkbox" class="btn-check"') == 15
    assert 'name="user_emails" value="jane.doe@example.com"' in html
    assert "Jane Doe</label>" in html
    # The chip carries the user's color dot.
    from workspace_monitor.database import DEMO_USERS
    from workspace_monitor.user_colors import build_user_colors

    colors = build_user_colors([email for email, *_ in DEMO_USERS])
    assert colors["jane.doe@example.com"] in html
    # Selecting two users and showing filters to both; the other
    # users' events are gone (their names stay only as chips).
    filtered = _html(
        client,
        "/schedule?view=week&user_emails=jane.doe%40example.com&user_emails=john.smith%40example.com",
    )
    blocks = re.findall(r'<p class="mb-2[^"]*"[^>]*>(.*?)</p>', filtered, re.S)
    assert blocks
    texts = [re.sub(r"<[^>]+>", "", block) for block in blocks]
    assert any("Jane Doe" in text for text in texts)
    assert any("John Smith" in text for text in texts)
    assert all("System Administrator" not in text for text in texts)


def test_clear_link_drops_only_the_user_filter(client):
    login(client)
    html = _html(client, "/schedule?view=week&user_emails=jane.doe%40example.com")
    assert 'href="/schedule?view=week&amp;week_start=' in html
    assert ">Clear</a>" in html
    # The clear link carries no user_emails at all.
    match = re.search(r'href="([^"]*)">Clear</a>', html)
    assert match and "user_emails" not in match.group(1)
    assert "view=week" in match.group(1)


def _monday() -> str:
    """Monday of the current week: the seed covers today ±20
    days, so this week is always populated, whatever the date."""
    from datetime import timedelta

    today = date.today()
    return (today - timedelta(days=today.weekday())).isoformat()


def test_export_ics_matches_the_current_view(client):
    login(client)
    monday = _monday()
    response = client.get(f"/schedule/export.ics?view=week&week_start={monday}")
    assert response.status_code == 200
    assert response.mimetype == "text/calendar"
    assert (
        'attachment; filename="workspace-schedule.ics"' in response.headers["Content-Disposition"]
    )
    body = response.get_data(as_text=True)
    assert body.startswith("BEGIN:VCALENDAR\r\n")
    assert "VERSION:2.0" in body
    assert "PRODID:-//workspace-monitor//Schedule//EN" in body
    assert "BEGIN:VEVENT" in body and "END:VCALENDAR" in body
    assert "SUMMARY:Regular Shift" in body
    assert f"DTSTART:{monday.replace('-', '')}T090000" in body
    assert f"DTEND:{monday.replace('-', '')}T170000" in body
    # CRLF line endings, no bare LF.
    assert "\n" not in body.replace("\r\n", "")


def test_export_ics_respects_the_user_filter(client):
    login(client)
    response = client.get(
        f"/schedule/export.ics?view=week&week_start={_monday()}"
        "&user_emails=jane.doe%40example.com"
    )
    body = response.get_data(as_text=True)
    assert "Jane Doe (jane.doe@example.com)" in body
    assert "admin@example.com" not in body
    assert body.count("BEGIN:VEVENT") > 0


def test_export_ics_standard_user_sees_only_own_events(client):
    login(client, "user@example.com")
    response = client.get(f"/schedule/export.ics?view=week&week_start={_monday()}")
    body = response.get_data(as_text=True)
    assert "user@example.com" in body
    assert "jane.doe@example.com" not in body


def test_schedule_has_export_and_print_buttons(client):
    login(client)
    html = _html(client, "/schedule?view=week")
    assert "Export (.ics)" in html
    assert 'href="/schedule/export.ics?view=week' in html
    assert 'onclick="window.print()">Print</button>' in html
    # The export link preserves the user filter.
    filtered = _html(client, "/schedule?view=week&user_emails=jane.doe%40example.com")
    match = re.search(r'href="([^"]*export\.ics[^"]*)"', filtered)
    assert match and "user_emails=jane.doe%40example.com" in match.group(1)


def test_print_stylesheet_hides_chrome_and_forces_black_on_white():
    repo_root = Path(__file__).resolve().parent.parent
    css = (repo_root / "workspace_monitor" / "static" / "style.css").read_text(encoding="utf-8")
    assert "@media print" in css
    for selector in (".app-header", ".app-sidebar", ".app-footer", ".no-print"):
        assert selector in css
    assert "break-inside: avoid" in css


def test_standard_user_sees_only_own_events_in_all_views(client):
    login(client, "user@example.com")
    for view in ("week", "month", "list"):
        html = _html(client, f"/schedule?view={view}")
        assert "admin@example.com" not in html
        assert "user@example.com" in html
