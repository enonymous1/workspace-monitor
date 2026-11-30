"""View-as: an Admin previews the app as a lower role.

The preview is a downgrade only — the email never changes, so
a previewing Admin sees their own rows under Standard rules,
never another user's data. The override lives in
helpers.get_current_user, so every visibility rule, the nav,
and admin_required follow it with no per-route changes.
"""

from tests.conftest import login


def _html(client, path):
    return client.get(path).get_data(as_text=True)


def _set_view_as(client, role, next_path="/attendance"):
    return client.post("/view-as", data={"role": role, "next": next_path}, follow_redirects=True)


def test_view_as_select_shown_only_to_admin(client):
    login(client)
    assert 'id="view-as-form"' in _html(client, "/")
    login(client, email="jane.doe@example.com")
    assert 'id="view-as-form"' not in _html(client, "/")
    login(client, email="user@example.com")
    assert 'id="view-as-form"' not in _html(client, "/")


def test_admin_viewing_as_standard_sees_own_attendance_only(client):
    login(client)
    _set_view_as(client, "Standard")
    html = _html(client, "/attendance?per_page=100")
    # The header says what is happening.
    assert "Viewing as Standard" in html
    assert "admin@example.com (Admin)" in html
    # No user filter: Standard users always see only their own rows.
    assert 'name="user_email"' not in html
    # Only the admin's own rows, pins, and legend entries.
    assert "admin@example.com" in html
    assert "jane.doe@example.com" not in html
    assert "john.smith@example.com" not in html
    # The Users link is gone from the nav for a Standard view.
    home = _html(client, "/")
    assert 'href="/users"' not in home


def test_view_as_supervisor_keeps_privileged_reads_but_loses_users(client):
    login(client)
    _set_view_as(client, "Supervisor")
    html = _html(client, "/attendance?per_page=100")
    assert "Viewing as Supervisor" in html
    # Supervisors still read other users' rows.
    assert "jane.doe@example.com" in html
    assert 'name="user_email"' in html
    # But Users is Admin-only, so the link and the page go away.
    assert 'href="/users"' not in _html(client, "/")
    assert client.get("/users").status_code == 403


def test_view_as_standard_cannot_reach_users(client):
    login(client)
    _set_view_as(client, "Standard")
    response = client.get("/users")
    assert response.status_code == 403
    assert "This page needs the Admin role." in response.get_data(as_text=True)


def test_view_as_back_to_admin_restores(client):
    login(client)
    _set_view_as(client, "Standard")
    assert "jane.doe@example.com" not in _html(client, "/attendance?per_page=100")
    _set_view_as(client, "Admin")
    html = _html(client, "/attendance?per_page=100")
    assert "Viewing as Standard" not in html
    assert "jane.doe@example.com" in html
    assert 'name="user_email"' in html


def test_non_admin_cannot_set_view_as(client):
    login(client, email="jane.doe@example.com")
    response = client.post("/view-as", data={"role": "Standard", "next": "/"})
    assert response.status_code == 403
    # Her role is unchanged: she still reads other users' rows.
    assert 'name="user_email"' in _html(client, "/attendance?per_page=100")
    login(client, email="user@example.com")
    assert client.post("/view-as", data={"role": "Admin", "next": "/"}).status_code == 403


def test_view_as_unknown_role_ignored(client):
    login(client)
    response = _set_view_as(client, "Wizard")
    assert "Unknown role." in response.get_data(as_text=True)
    # Still the real Admin view.
    assert "jane.doe@example.com" in _html(client, "/attendance?per_page=100")


def test_view_as_cleared_on_logout(client):
    login(client)
    _set_view_as(client, "Standard")
    assert "Viewing as Standard" in _html(client, "/attendance?per_page=100")
    client.post("/logout")
    login(client)
    assert "Viewing as Standard" not in _html(client, "/attendance?per_page=100")
    assert "jane.doe@example.com" in _html(client, "/attendance?per_page=100")
