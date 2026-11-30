"""Error pages: one reusable template, shell intact.

403/404 render templates/error.html (nav, theme, logout, and
a way home) instead of Flask's bare default page. An
unauthenticated user hitting a role-gated page is redirected
to login with ?next= and an explanation, and lands on the
page they asked for after login — ?next= is honoured only
for same-site paths.
"""

from tests.conftest import login


def test_unauthenticated_redirect_carries_next_and_explanation(client):
    response = client.get("/users")
    assert response.status_code == 302
    assert response.location.endswith("/login?next=/users")
    page = client.get("/users", follow_redirects=True).get_data(as_text=True)
    assert "Log in to view that page." in page


def test_login_honours_safe_next(client):
    response = client.post(
        "/login?next=/attendance",
        data={"email": "admin@example.com", "password": "Demo1234!"},
        follow_redirects=True,
    )
    assert "Clock-in Attendance Explorer" in response.get_data(as_text=True)


def test_login_rejects_offsite_next(client):
    response = client.post(
        "/login?next=https://evil.example.com/phish",
        data={"email": "admin@example.com", "password": "Demo1234!"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert "evil.example.com" not in response.location
    assert response.location.endswith("/")


def test_403_page_is_friendly_and_names_the_role(client):
    login(client, email="user@example.com")
    response = client.get("/users")
    assert response.status_code == 403
    html = response.get_data(as_text=True)
    assert "403 — Not allowed" in html
    assert "This page needs the Admin role." in html
    assert "You are signed in as user@example.com (Standard)." in html
    assert "Back to Home" in html
    # The shell stays up: nav and logout are present.
    assert 'href="/attendance"' in html
    assert "Logout" in html


def test_403_names_the_privileged_roles_for_classroom(client):
    login(client, email="user@example.com")
    response = client.get("/classroom")
    assert response.status_code == 403
    assert "This page needs the Admin or Supervisor role." in response.get_data(as_text=True)


def test_404_page_is_friendly(client):
    login(client)
    response = client.get("/no-such-page")
    assert response.status_code == 404
    html = response.get_data(as_text=True)
    assert "404 — Page not found" in html
    assert "No page at /no-such-page." in html
    assert "Back to Home" in html


def test_404_anonymous_offers_login(client):
    response = client.get("/no-such-page")
    assert response.status_code == 404
    html = response.get_data(as_text=True)
    assert "Log in" in html
    assert "Back to Home" in html
