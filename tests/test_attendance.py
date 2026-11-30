"""Attendance page: grouped clock-in/out buttons, filterable /
sortable / searchable records with page size + load more, and
per-user coloured map pins."""

from __future__ import annotations

import re

from tests.conftest import login


def _html(client, path="/attendance"):
    return client.get(path).get_data(as_text=True)


def _tbody(html):
    match = re.search(r"<tbody>(.*?)</tbody>", html, re.S)
    assert match, "no table body on attendance page"
    return match.group(1)


def _button(html, label):
    match = re.search(r"<button[^>]*>\s*(?:<i[^>]*></i>\s*)?" + re.escape(label), html)
    assert match, f"no {label} button"
    return match.group(0)


def _clock_times(html):
    # Clock-in is the second cell of each row (the third is clock-out,
    # which shares the same timestamp format).
    return re.findall(
        r"<tr><td>.*?</td><td>(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})</td>",
        _tbody(html),
        re.S,
    )


def test_clock_buttons_grouped_and_state_aware(client):
    login(client, "user@example.com")
    html = _html(client)
    # One shared toolbar: the buttons submit their forms via
    # form="…", so Clock Out no longer lands alone on a second line.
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


def test_records_default_page_size_and_load_more(client):
    login(client)
    html = _html(client)
    assert "Showing 20 of 75 records." in html
    assert len(re.findall(r"<tr>", _tbody(html))) == 20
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
    assert html.count('class="card h-100"') == 2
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
