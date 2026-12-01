"""Shared request helpers: current user, visibility, CSRF, pagination.

Every request re-checks the session's user against the database,
so a suspension or role change takes effect without waiting for
a session to expire — the same rule the v2 JWT build enforced
by re-reading the user on every request.
"""

from __future__ import annotations

import secrets
from datetime import datetime
from functools import wraps
from zoneinfo import ZoneInfo

from flask import abort, flash, g, redirect, request, session, url_for

from workspace_monitor.auth import Role, is_privileged
from workspace_monitor.database import get_db_connection

# The workspace is in Virginia; last-login times are shown in
# local time there. The stored value is an aware UTC ISO string
# (see auth.login); a naive value is read as UTC, and anything
# unparsable is returned as-is rather than breaking the page.
LOCAL_TZ = ZoneInfo("America/New_York")


def format_last_login(value: str | None) -> str:
    """'2026-11-30T14:22:10+00:00' -> 'Nov 30, 2026, 9:22 AM EST'.

    None / empty means the user has never signed in.
    """
    if not value:
        return "Never"
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return value
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=ZoneInfo("UTC"))
    local = moment.astimezone(LOCAL_TZ)
    hour = local.hour % 12 or 12
    ampm = "AM" if local.hour < 12 else "PM"
    # NB: {local:%M:02d} does NOT work — everything after the
    # colon is the strftime spec, so ":02d" would print literally.
    return f"{local:%b} {local.day}, {local:%Y}, {hour}:{local.minute:02d} {ampm} {local:%Z}"


def get_current_user() -> dict | None:
    """Resolve the session to a user row, or None if not logged in.

    The cache is keyed by the session email, not just by
    "already looked up": login sets the session email mid-request
    (after an initial anonymous lookup), and the after-request
    hook must see the new user, not the cached anonymous None.
    That stale-cache bug cleared the session on every login.

    View-as: an Admin may preview the app as a lower role
    (POST /view-as stores the choice in the session). The
    override applies here, in the one place every route reads
    the role from, so all visibility rules, nav gating, and
    admin_required follow it with no per-route changes. Only a
    downgrade is ever applied — the real role stays Admin, the
    email never changes, so a previewing Admin sees their own
    rows under Standard rules, never another user's data and
    never more than their real role allows. Non-admins cannot
    set the session value (the route refuses them), and even a
    forged value is ignored here unless the real role is Admin.
    The cache key includes the view-as value so a change
    mid-request cannot serve a stale role.
    """
    email = session.get("user_email")
    view_as = session.get("view_as_role")
    cache_key = (email, view_as)
    if g.get("_current_user_loaded") and g.get("_current_user_key") == cache_key:
        return g.get("_current_user")
    g._current_user_loaded = True
    g._current_user_key = cache_key
    if not email:
        g._current_user = None
        return None
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT email, full_name, department, title, role, is_suspended FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    finally:
        conn.close()
    if row is None or row["is_suspended"]:
        session.clear()
        g._current_user = None
        return None
    user = dict(row)
    real_role = Role.normalize(user["role"])
    user["real_role"] = real_role
    user["view_as"] = False
    if real_role == Role.ADMIN and view_as:
        # Unknown values are ignored, not coerced: normalize()
        # falls back to Standard for anything unrecognised.
        known = {role.value.lower(): role for role in Role}
        preview = known.get(str(view_as).lower())
        if preview is not None and preview != real_role:
            user["role"] = preview
            user["view_as"] = True
        else:
            user["role"] = real_role
    else:
        user["role"] = real_role
    g._current_user = user
    return user


def safe_next(value: str | None, default: str) -> str:
    """Redirect target for ?next=: the caller's own path only.

    Absolute URLs and protocol-relative (//evil) values fall
    back to default — otherwise a crafted login link could
    bounce a user off-site after login (open redirect).
    Query strings on a same-site path are kept.
    """
    if value and value.startswith("/") and not value.startswith("//"):
        return value
    return default


def login_required(view):
    """Redirect to login when there is no current user.

    The redirect carries ?next= so a successful login lands
    on the page that was asked for, and flashes why — an
    unauthenticated user hitting a role-gated page otherwise
    meets a bare login form with no explanation.
    """

    @wraps(view)
    def wrapped(*args, **kwargs):
        if get_current_user() is None:
            flash("Log in to view that page.", "info")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    """Admin only: Supervisors and Standard users get a 403.

    Used for user management and for pay-cycle hours on the HR
    page. Privileged (Admin/Supervisor) read access is separate
    — see is_privileged — and is not enough for these actions.
    """

    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if user is None:
            return redirect(url_for("auth.login", next=request.path))
        if user["role"] != Role.ADMIN:
            abort(403, "Admin only")
        return view(*args, **kwargs)

    return wrapped


def visible_email(user: dict, requested: str | None) -> str | None:
    """Email filter for a list view: privileged users may filter,
    Standard users always see only their own rows."""
    if is_privileged(user["role"]):
        return requested or None
    return user["email"]


def csrf_token() -> str:
    """Per-session CSRF token, created lazily."""
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_hex(32)
        session["csrf_token"] = token
    return token


def check_csrf() -> None:
    """Validate the CSRF token on POST; 400 on mismatch.

    Skipped in testing so the test client can post without
    first parsing a form — CSRF itself is covered by a
    dedicated test with testing disabled.
    """
    from flask import current_app

    if request.method != "POST" or current_app.config.get("TESTING"):
        return
    session_token = session.get("csrf_token", "")
    form_token = request.form.get("csrf_token", "")
    # An empty session token must not match an empty form token:
    # a first POST with no prior GET would otherwise pass.
    if not session_token or not secrets.compare_digest(form_token, session_token):
        abort(400, "Invalid CSRF token")


def pagination_args(default_limit: int = 100) -> tuple[int, int]:
    """Shared limit/offset parsing: limit clamped to 1..500."""
    try:
        limit = int(request.args.get("limit", default_limit))
    except ValueError:
        limit = default_limit
    try:
        offset = int(request.args.get("offset", 0))
    except ValueError:
        offset = 0
    return max(1, min(limit, 500)), max(0, offset)
