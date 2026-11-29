"""Attendance: clock in/out and history with a Leaflet map.

Clock-in is atomic: a pre-check gives a friendly error, and
the partial unique index on open shifts (see database schema)
makes concurrent clock-ins fail closed. Timestamps are UTC.
Clock-out accepts latitude/longitude/location for form
compatibility but does not store them — clock-out location is
not recorded in the current schema, so do not treat clock-out
payloads as location evidence.

Records view: search (email / full name / location), user and
open/closed filters (privileged only for the user filter —
Standard users always see only their own rows), sort, and a
page size of 10/20/50/100 with a server-side "load more"
that grows the offset. Map pins are colour-coded per user:
each roster email gets one palette colour by roster order,
so the same user always gets the same pin, table dot and
legend entry.
"""

from __future__ import annotations

import colorsys
import sqlite3
from datetime import datetime, timezone

from flask import Blueprint, flash, redirect, render_template, request, url_for

from workspace_monitor.auth import is_privileged
from workspace_monitor.database import get_db_connection
from workspace_monitor.helpers import get_current_user, login_required

bp = Blueprint("attendance", __name__)

PAGE_SIZES = (10, 20, 50, 100)
DEFAULT_PAGE_SIZE = 20
MAX_MARKERS = 200


# Twenty saturated colours, hues spaced by the golden angle so
# neighbours are as distinct as possible, all dark enough to
# read on the light map tiles in both themes. Users are coloured
# by roster order (not by hash: a 10-colour hash palette gave
# three demo users the same teal), so every user on the page
# has their own pin, table dot and legend entry; colours only
# repeat once the roster outgrows the palette.
def _palette(count: int = 20) -> tuple[str, ...]:
    return tuple(
        "#%02x%02x%02x"
        % tuple(
            round(c * 255) for c in colorsys.hls_to_rgb((i * 0.618033988749895) % 1.0, 0.42, 0.72)
        )
        for i in range(count)
    )


PALETTE = _palette()


def build_user_colors(emails) -> dict[str, str]:
    """One palette colour per user, by sorted roster order."""
    ordered = sorted(set(emails))
    return {email: PALETTE[i % len(PALETTE)] for i, email in enumerate(ordered)}


SORTS = {
    "newest": "a.clock_in_time DESC",
    "oldest": "a.clock_in_time ASC",
    "user": "a.user_email ASC, a.clock_in_time DESC",
    "location": "a.location_name ASC, a.clock_in_time DESC",
}


def _page_size(value: str | None) -> int:
    try:
        size = int(value or DEFAULT_PAGE_SIZE)
    except ValueError:
        return DEFAULT_PAGE_SIZE
    return size if size in PAGE_SIZES else DEFAULT_PAGE_SIZE


def _offset(value: str | None) -> int:
    try:
        return max(0, int(value or 0))
    except ValueError:
        return 0


@bp.route("/attendance")
@login_required
def attendance():
    user = get_current_user()
    privileged = is_privileged(user["role"])
    q = (request.args.get("q") or "").strip()
    status = request.args.get("status") or "all"
    if status not in ("all", "open", "closed"):
        status = "all"
    sort = request.args.get("sort") or "newest"
    if sort not in SORTS:
        sort = "newest"
    per_page = _page_size(request.args.get("per_page"))
    offset = _offset(request.args.get("offset"))

    # Privileged users may filter to one user; Standard users
    # always see only their own rows, whatever they ask for.
    user_filter = request.args.get("user_email") or None if privileged else user["email"]

    conditions = []
    params: list = []
    if privileged and user_filter:
        conditions.append("a.user_email = ?")
        params.append(user_filter)
    elif not privileged:
        conditions.append("a.user_email = ?")
        params.append(user["email"])
    if q:
        like = f"%{q}%"
        conditions.append("(a.user_email LIKE ? OR a.location_name LIKE ? OR u.full_name LIKE ?)")
        params.extend([like, like, like])
    if status == "open":
        conditions.append("a.clock_out_time IS NULL")
    elif status == "closed":
        conditions.append("a.clock_out_time IS NOT NULL")
    where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
    join = " LEFT JOIN users u ON u.email = a.user_email"

    conn = get_db_connection()
    try:
        total = conn.execute(f"SELECT COUNT(*) FROM attendance a{join}{where}", params).fetchone()[
            0
        ]
        rows = conn.execute(
            f"SELECT a.* FROM attendance a{join}{where}"
            f" ORDER BY {SORTS[sort]} LIMIT ? OFFSET ?",
            (*params, per_page, offset),
        ).fetchall()
        marker_rows = conn.execute(
            f"SELECT a.*, u.full_name FROM attendance a{join}{where}"
            " AND a.latitude IS NOT NULL AND a.longitude IS NOT NULL"
            f" ORDER BY a.clock_in_time DESC LIMIT ?",
            (*params, MAX_MARKERS),
        ).fetchall()
        users = (
            conn.execute("SELECT email, full_name FROM users ORDER BY full_name").fetchall()
            if privileged
            else []
        )
        # Colours come from the full roster order, so a user's pin
        # colour is stable across filters and page loads. The list
        # itself is never shown to Standard users — their legend
        # and markers only ever contain their own rows.
        roster_emails = [row[0] for row in conn.execute("SELECT email FROM users").fetchall()]
        open_shift = conn.execute(
            "SELECT id FROM attendance WHERE user_email = ? AND clock_out_time IS NULL",
            (user["email"],),
        ).fetchone()
    finally:
        conn.close()

    user_colors = build_user_colors(roster_emails)
    markers = []
    legend: dict[str, dict] = {}
    for r in marker_rows:
        email = r["user_email"]
        color = user_colors[email]
        markers.append(
            {
                "lat": r["latitude"],
                "lon": r["longitude"],
                "name": r["location_name"],
                "email": email,
                "time": r["clock_in_time"],
                "color": color,
            }
        )
        legend.setdefault(
            email,
            {"email": email, "name": r["full_name"] or email, "color": color},
        )

    query = {
        k: v
        for k, v in {
            "q": q or None,
            "user_email": user_filter if privileged else None,
            "status": status if status != "all" else None,
            "sort": sort if sort != "newest" else None,
            "per_page": per_page if per_page != DEFAULT_PAGE_SIZE else None,
        }.items()
        if v is not None
    }
    load_more_url = None
    if offset + len(rows) < total:
        load_more_url = url_for(
            "attendance.attendance",
            **query,
            offset=offset + per_page,
        )

    return render_template(
        "attendance.html",
        user=user,
        rows=[dict(r) for r in rows],
        users=[dict(u) for u in users],
        markers=markers,
        legend=sorted(legend.values(), key=lambda item: item["name"].lower()),
        user_colors=user_colors,
        open_shift=bool(open_shift),
        total=total,
        shown=len(rows),
        offset=offset,
        per_page=per_page,
        page_sizes=PAGE_SIZES,
        q=q,
        user_filter=user_filter if privileged else None,
        status=status,
        sort=sort,
        load_more_url=load_more_url,
    )


@bp.route("/attendance/clock-in", methods=["POST"])
@login_required
def clock_in():
    user = get_current_user()
    try:
        latitude = float(request.form["latitude"])
        longitude = float(request.form["longitude"])
    except (KeyError, ValueError):
        flash("Latitude and longitude are required to clock in.", "error")
        return redirect(url_for("attendance.attendance"))
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        flash("Latitude/longitude out of range.", "error")
        return redirect(url_for("attendance.attendance"))
    location_name = request.form.get("location_name", "Unknown") or "Unknown"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db_connection()
    try:
        existing = conn.execute(
            "SELECT id FROM attendance WHERE user_email = ? AND clock_out_time IS NULL",
            (user["email"],),
        ).fetchone()
        if existing:
            flash("You are already clocked in.", "error")
            return redirect(url_for("attendance.attendance"))
        try:
            conn.execute(
                "INSERT INTO attendance (user_email, clock_in_time, latitude, longitude, location_name)"
                " VALUES (?, ?, ?, ?, ?)",
                (user["email"], now, latitude, longitude, location_name),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            # Lost a race with another clock-in for the same user.
            flash("You are already clocked in.", "error")
    finally:
        conn.close()
    flash(f"Clocked in at {now} UTC.", "success")
    return redirect(url_for("attendance.attendance"))


@bp.route("/attendance/clock-out", methods=["POST"])
@login_required
def clock_out():
    user = get_current_user()
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db_connection()
    try:
        row = conn.execute(
            "SELECT id FROM attendance WHERE user_email = ? AND clock_out_time IS NULL"
            " ORDER BY clock_in_time DESC LIMIT 1",
            (user["email"],),
        ).fetchone()
        if not row:
            flash("No active clock-in found.", "error")
            return redirect(url_for("attendance.attendance"))
        conn.execute("UPDATE attendance SET clock_out_time = ? WHERE id = ?", (now, row["id"]))
        conn.commit()
    finally:
        conn.close()
    flash(f"Clocked out at {now} UTC.", "success")
    return redirect(url_for("attendance.attendance"))
