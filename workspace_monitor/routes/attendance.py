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
that grows the offset. When sorted by time the rows are
grouped under one header per day (weekday, date, and the
day's total under the current filters); user/location sorts
stay flat. Map pins are colour-coded per user:
each roster email gets one palette colour by roster order,
so the same user always gets the same pin, table dot and
legend entry.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timezone

import requests
from flask import (
    Blueprint,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from workspace_monitor.auth import is_privileged
from workspace_monitor.database import get_db_connection
from workspace_monitor.helpers import get_current_user, login_required
from workspace_monitor.services import get_coordinates
from workspace_monitor.user_colors import build_user_colors

bp = Blueprint("attendance", __name__)

PAGE_SIZES = (10, 20, 50, 100)
DEFAULT_PAGE_SIZE = 20
MAX_MARKERS = 200

# build_user_colors is imported from user_colors (shared with
# the schedule page, so one user keeps one colour everywhere),
# not defined here.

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


def _day_label(day: str) -> str:
    """'2026-11-30' -> 'Monday, November 30, 2026'.

    Built from the parsed date (day as an int, so no
    zero-padded '05'), never from a format string the
    seed or the clock could shift."""
    d = date.fromisoformat(day)
    return f"{d.strftime('%A')}, {d.strftime('%B')} {d.day}, {d.year}"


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
        # Day totals for the section headers, only when the
        # sort is chronological: one grouped query with the
        # same WHERE as the page, so a header's count is the
        # day's total under the current filters — not just the
        # rows on this page. A day split across pages gets
        # its header again on the next page, with the same
        # total. Sorted by user or location the same day
        # recurs under different people, so those sorts stay
        # flat (groups stays None and the template renders
        # the plain table).
        day_counts: dict[str, int] = {}
        if sort in ("newest", "oldest"):
            day_counts = {
                row[0]: row[1]
                for row in conn.execute(
                    f"SELECT substr(a.clock_in_time, 1, 10), COUNT(*) FROM attendance a{join}{where}"
                    " GROUP BY substr(a.clock_in_time, 1, 10)",
                    params,
                ).fetchall()
            }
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
        # colour is stable across filters and page loads; a stored
        # users.color overrides the palette for that user only.
        # The list itself is never shown to Standard users — their
        # legend and markers only ever contain their own rows.
        roster = conn.execute("SELECT email, color FROM users").fetchall()
        roster_emails = [row[0] for row in roster]
        color_overrides = {row[0]: row[1] for row in roster}
        open_shift = conn.execute(
            "SELECT id FROM attendance WHERE user_email = ? AND clock_out_time IS NULL",
            (user["email"],),
        ).fetchone()
        # Known locations for the clock-in dropdown: the most
        # recent coordinates for each name people have clocked
        # in at. Standard users see only their own rows'
        # locations, same as the records list — a location name
        # is a workplace, but the scoping rule stays uniform.
        loc_conditions = [
            "location_name != ''",
            "latitude IS NOT NULL",
            "longitude IS NOT NULL",
        ]
        loc_params: list = []
        if not privileged:
            loc_conditions.append("user_email = ?")
            loc_params.append(user["email"])
        loc_rows = conn.execute(
            "SELECT location_name, latitude, longitude FROM attendance WHERE "
            + " AND ".join(loc_conditions)
            + " ORDER BY clock_in_time DESC",
            loc_params,
        ).fetchall()
        seen: dict[str, dict] = {}
        for r in loc_rows:
            seen.setdefault(
                r["location_name"],
                {
                    "name": r["location_name"],
                    "latitude": r["latitude"],
                    "longitude": r["longitude"],
                },
            )
        known_locations = list(seen.values())
    finally:
        conn.close()

    user_colors = build_user_colors(roster_emails, color_overrides)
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

    # Group this page's rows by clock-in day, in page order
    # (newest or oldest). A day present on the page gets one
    # header; a day with no rows on the page gets none.
    groups = None
    if day_counts:
        groups = []
        for r in rows:
            day = r["clock_in_time"][:10]
            if not groups or groups[-1]["day"] != day:
                groups.append(
                    {
                        "day": day,
                        "label": _day_label(day),
                        "count": day_counts.get(day, 0),
                        "rows": [],
                    }
                )
            groups[-1]["rows"].append(dict(r))

    return render_template(
        "attendance.html",
        user=user,
        rows=[dict(r) for r in rows],
        groups=groups,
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
        known_locations=known_locations,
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


@bp.route("/attendance/geocode")
@login_required
def geocode():
    """Look up one address (Nominatim, same service as the
    Distance page) for the clock-in address search. Returns
    JSON; the page fills lat/lng from it and takes the
    location name from the typed query — the typed address
    is a better location name than Nominatim's long display
    name."""
    query = (request.args.get("q") or "").strip()
    if not query:
        return jsonify({"error": "Type an address to search."}), 400
    try:
        coords = get_coordinates(query, current_app.config["WM_TIMEOUT"])
    except requests.RequestException:
        return (
            jsonify({"error": "Address lookup failed — check your connection and try again."}),
            502,
        )
    if coords is None:
        return jsonify({"error": "No match for that address."}), 404
    return jsonify({"latitude": coords[0], "longitude": coords[1]})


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
