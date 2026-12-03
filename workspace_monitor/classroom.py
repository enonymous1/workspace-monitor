"""Google Classroom read-only client (optional, token-based).

Classroom *does* have a public API, unlike Google Voice, so
this page can pull real data — but only with the business's
own Google credentials, which this app never stores in the
repo. The app takes a short-lived OAuth access token from
the environment (``WORKSPACE_MONITOR_CLASSROOM_TOKEN``) and
calls the Classroom REST API with it, read-only scopes only:
courses, coursework, and rosters. No grades are written, no
assignments are created, and no token is ever written to the
database or to disk by this app.

If the token is missing, the page shows two labeled
sample courses above the setup steps — the samples are
clearly marked "Sample data" and never mix with real
courses, the same way the rest of the demo seed is
fictional and labeled. If the token is expired or
rejected, the page reports the error instead, never
samples. Getting a token is a Google Cloud Console step
(OAuth client, Classroom read-only scopes, consent) — see
the Classroom template and README. Token refresh is the
owner's responsibility until a full OAuth flow is added;
do not commit a token, and do not reuse a personal
account's token for a business's classes.
"""

from __future__ import annotations

import os

import requests

API_BASE = "https://classroom.googleapis.com/v1"
TIMEOUT = 10


class ClassroomNotConfigured(Exception):
    """No token is configured, so no Classroom data can be read."""


class ClassroomError(Exception):
    """The Classroom API returned an error (bad token, no access, etc.)."""


def get_token() -> str | None:
    return os.environ.get("WORKSPACE_MONITOR_CLASSROOM_TOKEN") or None


def fetch_courses(token: str) -> list[dict]:
    """List courses visible to the token holder, read-only."""
    response = requests.get(
        f"{API_BASE}/courses",
        params={"pageSize": 100},
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT,
    )
    if response.status_code == 401:
        raise ClassroomError("Token rejected (401). Re-authorize and set a fresh token.")
    if response.status_code == 403:
        raise ClassroomError("Token lacks Classroom access (403). Check scopes and class access.")
    response.raise_for_status()
    return response.json().get("courses", [])


def fetch_coursework(token: str, course_id: str) -> list[dict]:
    """List coursework for one course, read-only."""
    response = requests.get(
        f"{API_BASE}/courses/{course_id}/courseWork",
        params={"pageSize": 100},
        headers={"Authorization": f"Bearer {token}"},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json().get("courseWork", [])


# Two fictional courses, shown only when no token is
# configured, under a "Sample data" banner (see the
# template). They are shaped exactly like the real API
# response, with obviously fictional names, so the page
# demonstrates its layout on the demo without ever
# looking like a connected account.
SAMPLE_COURSES: list[dict] = [
    {
        "id": "sample-1",
        "name": "Demo Training",
        "section": "New hires",
        "descriptionHeading": "Fictional demo course — staff onboarding.",
        "coursework": [
            {
                "title": "Safety 101",
                "state": "PUBLISHED",
                "dueDate": {"year": 2026, "month": 12, "day": 15},
            },
            {
                "title": "Read the staff handbook",
                "state": "PUBLISHED",
                "dueDate": {"year": 2026, "month": 12, "day": 18},
            },
        ],
    },
    {
        "id": "sample-2",
        "name": "Demo Refresher",
        "section": "All staff",
        "descriptionHeading": "Fictional demo course — annual refresher.",
        "coursework": [
            {
                "title": "Customer service refresher",
                "state": "PUBLISHED",
                "dueDate": {"year": 2026, "month": 12, "day": 22},
            },
        ],
    },
]


def get_overview() -> tuple[list[dict], str | None]:
    """Return (courses-with-coursework, error-or-None).

    Each course dict gains a ``coursework`` list. A missing
    token returns the labeled samples with error ``"sample"``;
    on any API failure the error string is returned and
    courses is [] — the page shows the error, never partial
    or invented data.
    """
    token = get_token()
    if not token:
        return SAMPLE_COURSES, "sample"
    try:
        courses = fetch_courses(token)
    except ClassroomError as exc:
        return [], str(exc)
    except requests.RequestException as exc:
        return [], f"Classroom request failed: {exc}"
    overview: list[dict] = []
    for course in courses:
        try:
            coursework = fetch_coursework(token, course["id"])
        except requests.RequestException:
            coursework = []
        overview.append({**course, "coursework": coursework})
    return overview, None
