"""Attendance page: grouped clock-in/out buttons, filterable /
sortable / searchable records with page size + load more, and
per-user coloured map pins."""

from __future__ import annotations

import re
import sqlite3

import requests

import workspace_monitor.routes.attendance as attendance_routes
from tests.conftest import login


def test_clock_in_known_locations_dropdown(client):
    """The location name is an editable dropdown (datalist)
    of the places clocked in at before, each carrying its
    most recent coordinates for the script to fill in.
    Standard users see only their own rows' locations."""
    login(client)
    html = _html(client)
    assert 'id="location_name"' in html
    assert 'list="known-locations"' in html
    assert 'id="known-locations"' in html
    assert 'value="Stafford Hub"' in html
    match = re.search(
        r'<option value="Stafford Hub" data-lat="([\d.-]+)" data-lng="([\d.-]+)">', html
    )
    assert match, "Stafford Hub option carries no coordinates"
    lat, lon = float(match.group(1)), float(match.group(2))
    assert -90 <= lat <= 90 and -180 <= lon <= 180
    # One option per distinct location in the seeded data.
    db_path = client.application.config["WM_DB_PATH"]
    conn = sqlite3.connect(db_path)
    try:
        expected = conn.execute("SELECT COUNT(DISTINCT location_name) FROM attendance").fetchone()[
            0
        ]
    finally:
        conn.close()
    datalist = re.search(r'<datalist id="known-locations">(.*?)</datalist>', html, re.S)
    assert datalist
    assert datalist.group(1).count("<option") == expected

    login(client, "user@example.com")
    html = _html(client)
    datalist = re.search(r'<datalist id="known-locations">(.*?)</datalist>', html, re.S)
    assert datalist
    conn = sqlite3.connect(client.application.config["WM_DB_PATH"])
    try:
        expected = conn.execute(
            "SELECT COUNT(DISTINCT location_name) FROM attendance"
            " WHERE user_email = 'user@example.com'"
        ).fetchone()[0]
    finally:
        conn.close()
    assert datalist.group(1).count("<option") == expected


def test_attendance_geocode_endpoint(client, monkeypatch):
    """GET /attendance/geocode looks an address up via the
    same Nominatim service as the Distance page (mocked
    here) and returns JSON coordinates."""
    login(client)
    monkeypatch.setattr(attendance_routes, "get_coordinates", lambda q, timeout: (38.15, -77.71))
    response = client.get("/attendance/geocode?q=Stafford+Courthouse")
    assert response.status_code == 200
    assert response.get_json() == {"latitude": 38.15, "longitude": -77.71}
    assert client.get("/attendance/geocode").status_code == 400
    assert client.get("/attendance/geocode?q=%20%20").status_code == 400

    monkeypatch.setattr(attendance_routes, "get_coordinates", lambda q, timeout: None)
    assert client.get("/attendance/geocode?q=Nowhere").status_code == 404

    def _boom(q, timeout):
        raise requests.RequestException("down")

    monkeypatch.setattr(attendance_routes, "get_coordinates", _boom)
    assert client.get("/attendance/geocode?q=Stafford").status_code == 502

    # The address search UI is on the page: a search box and
    # button outside the clock-in form, with a status line.
    html = _html(client)
    assert 'id="address-search"' in html
    assert 'id="address-search-btn"' in html
    assert 'id="address-search-status"' in html


def _html(client, path="/attendance"):
    return client.get(path).get_data(as_text=True)


def _tbody(html):
    # Grouped pages render one <tbody> per day, so join them
    # all; a flat page has one tbody and behaves the same.
    bodies = re.findall(r"<tbody>(.*?)</tbody>", html, re.S)
    assert bodies, "no table body on attendance page"
    return "".join(bodies)


def _button(html, label):
    match = re.search(r"<button[^>]*>\s*(?:<i[^>]*></i>\s*)?" + re.escape(label), html)
    assert match, f"no {label} button"
    return match.group(0)


def _clock_times(html):
    # Clock-in is the second cell of each row (the third is clock-out,
    # which shares the same timestamp format).
    return re.findall(
        r"<tr data-user-email=\"[^\"]+\"><td>.*?</td><td>(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})</td>",
        _tbody(html),
        re.S,
    )


def test_clock_buttons_grouped_and_state_aware(client):
    login(client, "user@example.com")
    html = _html(client)
    # Clock In / Clock Out submit their forms via form="…"
    # from the last row; Use my location sits on the search
    # row instead of the buttons row.
    assert 'form="clockin-form"' in html
    assert 'form="clockout-form"' in html
    assert 'id="clockin-form"' in html and 'id="clockout-form"' in html
    # Distinct styles: green start, red stop, outline for location.
    assert "btn-success" in _button(html, "Clock In")
    assert "btn-danger" in _button(html, "Clock Out")
    assert "btn-outline-secondary" in _button(html, "Use my location")
    # Not clocked in: Clock In enabled, Clock Out disabled.
    assert "disabled" not in _button(html, "Clock In")
    assert "disabled" in _button(html, "Clock Out")
    assert "You are not currently clocked in." in html

    client.post(
        "/attendance/clock-in",
        data={"latitude": "38.3", "longitude": "-77.5", "location_name": "Test Site"},
        follow_redirects=True,
    )
    html = _html(client)
    assert "disabled" in _button(html, "Clock In")
    assert "disabled" not in _button(html, "Clock Out")
    assert "You are currently clocked in." in html


def test_clock_card_rows_are_ordered_and_spread(client):
    """Location name first, Latitude + Longitude side by side,
    the search row carries Find address and Use my location,
    the status is a heading, Clock In / Clock Out are the
    last row, and the body spreads the rows down the card."""
    login(client)
    html = _html(client)
    name = html.index('id="location_name"')
    lat = html.index('id="latitude"')
    lon = html.index('id="longitude"')
    search = html.index('id="address-search"')
    find = html.index('id="address-search-btn"')
    use = html.index('id="use-location"')
    status = html.index("You are not currently clocked in.")
    clock_in = html.index('form="clockin-form"')
    clock_out = html.index('form="clockout-form"')
    assert name < lat < lon < search < find < use < status < clock_in < clock_out
    # Lat/lng share a row (col-6 each).
    assert html.count('class="col-6"') == 2
    # The status is a heading, not small grey text.
    assert '<h3 class="h5 mb-0 text-muted">You are not currently clocked in.</h3>' in html
    # The body spreads the rows: flex column, space between.
    assert "d-flex flex-column justify-content-between gap-3" in html


def test_records_default_page_size_and_load_more(client):
    login(client)
    html = _html(client)
    assert "Showing 20 of 75 records." in html
    # Data rows only: the day-group header rows are <tr> too
    # (they carry a <th>, not <td>).
    assert len(re.findall(r'<tr data-user-email="', _tbody(html))) == 20
    assert "offset=20" in html and "Load more" in html
    for size in ("10", "20", "50", "100"):
        assert f'value="{size}"' in html

    html = _html(client, "/attendance?per_page=10")
    assert "Showing 10 of 75 records." in html
    html = _html(client, "/attendance?per_page=100")
    assert "Showing 75 of 75 records." in html
    assert "Load more" not in html
    # An invalid size falls back to the default, not an error.
    html = _html(client, "/attendance?per_page=999")
    assert "Showing 20 of 75 records." in html
    # Last page: offset past the end shows the remainder, no more link.
    html = _html(client, "/attendance?per_page=10&offset=70")
    assert "Showing 71–75 of 75 records." in html
    assert "Load more" not in html


def test_records_search_and_filters(client):
    login(client)
    html = _html(client, "/attendance?q=jane.doe")
    assert "Showing 5 of 5 records." in html
    assert "jane.doe@example.com" in _tbody(html)
    html = _html(client, "/attendance?q=Stafford Hub")
    assert "Stafford Hub" in _tbody(html)
    assert "of 75 records" not in html
    # Seed rows are all closed, so the open filter matches nothing.
    html = _html(client, "/attendance?status=open")
    assert "No attendance records match these filters." in html
    assert "Showing 0 of 0 records." in html or "No records." in html
    html = _html(client, "/attendance?status=closed")
    assert "Showing 20 of 75 records." in html


def test_filter_dropdowns_auto_apply(client):
    """The four dropdowns submit on change — no Filter click
    needed for a user, status, sort, or page size. The Search
    box does not auto-apply (typing would reload on every
    keystroke), so the Filter button stays for search."""
    login(client)
    html = _html(client, "/attendance")
    for select in ("user_email", "status", "sort", "per_page"):
        assert (
            f'<select name="{select}" id="{select}" class="form-select"'
            ' onchange="this.form.submit()">' in html
        ), select
    assert 'name="q" id="q"' in html
    # The filter form has an id the frozen site's in-browser
    # script hooks (see scripts/freeze.py).
    assert 'id="attendance-filters"' in html
    # The search input itself carries no onchange.
    search_tag = re.search(r'<input[^>]*name="q"[^>]*>', html)
    assert search_tag and "onchange" not in search_tag.group(0)
    assert ">Filter</button>" in html
    # Every data row carries its user for the frozen site's
    # in-browser filter (the live app filters server-side and
    # ignores the attribute); the Showing line has a hook so
    # the frozen filter can rewrite it while a user is picked.
    assert html.count('data-user-email="jane.doe@example.com"') > 0
    assert 'id="attendance-showing"' in html


def test_day_label_format():
    """'2026-11-30' -> 'Monday, November 30, 2026' — weekday
    and month names, day as an int (no zero-padded '05')."""
    from workspace_monitor.routes.attendance import _day_label

    assert _day_label("2026-11-30") == "Monday, November 30, 2026"
    assert _day_label("2026-11-29") == "Sunday, November 29, 2026"
    assert _day_label("2026-11-05") == "Thursday, November 5, 2026"


def test_seed_attendance_days_end_on_local_today(client):
    """The seed's attendance days end on the LOCAL today.

    The seed used to derive them from a UTC datetime, so
    between 19:00 and midnight EST its "today" was already
    tomorrow and the day-grouping tests failed (caught
    2026-12-01, when the UTC date had rolled to Dec 2 while
    the local date was still Dec 1)."""
    import sqlite3
    from datetime import date

    db_path = client.application.config["WM_DB_PATH"]
    conn = sqlite3.connect(db_path)
    try:
        latest = conn.execute(
            "SELECT MAX(substr(clock_in_time, 1, 10)) FROM attendance"
        ).fetchone()[0]
        days = conn.execute(
            "SELECT COUNT(DISTINCT substr(clock_in_time, 1, 10)) FROM attendance"
        ).fetchone()[0]
    finally:
        conn.close()
    assert latest == date.today().isoformat()
    assert days == 5


def test_records_grouped_by_day_with_totals(client):
    """Chronological sorts group the page's rows under one
    header per day: weekday, date, and the day's total under
    the current filters. The seed holds 15 rows a day, so
    page 1 (20 rows) is 15 of today + 5 of yesterday, and
    both headers still say 15 records — the day's total,
    not the rows on this page."""
    from datetime import date, timedelta

    from workspace_monitor.routes.attendance import _day_label

    today = date.today()
    yesterday = today - timedelta(days=1)
    login(client)
    html = _html(client)
    today_hdr = f"{_day_label(today.isoformat())} — 15 records"
    yday_hdr = f"{_day_label(yesterday.isoformat())} — 15 records"
    assert today_hdr in html
    assert yday_hdr in html
    assert html.index(today_hdr) < html.index(yday_hdr)
    parts = re.split(r'class="day-group-header"', _tbody(html))
    assert len(parts) == 3, "page 1 should carry two day headers"
    assert parts[1].count('<tr data-user-email="') == 15
    # Clock-in is 09:00; the clock-out cell carries the same
    # date, so match the full clock-in cell, not the date.
    assert parts[1].count(f"<td>{today.isoformat()} 09:00:00</td>") == 15
    assert parts[2].count('<tr data-user-email="') == 5
    assert parts[2].count(f"<td>{yesterday.isoformat()} 09:00:00</td>") == 5


def test_records_split_day_repeats_its_header(client):
    """A day split across pages gets its header again on the
    next page, with the same day total. Page 2 is the
    remaining 10 of yesterday + 10 of the day before."""
    from datetime import date, timedelta

    from workspace_monitor.routes.attendance import _day_label

    today = date.today()
    yesterday = today - timedelta(days=1)
    day_before = today - timedelta(days=2)
    login(client)
    html = _html(client, "/attendance?offset=20")
    assert f"{_day_label(yesterday.isoformat())} — 15 records" in html
    assert f"{_day_label(day_before.isoformat())} — 15 records" in html
    parts = re.split(r'class="day-group-header"', _tbody(html))
    assert len(parts) == 3
    assert parts[1].count('<tr data-user-email="') == 10
    assert parts[2].count('<tr data-user-email="') == 10


def test_records_grouped_oldest_first(client):
    """Oldest first groups too, days in ascending order."""
    from datetime import date, timedelta

    from workspace_monitor.routes.attendance import _day_label

    today = date.today()
    oldest = today - timedelta(days=4)
    second = today - timedelta(days=3)
    login(client)
    html = _html(client, "/attendance?sort=oldest")
    assert f"{_day_label(oldest.isoformat())} — 15 records" in html
    # Page 1 holds the two oldest days only; today is not on it.
    assert html.index(_day_label(oldest.isoformat())) < html.index(_day_label(second.isoformat()))


def test_records_not_grouped_when_sorted_by_user_or_location(client):
    """Sorted by user or location the same day recurs under
    different people, so those sorts stay flat — no headers."""
    login(client)
    assert 'class="day-group-header"' not in _html(client, "/attendance?sort=user")
    assert 'class="day-group-header"' not in _html(client, "/attendance?sort=location")


def test_records_day_totals_respect_the_filter(client):
    """The header count is the day's total under the current
    filters. One user has a single row a day, so each of
    their five day headers says '1 record' (singular)."""
    login(client)
    html = _html(client, "/attendance?user_email=user@example.com&per_page=100")
    assert html.count('class="day-group-header"') == 5
    assert html.count(" — 1 record</th>") == 5
    assert "15 records" not in html
    # A Standard user sees the same for their own rows.
    login(client, "user@example.com")
    html = _html(client)
    assert html.count('class="day-group-header"') == 5
    assert html.count(" — 1 record</th>") == 5


def test_records_sort(client):
    login(client)
    assert _clock_times(_html(client, "/attendance?sort=oldest")) == sorted(
        _clock_times(_html(client, "/attendance?sort=oldest"))
    )
    assert _clock_times(_html(client, "/attendance?sort=newest")) == sorted(
        _clock_times(_html(client, "/attendance?sort=newest")), reverse=True
    )


def test_user_filter_is_privileged_only(client):
    login(client)
    html = _html(client, "/attendance?user_email=user@example.com&per_page=100")
    assert "user@example.com" in _tbody(html)
    assert "admin@example.com" not in _tbody(html)
    # A Standard user asking for someone else's rows still sees
    # only their own.
    login(client, "user@example.com")
    html = _html(client, "/attendance?user_email=admin@example.com&per_page=100")
    assert "admin@example.com" not in _tbody(html)
    assert "user@example.com" in _tbody(html)


def test_map_pins_coloured_per_user(client):
    from workspace_monitor.database import DEMO_USERS
    from workspace_monitor.routes.attendance import build_user_colors

    login(client)
    html = _html(client, "/attendance?per_page=100")
    assert "L.marker(" in html
    # Pins are real pins, not dots; the only circleMarker is the
    # "You are here" dot from the locate button, not a pin.
    assert html.count("L.circleMarker") == 1
    assert "L.circleMarker([lat, lon]" in html
    colours = set(re.findall(r'pinIcon\("(#[0-9a-f]{6})"\)', html))
    assert len(colours) > 1, "every pin has the same colour"
    # Deterministic by roster order: every demo user gets a
    # different colour, and the admin's and Jane's differ.
    expected = build_user_colors([email for email, *_ in DEMO_USERS])
    assert len(set(expected.values())) == len(DEMO_USERS)
    assert expected["admin@example.com"] in html
    assert expected["jane.doe@example.com"] in html
    assert expected["admin@example.com"] != expected["jane.doe@example.com"]
    # Legend names the users; table dots match the pin colours.
    assert "Each user has one pin colour." in html
    assert "Jane Doe (jane.doe@example.com)" in html
    assert 'class="user-dot"' in html


def test_map_has_home_reset_button(client):
    login(client)
    html = _html(client, "/attendance?per_page=100")
    assert "Reset map view" in html
    assert "bi-house-fill" in html
    # The reset restores the same view the map starts at.
    assert "HOME_VIEW = {center: [38.3, -77.8], zoom: 8}" in html
    assert "map.setView(HOME_VIEW.center, HOME_VIEW.zoom)" in html


def test_clock_card_and_map_are_side_by_side(client):
    """Clock in/out and the map share one row, half-width each
    on wide screens (col-lg-6 stacks below 992px); the records
    card stays full-width underneath."""
    login(client)
    html = _html(client, "/attendance?per_page=100")
    assert html.count('class="col-lg-6"') == 2
    row = html.index('<div class="row mb-3">')
    clock = html.index("Clock in / out")
    map_card = html.index("Clock-in map")
    records = html.index("Attendance records")
    assert row < clock < map_card < records
    # With no pins to show there is no map column and the clock
    # card takes the full width.
    empty = _html(client, "/attendance?status=open")
    assert "Clock-in map" not in empty
    assert 'class="col-lg-6"' not in empty


def test_top_cards_are_equal_height(client):
    """Both top cards stretch to the row height (h-100), so the
    clock card is as tall as the map card."""
    login(client)
    html = _html(client, "/attendance?per_page=100")
    # The clock card is flex-column as well (its body spreads
    # the rows), so match h-100 loosely: both top cards carry it.
    assert len(re.findall(r'class="card h-100[^"]*"', html)) == 2
    assert 'class="card h-100 d-flex flex-column"' in html
    # The h-100 cards swallow their margin-bottom into the row,
    # so the row itself carries the gap to the records card.
    assert '<div class="row mb-3">' in html


def test_info_button_is_flush_right(client):
    """The "i" button sits at the right edge of the map card
    header. AdminLTE's .card-header::after clearfix is a
    zero-width flex item, so justify-content-between alone
    parks the button mid-header; ms-auto pushes it right."""
    login(client)
    html = _html(client, "/attendance?per_page=100")
    assert 'class="btn btn-sm btn-outline-secondary ms-auto"' in html


def test_map_legend_is_a_modal_not_a_card_footer(client):
    """The legend lived under the map and made the map card
    twice as tall as the clock card. It now opens from an "i"
    button in the map card's header; the pins themselves are
    clickable for name, email, and time."""
    login(client)
    html = _html(client, "/attendance?per_page=100")
    # The "i" button in the map card header opens the modal.
    assert 'data-bs-target="#map-key-modal"' in html
    assert "bi-info-circle" in html
    assert 'id="map-key-modal"' in html
    assert "Clock-in map key" in html
    assert "Tap a pin on the map for that clock-in's name, email, and time." in html
    # The legend is inside the modal, not under the map: the
    # modal carries it, and the stretch from the map card to
    # the modal carries no legend entry. (The modal sits between
    # the row and the records card, so slicing to "Attendance
    # records" would wrongly include it.)
    modal = html[html.index('id="map-key-modal"') :]
    assert "Jane Doe (jane.doe@example.com)" in modal
    assert "Each user has one pin colour." in modal
    map_card = html[html.index("Clock-in map") : html.index('id="map-key-modal"')]
    assert "Jane Doe (jane.doe@example.com)" not in map_card
    assert "Each user has one pin colour." not in map_card


def test_map_has_locate_button(client):
    """A crosshair button on the map itself, sharing the
    "Use my location" behaviour: fill the clock-in fields and
    pan the map to where you are."""
    login(client)
    html = _html(client, "/attendance?per_page=100")
    assert "Show my location" in html
    assert "bi-crosshair" in html
    assert "function locateMe()" in html
    assert "You are here" in html
    # The locate pans the map in close and marks the spot.
    assert "map.setView([lat, lon], 13)" in html
    assert "L.circleMarker([lat, lon]" in html
    # "Use my location" calls the same function when the map
    # is on the page, so the two never drift apart.
    assert "typeof locateMe === 'function'" in html
