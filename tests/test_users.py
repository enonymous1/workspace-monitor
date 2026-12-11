"""User colors: assignable from the Users tab, used on the
schedule and the attendance map."""

from tests.conftest import login


def _colors(client):
    from workspace_monitor.database import get_db_connection
    from workspace_monitor.user_colors import build_user_colors

    # The test app's DB path lives in its config; the module-level
    # default path is never the test database.
    conn = get_db_connection(db_path=client.application.config["WM_DB_PATH"])
    try:
        rows = conn.execute("SELECT email, color FROM users").fetchall()
    finally:
        conn.close()
    return build_user_colors([r[0] for r in rows], {r[0]: r[1] for r in rows})


def test_users_page_shows_color_column(client):
    login(client)
    html = client.get("/users").get_data(as_text=True)
    assert "<th data-no-sort>Color</th>" in html
    assert 'type="color"' in html
    assert 'name="color"' in html
    # The default palette color is the picker's value.
    colors = _colors(client)
    assert f'value="{colors["jane.doe@example.com"]}"' in html


def test_admin_can_set_a_user_color(client):
    login(client)
    response = client.post(
        "/users/set-color",
        data={"email": "jane.doe@example.com", "color": "#123456", "action": "save"},
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Color set for jane.doe@example.com." in response.get_data(as_text=True)
    assert _colors(client)["jane.doe@example.com"] == "#123456"
    # The dot beside the picker shows the same color as the
    # picker itself: on the frozen demo the picker is a live
    # input, so the two can drift apart unless the freeze
    # script syncs them — a fresh render must agree.
    users = client.get("/users").get_data(as_text=True)
    assert '<span class="user-dot" style="background-color: #123456;">' in users
    assert 'value="#123456"' in users
    # The stored color shows on the schedule and the map page.
    schedule = client.get("/schedule").get_data(as_text=True)
    assert "#123456" in schedule
    attendance = client.get("/attendance").get_data(as_text=True)
    assert "#123456" in attendance
    # Everyone else keeps their palette color.
    assert _colors(client)["john.smith@example.com"] != "#123456"


def test_invalid_color_is_refused_and_not_stored(client):
    login(client)
    before = _colors(client)["jane.doe@example.com"]
    response = client.post(
        "/users/set-color",
        data={"email": "jane.doe@example.com", "color": "red", "action": "save"},
        follow_redirects=True,
    )
    assert "Color must be a #rrggbb hex color." in response.get_data(as_text=True)
    assert _colors(client)["jane.doe@example.com"] == before
    response = client.post(
        "/users/set-color",
        data={"email": "jane.doe@example.com", "color": "#12345", "action": "save"},
        follow_redirects=True,
    )
    assert _colors(client)["jane.doe@example.com"] == before


def test_reset_restores_the_palette_color(client):
    login(client)
    client.post(
        "/users/set-color",
        data={"email": "jane.doe@example.com", "color": "#123456", "action": "save"},
        follow_redirects=True,
    )
    assert _colors(client)["jane.doe@example.com"] == "#123456"
    response = client.post(
        "/users/set-color",
        data={"email": "jane.doe@example.com", "action": "reset"},
        follow_redirects=True,
    )
    assert "Color reset for jane.doe@example.com" in response.get_data(as_text=True)
    assert _colors(client)["jane.doe@example.com"] != "#123456"


def test_set_color_requires_admin(client):
    login(client, "user@example.com")
    response = client.post(
        "/users/set-color",
        data={"email": "jane.doe@example.com", "color": "#123456", "action": "save"},
    )
    assert response.status_code == 403


def test_set_color_unknown_user_is_refused(client):
    login(client)
    response = client.post(
        "/users/set-color",
        data={"email": "ghost@example.com", "color": "#123456", "action": "save"},
        follow_redirects=True,
    )
    assert "User not found." in response.get_data(as_text=True)


def test_password_over_72_bytes_is_refused_on_create(client):
    # bcrypt 5 raises ValueError past 72 bytes instead of
    # truncating; the form must refuse it, not 500.
    login(client)
    response = client.post(
        "/users/add",
        data={
            "email": "longpw@example.com",
            "full_name": "Long Password",
            "password": "x" * 73,
            "role": "Standard",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Password must be at most 72 bytes." in response.get_data(as_text=True)
    assert "longpw@example.com" not in client.get("/users").get_data(as_text=True)


def test_password_over_72_bytes_is_refused_on_reset(client):
    login(client)
    long_password = "é" * 37  # 74 bytes in UTF-8, 37 characters
    response = client.post(
        "/users/reset-password",
        data={
            "email": "jane.doe@example.com",
            "new_password": long_password,
            "confirm_password": long_password,
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "New password must be at most 72 bytes." in response.get_data(as_text=True)


def test_password_of_exactly_72_bytes_is_accepted(client):
    login(client)
    password = "é" * 36  # exactly 72 bytes in UTF-8
    response = client.post(
        "/users/add",
        data={
            "email": "exactpw@example.com",
            "full_name": "Exact Password",
            "password": password,
            "role": "Standard",
        },
        follow_redirects=True,
    )
    assert "User exactpw@example.com created." in response.get_data(as_text=True)
    # And it logs in: verify path handles the boundary too.
    client.post("/logout")
    response = client.post(
        "/login",
        data={"email": "exactpw@example.com", "password": password},
        follow_redirects=True,
    )
    assert "Welcome, Exact Password!" in response.get_data(as_text=True)


def test_login_with_overlong_password_fails_cleanly(client):
    response = client.post(
        "/login",
        data={"email": "admin@example.com", "password": "x" * 200},
        follow_redirects=True,
    )
    assert response.status_code == 401
    assert "Invalid email or password." in response.get_data(as_text=True)
