"""New pages in v3.1: Users, Collateral, HR, Voice, Classroom."""

from __future__ import annotations

import re
from pathlib import Path

from conftest import login


def test_mileage_and_directory_carry_frozen_filter_hooks(client):
    """The mileage rows carry data-user-email and the filter
    select / totals line have ids; the directory search input
    has an id — the frozen site's in-browser scripts hook
    these (see scripts/freeze.py). The live app filters
    server-side and ignores them."""
    login(client)
    html = client.get("/mileage").get_data(as_text=True)
    assert 'id="mileage-user-filter"' in html
    assert 'id="mileage-totals"' in html
    assert html.count('data-user-email="') == 4
    html = client.get("/directory").get_data(as_text=True)
    assert 'id="directory-search"' in html


def test_users_page_admin_only(client):
    login(client, "user@example.com")
    assert client.get("/users").status_code == 403
    login(client)
    html = client.get("/users").get_data(as_text=True)
    assert "Workspace Users" in html
    assert "admin@example.com" in html


def test_users_create_suspend_reactivate_and_reset(client):
    login(client)
    response = client.post(
        "/users/add",
        data={
            "email": "newhire@example.com",
            "full_name": "New Hire",
            "department": "Operations",
            "title": "Associate",
            "role": "Standard",
            "password": "Newpass123!",
        },
        follow_redirects=True,
    )
    assert "created" in response.get_data(as_text=True)
    # Standard user cannot create users.
    login(client, "user@example.com")
    assert (
        client.post(
            "/users/add",
            data={"email": "x@example.com", "full_name": "X", "password": "Newpass123!"},
        ).status_code
        == 403
    )
    login(client)
    # Suspend, then login fails, then reactivate. Log out first:
    # a logged-in admin visiting /login is redirected home.
    client.post("/users/suspend", data={"email": "newhire@example.com"}, follow_redirects=True)
    client.post("/logout")
    assert (
        client.post(
            "/login", data={"email": "newhire@example.com", "password": "Newpass123!"}
        ).status_code
        == 401
    )
    login(client)
    client.post("/users/reactivate", data={"email": "newhire@example.com"}, follow_redirects=True)
    # Admin reset, then new password works.
    client.post(
        "/users/reset-password",
        data={
            "email": "newhire@example.com",
            "new_password": "Resetpass123!",
            "confirm_password": "Resetpass123!",
        },
        follow_redirects=True,
    )
    response = client.post(
        "/login",
        data={"email": "newhire@example.com", "password": "Resetpass123!"},
        follow_redirects=True,
    )
    assert response.status_code == 200


def test_user_color_saves_without_an_action_button(client):
    """The color picker auto-submits on change now, so the
    set-color endpoint must save when no action=save button
    was pressed (its default), and Reset still clears it."""
    import sqlite3

    login(client)
    response = client.post(
        "/users/set-color",
        data={"email": "jane.doe@example.com", "color": "#123456"},
        follow_redirects=True,
    )
    assert "Color set for jane.doe@example.com" in response.get_data(as_text=True)
    db_path = client.application.config["WM_DB_PATH"]
    conn = sqlite3.connect(db_path)
    try:
        row = conn.execute(
            "SELECT color FROM users WHERE email = ?", ("jane.doe@example.com",)
        ).fetchone()
    finally:
        conn.close()
    assert row[0] == "#123456"
    response = client.post(
        "/users/set-color",
        data={"email": "jane.doe@example.com", "action": "reset"},
        follow_redirects=True,
    )
    assert "Color reset for jane.doe@example.com" in response.get_data(as_text=True)


def test_admin_cannot_suspend_self(client):
    login(client)
    response = client.post(
        "/users/suspend", data={"email": "admin@example.com"}, follow_redirects=True
    )
    assert "cannot suspend your own" in response.get_data(as_text=True).lower()
    assert client.get("/").status_code == 200


def test_users_page_has_modal_not_inline_forms(client):
    """Add / Update / Reset live in one shared modal now: the
    page has a + button in the All users header, an Edit button
    per row, and the modal — and none of the three old cards."""
    login(client)
    html = client.get("/users").get_data(as_text=True)
    assert 'id="user-editor-modal"' in html
    assert 'class="btn btn-sm btn-outline-secondary user-add"' in html
    assert html.count('user-edit"') == 15
    assert '<h3 class="card-title">Add user</h3>' not in html
    assert '<h3 class="card-title">Update user</h3>' not in html
    assert "Reset a user's password" not in html
    assert 'id="user-reset-collapse"' in html
    assert 'id="user-editor-password-wrap"' in html
    # No per-row color Save button: picking a color submits
    # at once, and Edit reads as an action, not a disabled
    # grey button.
    assert 'value="save"' not in html
    assert 'type="color"' in html and 'onchange="this.form.submit()"' in html
    assert html.count("btn-outline-primary user-edit") == 15


def test_suspend_button_is_a_confirm_toggle(client):
    """Suspend is no longer a direct submit: one toggle button
    per row opens the status modal, which posts to the suspend
    or reactivate endpoint. Both labels share the fixed-width
    class so flipping status never shifts the row."""
    from pathlib import Path

    login(client)
    html = client.get("/users").get_data(as_text=True)
    assert 'id="user-status-modal"' in html
    assert 'id="user-status-form"' in html
    assert 'id="user-status-email"' in html
    assert 'data-suspend-url="/users/suspend"' in html
    assert 'data-reactivate-url="/users/reactivate"' in html
    assert html.count('user-status-toggle"') == 15
    # All 15 seeded users are active, so every row shows the
    # Suspend label; the Activate label is exercised by the
    # browser check after a real suspend.
    assert html.count(">Suspend</button>") == 15
    assert ">Reactivate</button>" not in html
    # No per-row direct-submit forms remain: the only
    # action="/users/suspend" is the modal's own form, and
    # reactivate reaches the page only as a data attribute.
    assert html.count('action="/users/suspend"') == 1
    assert 'action="/users/reactivate"' not in html
    css = (
        Path(__file__).resolve().parent.parent / "workspace_monitor" / "static" / "style.css"
    ).read_text(encoding="utf-8")
    status_rule = css.split(".user-status-btn {")[1].split("}")[0]
    assert "min-width: 75px;" in status_rule


def test_password_fields_have_unmask_toggles(client):
    """Every password field in the user modal (add password, new
    password, confirm) carries an eye toggle so a typed password
    can be checked before submitting."""
    login(client)
    html = client.get("/users").get_data(as_text=True)
    assert html.count('class="btn btn-outline-secondary password-toggle"') == 3
    assert html.count('<i class="bi bi-eye"></i>') == 3
    assert "closest('.password-toggle')" in html
    assert "bi-eye-slash" in html
    for field_id in (
        "user-editor-password",
        "user-reset-password",
        "user-reset-confirm",
    ):
        assert f'id="{field_id}"' in html


def test_last_login_is_friendly_local_time(client):
    """Stored UTC ISO -> 'Nov 30, 2026, 9:22 AM EST'; never
    signed in -> 'Never'; garbage passes through."""
    from workspace_monitor.helpers import format_last_login

    assert format_last_login("2026-11-30T14:22:10+00:00") == "Nov 30, 2026, 9:22 AM EST"
    assert format_last_login("2026-07-01T14:22:10+00:00") == "Jul 1, 2026, 10:22 AM EDT"
    assert format_last_login(None) == "Never"
    assert format_last_login("") == "Never"
    assert format_last_login("garbage") == "garbage"
    login(client)
    html = client.get("/users").get_data(as_text=True)
    assert re.search(r"[A-Z][a-z]{2} \d{1,2}, 2026, \d{1,2}:\d{2} [AP]M E[SD]T", html)
    assert 'title="20' in html  # raw UTC rides along on hover


def test_collateral_crud_and_mailout_reduces_stock(client):
    login(client)
    html = client.get("/collateral").get_data(as_text=True)
    assert "Spring mail-out pamphlet" in html
    assert "Below reorder level" in html
    client.post(
        "/collateral/add",
        data={
            "name": "Test Card",
            "item_type": "business card",
            "quantity": "100",
            "reorder_level": "10",
            "status": "printed",
        },
        follow_redirects=True,
    )
    html = client.get("/collateral").get_data(as_text=True)
    assert "Test Card" in html
    # Standard user cannot add.
    login(client, "user@example.com")
    assert (
        client.post(
            "/collateral/add",
            data={"name": "Nope", "item_type": "flyer", "quantity": "1", "status": "draft"},
        ).status_code
        == 403
    )
    login(client)
    # Mail-out for demo item 1 (250 on hand) reduces stock.
    client.post(
        "/collateral/mailout",
        data={"item_id": "1", "date": "2026-11-01", "recipient_count": "10"},
        follow_redirects=True,
    )
    html = client.get("/collateral").get_data(as_text=True)
    assert "240" in html
    # Item with mail-outs cannot be deleted.
    response = client.post("/collateral/delete/1", follow_redirects=True)
    assert "Cannot delete" in response.get_data(as_text=True)


def test_hr_roster_pay_admin_only_and_job_crud(client):
    login(client, "user@example.com")
    html = client.get("/hr").get_data(as_text=True)
    assert "Front Desk Associate" in html
    assert "<th>Pay-cycle hours</th>" not in html
    assert "user@example.com" in html
    assert "admin@example.com" not in html
    login(client)
    html = client.get("/hr").get_data(as_text=True)
    assert "<th>Pay-cycle hours</th>" in html
    assert "Indeed Employer Dashboard" in html
    client.post(
        "/hr/job/add",
        data={"title": "Test Role", "status": "open", "applications_count": "2"},
        follow_redirects=True,
    )
    assert "Test Role" in client.get("/hr").get_data(as_text=True)


def test_voice_manual_log_and_no_sync_claim(client):
    login(client)
    html = client.get("/voice").get_data(as_text=True)
    assert "No live sync" in html
    assert "Example Caller" in html
    client.post(
        "/voice/log",
        data={
            "date": "2026-11-02",
            "direction": "inbound",
            "contact": "Test Caller",
            "outcome": "Left message",
        },
        follow_redirects=True,
    )
    assert "Test Caller" in client.get("/voice").get_data(as_text=True)


def test_classroom_shows_sample_courses_when_not_configured(client, monkeypatch):
    """No token: two labeled sample courses above the setup
    steps — the page demonstrates its layout without looking
    like a connected account. Standard users still get 403."""
    monkeypatch.delenv("WORKSPACE_MONITOR_CLASSROOM_TOKEN", raising=False)
    login(client, "user@example.com")
    assert client.get("/classroom").status_code == 403
    login(client)
    html = client.get("/classroom").get_data(as_text=True)
    assert "Sample data" in html
    assert "Demo Training" in html
    assert "Safety 101" in html
    assert "Demo Refresher" in html
    assert "Not connected" in html
    assert "classroom.courses.readonly" in html
    # The banner comes before the courses, and the setup
    # steps come after them.
    assert html.index("Sample data") < html.index("Demo Training")
    assert html.index("Demo Training") < html.index("Not connected")


def test_classroom_error_shows_no_samples(client, monkeypatch):
    """A rejected token shows the error, never the samples."""
    import workspace_monitor.routes.classroom as classroom_route

    monkeypatch.setenv("WORKSPACE_MONITOR_CLASSROOM_TOKEN", "bad-token")
    monkeypatch.setattr(
        classroom_route,
        "get_overview",
        lambda: ([], "Token rejected (401). Re-authorize and set a fresh token."),
    )
    login(client)
    html = client.get("/classroom").get_data(as_text=True)
    assert "Token rejected (401)" in html
    assert "Sample data" not in html
    assert "Demo Training" not in html


def test_classroom_mocked_api(monkeypatch, client):
    import workspace_monitor.classroom as classroom_module
    import workspace_monitor.routes.classroom as classroom_route

    monkeypatch.setenv("WORKSPACE_MONITOR_CLASSROOM_TOKEN", "fake-token")
    # The mock stands in for real API data, so it uses
    # realistic names — never the samples' "Demo ..." names.
    monkeypatch.setattr(
        classroom_route,
        "get_overview",
        lambda: (
            [
                {
                    "id": "c1",
                    "name": "Staff Onboarding 2026",
                    "coursework": [{"title": "Fire safety walkthrough", "state": "PUBLISHED"}],
                }
            ],
            None,
        ),
    )
    # Route imports get_overview directly; the monkeypatch above
    # replaces it in the route module.
    login(client)
    html = client.get("/classroom").get_data(as_text=True)
    assert "Staff Onboarding 2026" in html
    assert "Fire safety walkthrough" in html
    # Real data never carries the sample banner or samples.
    assert "Sample data" not in html
    assert "Demo Training" not in html
    assert classroom_module.API_BASE.startswith("https://classroom.googleapis.com")


def test_collateral_add_edit_delete_are_modals(client):
    """Add / Edit / Delete / Mail-out are modals now, opened
    from the Items and Mail-out history cards — the three
    inline form cards are gone, and the row no longer asks
    for a typed ID (the Edit and Delete modals take the id
    from the clicked row). No route changed."""
    login(client)
    html = client.get("/collateral").get_data(as_text=True)
    for modal in ("item-add-modal", "item-edit-modal", "item-delete-modal", "mailout-add-modal"):
        assert f'id="{modal}"' in html
    assert html.count('item-add"') == 1
    assert html.count('item-edit"') == 3
    assert html.count('item-delete"') == 3
    assert html.count('mailout-add"') == 1
    assert '<h3 class="card-title">Add item</h3>' not in html
    assert '<h3 class="card-title">Update stock / status</h3>' not in html
    assert '<h3 class="card-title">Record a mail-out</h3>' not in html
    # The edit/delete forms carry no action in the static HTML;
    # the script sets it from the clicked row. The add forms do.
    assert 'action="/collateral/update/' not in html
    assert 'action="/collateral/delete/' not in html
    assert html.count('action="/collateral/add"') == 1
    assert html.count('action="/collateral/mailout"') == 1
    # The mail-out picks its item from a dropdown, not a typed ID.
    assert '<option value="1">Spring mail-out pamphlet</option>' in html
    # The Edit modal offers stock/status only — no name or type.
    assert html.count('name="name"') == 1
    # Edit the flyer (no mail-outs), then delete it.
    response = client.post(
        "/collateral/update/3",
        data={"quantity": "41", "reorder_level": "100", "status": "draft"},
        follow_redirects=True,
    )
    assert "Collateral item updated." in response.get_data(as_text=True)
    assert ">41<" in client.get("/collateral").get_data(as_text=True)
    response = client.post("/collateral/delete/3", follow_redirects=True)
    assert "Collateral item deleted." in response.get_data(as_text=True)
    assert "Services flyer" not in client.get("/collateral").get_data(as_text=True)
    # Standard users see the tables but no modals.
    login(client, "user@example.com")
    html = client.get("/collateral").get_data(as_text=True)
    assert 'id="item-add-modal"' not in html
    assert html.count('item-edit"') == 0
    assert html.count('item-delete"') == 0
    assert 'id="mailout-add-modal"' not in html


def test_mileage_add_and_upload_are_header_modals(client):
    """Add mileage (+) and Upload (upload icon) live on the
    Your Recorded Mileage card; the two inline form cards
    are gone. The filter form and the frozen filter hooks
    are untouched, and the modals are for every user, not
    just privileged ones."""
    import io

    login(client)
    html = client.get("/mileage").get_data(as_text=True)
    assert 'id="mileage-add-modal"' in html
    assert 'id="mileage-upload-modal"' in html
    assert html.count('mileage-add"') == 1
    assert html.count('mileage-upload"') == 1
    assert '<h3 class="card-title">Add mileage</h3>' not in html
    assert '<h3 class="card-title">Upload from CSV / Excel</h3>' not in html
    assert 'enctype="multipart/form-data"' in html
    assert 'accept=".csv,.xlsx"' in html
    assert 'id="mileage-user-filter"' in html
    assert 'id="mileage-totals"' in html
    assert html.count('data-user-email="') == 4
    response = client.post(
        "/mileage/add",
        data={
            "date": "2026-11-03",
            "start_location": "Office",
            "end_location": "Depot",
            "miles": "12.5",
            "purpose": "Test run",
        },
        follow_redirects=True,
    )
    assert "Mileage entry saved." in response.get_data(as_text=True)
    assert "Test run" in client.get("/mileage").get_data(as_text=True)
    csv_bytes = (
        b"date,start_location,end_location,miles,purpose\n2026-11-04,Office,Depot,9.5,Upload test\n"
    )
    response = client.post(
        "/mileage/upload",
        data={"file": (io.BytesIO(csv_bytes), "test.csv")},
        follow_redirects=True,
        content_type="multipart/form-data",
    )
    assert "Uploaded 1 entries." in response.get_data(as_text=True)
    assert "Upload test" in client.get("/mileage").get_data(as_text=True)
    # Standard users get the modals too.
    login(client, "user@example.com")
    html = client.get("/mileage").get_data(as_text=True)
    assert 'id="mileage-add-modal"' in html
    assert 'id="mileage-upload-modal"' in html


def test_hr_job_add_edit_delete_are_modals(client):
    """Add a job (+) and Edit/Delete per row are modals now;
    the two inline form cards are gone, and the row no
    longer asks for a typed Job ID. No route changed."""
    login(client)
    html = client.get("/hr").get_data(as_text=True)
    for modal in ("job-add-modal", "job-edit-modal", "job-delete-modal"):
        assert f'id="{modal}"' in html
    assert html.count('job-edit"') == 2
    assert html.count('job-delete"') == 2
    assert html.count('job-add"') == 1
    assert '<h3 class="card-title">Add a job description</h3>' not in html
    assert '<h3 class="card-title">Update a posting</h3>' not in html
    assert 'action="/hr/job/update/' not in html
    assert 'action="/hr/job/delete/' not in html
    assert html.count('action="/hr/job/add"') == 1
    response = client.post(
        "/hr/job/update/1",
        data={"status": "closed", "posting_url": "", "applications_count": "5"},
        follow_redirects=True,
    )
    assert "Job posting updated." in response.get_data(as_text=True)
    assert ">closed<" in client.get("/hr").get_data(as_text=True)
    response = client.post("/hr/job/delete/2", follow_redirects=True)
    assert "Job posting deleted." in response.get_data(as_text=True)
    assert "Delivery Driver" not in client.get("/hr").get_data(as_text=True)
    login(client, "user@example.com")
    html = client.get("/hr").get_data(as_text=True)
    assert 'id="job-add-modal"' not in html
    assert html.count('job-edit"') == 0
    assert html.count('job-delete"') == 0


def test_voice_log_add_delete_are_modals(client):
    """Log a call (+) and Delete per row are modals now; the
    inline form card is gone. There is no Edit modal — the
    log has no update endpoint. No route changed."""
    login(client)
    html = client.get("/voice").get_data(as_text=True)
    assert 'id="voice-log-add-modal"' in html
    assert 'id="voice-log-delete-modal"' in html
    assert html.count('voice-log-delete"') == 2
    assert html.count('voice-log-add"') == 1
    assert '<h3 class="card-title">Log a call / voicemail</h3>' not in html
    assert 'action="/voice/log/delete/' not in html
    assert html.count('action="/voice/log"') == 1
    response = client.post("/voice/log/delete/1", follow_redirects=True)
    assert "Voice log entry deleted." in response.get_data(as_text=True)
    assert client.get("/voice").get_data(as_text=True).count('voice-log-delete"') == 1
    login(client, "user@example.com")
    html = client.get("/voice").get_data(as_text=True)
    assert 'id="voice-log-add-modal"' not in html
    assert html.count('voice-log-delete"') == 0


def _template(name):
    return (
        Path(__file__).resolve().parent.parent / "workspace_monitor" / "templates" / name
    ).read_text(encoding="utf-8")


def test_tables_sort_by_default(client):
    """Every data table sorts by clicking a column header
    (static/sort.js, loaded in base.html), unless the table
    or the header carries data-no-sort. The two tables that
    must not sort: attendance records (already sorts
    server-side through its Sort dropdown) and the schedule
    month grid (a calendar). Button and color-picker columns
    never sort, and Last login sorts on the raw ISO time."""
    repo_root = Path(__file__).resolve().parent.parent
    base = (repo_root / "workspace_monitor" / "templates" / "base.html").read_text(encoding="utf-8")
    assert "sort.js" in base
    sorter = (repo_root / "workspace_monitor" / "static" / "sort.js").read_text(encoding="utf-8")
    assert "data-no-sort" in sorter
    assert "aria-sort" in sorter
    css = (repo_root / "workspace_monitor" / "static" / "style.css").read_text(encoding="utf-8")
    assert "th.sortable" in css

    assert 'class="table table-striped table-hover" data-no-sort' in _template("attendance.html")
    assert 'class="table table-bordered month-grid" data-no-sort' in _template("schedule.html")
    # The schedule list view is a list, so it stays sortable.
    assert _template("schedule.html").count('class="table table-striped table-hover"') == 1

    users = _template("users.html")
    assert "<th data-no-sort>Color</th>" in users
    assert "<th data-no-sort></th>" in users
    login(client)
    html = client.get("/users").get_data(as_text=True)
    assert html.count('data-sort="20') == 15

    assert "<th data-no-sort></th>" in _template("directory.html")
    assert "<th data-no-sort></th>" in _template("collateral.html")
    assert "<th data-no-sort></th>" in _template("hr.html")
    assert "<th data-no-sort></th>" in _template("voice.html")
    # Mileage has no action column: every header sorts.
    assert "data-no-sort" not in _template("mileage.html")
