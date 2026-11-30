"""Schedule: server-rendered views, read-only.

v2's Streamlit calendar used a JavaScript calendar widget; here
every view is rendered server-side, which is what makes the
static freeze work (the tables are in the HTML, not built by a
client-side widget). There is still no create/edit/delete:
events come from the seed data or direct database edits.
Standard users always see only their own events, even if they
pass another user's email in the filter.

Views (``?view=``): ``week`` (default, one row per day),
``month`` (a real calendar grid for the anchor's month),
``list`` (a flat chronological table for 30 days from the
anchor). The anchor is the ``week_start`` date (Monday of
the current week by default); prev/next step by the view's
span, and the view switcher and prev/next links preserve
the user filter. The filters auto-apply: a chip toggle or
a date change refreshes just the content card in the
browser (a fetch of the same page, swapping the content
region), with no full-page reload; with JavaScript off,
the noscript Apply button submits the form the old way.
"""

from __future__ import annotations

import calendar as calendar_module
import urllib.parse
from datetime import date, datetime, timedelta, timezone

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for

from workspace_monitor.auth import is_privileged
from workspace_monitor.database import get_db_connection
from workspace_monitor.helpers import get_current_user, login_required
from workspace_monitor.user_colors import build_user_colors

bp = Blueprint("schedule", __name__)

VIEWS = ("week", "month", "list")

VIEW_LABELS = {
    "week": "Week",
    "month": "Month",
    "list": "List",
}

# Bootstrap badge per event type, shared by the month grid,
# the day rows and the legend.
EVENT_TYPE_BADGES = {
    "Work": "bg-primary",
    "Meeting": "bg-success",
    "On-Call": "bg-warning text-dark",
    "Out of Office": "bg-secondary",
}


def _parse_date(value: str | None, default: date) -> date:
    if not value:
        return default
    try:
        return date.fromisoformat(value)
    except ValueError:
        pass
    # A month picker's "YYYY-MM" value means the 1st of
    # that month; the month view's title input submits it.
    try:
        return date.fromisoformat(value + "-01")
    except ValueError:
        return default


def _month_bounds(anchor: date) -> tuple[date, date]:
    first = anchor.replace(day=1)
    last_day = calendar_module.monthrange(anchor.year, anchor.month)[1]
    return first, anchor.replace(day=last_day)


def _step_month(anchor: date, months: int) -> date:
    month = anchor.month - 1 + months
    return anchor.replace(year=anchor.year + month // 12, month=month % 12 + 1, day=1)


def _view_range(view: str, anchor: date):
    """The displayed range and the prev/next step for a view.

    Returns (range_start, range_end, prev_anchor,
    next_anchor). The prev/next buttons carry no view word
    ("‹ Previous" / "Next ›") — the active pill already says
    which view you are in, and a fixed label keeps the
    buttons one width in every view.
    """
    if view == "month":
        month_start, month_end = _month_bounds(anchor)
        # The grid runs Monday to Sunday, so it may include days
        # from the neighbouring months; query the whole grid span
        # so those cells show their events too.
        return (
            month_start - timedelta(days=month_start.weekday()),
            month_end + timedelta(days=6 - month_end.weekday()),
            _step_month(anchor, -1),
            _step_month(anchor, 1),
        )
    if view == "list":
        return (
            anchor,
            anchor + timedelta(days=29),
            anchor - timedelta(days=30),
            anchor + timedelta(days=30),
        )
    return (
        anchor,
        anchor + timedelta(days=6),
        anchor - timedelta(days=7),
        anchor + timedelta(days=7),
    )


def _fetch_events(conn, user, range_start, range_end, selected_users, start_filter, end_filter):
    """The events in a range, with display name and colour.

    Shared by the page and the .ics export, so the export is
    exactly what the page shows. Standard users always see only
    their own events, even if they pass another user's email.
    """
    conditions: list[str] = []
    params: list = []
    if is_privileged(user["role"]):
        if selected_users:
            placeholders = ",".join(["?"] * len(selected_users))
            conditions.append(f"s.user_email IN ({placeholders})")
            params.extend(selected_users)
    else:
        conditions.append("s.user_email = ?")
        params.append(user["email"])
    # Every view constrains to its displayed range; explicit
    # start/end filters narrow it further.
    conditions.append("s.start_time >= ?")
    params.append(f"{range_start.isoformat()} 00:00:00")
    conditions.append("s.end_time <= ?")
    params.append(f"{range_end.isoformat()} 23:59:59")
    if start_filter:
        conditions.append("s.start_time >= ?")
        params.append(f"{start_filter} 00:00:00")
    if end_filter:
        conditions.append("s.end_time <= ?")
        params.append(f"{end_filter} 23:59:59")
    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    rows = conn.execute(
        "SELECT s.*, u.full_name FROM schedule s"
        f" LEFT JOIN users u ON u.email = s.user_email {where}"
        " ORDER BY s.start_time ASC LIMIT 500",
        params,
    ).fetchall()
    # Colours come from the full roster order, so a user's
    # schedule colour matches their attendance map pin; a stored
    # users.color overrides the palette for that user only.
    # The roster list itself is never rendered for Standard
    # users — only their own events' colours are.
    roster = conn.execute("SELECT email, color FROM users").fetchall()
    user_colors = build_user_colors([row[0] for row in roster], {row[0]: row[1] for row in roster})
    events = [dict(r) for r in rows]
    for event in events:
        # The name is the event's identity: full name, bold, with
        # the user's colour dot. The email wrapped mid-word in the
        # narrow day-cards and said nothing at a glance.
        event["display_name"] = event.get("full_name") or event["user_email"]
        event["color"] = user_colors[event["user_email"]]
    return events, user_colors


@bp.route("/schedule")
@login_required
def schedule():
    user = get_current_user()
    today = date.today()
    view = request.args.get("view") or "week"
    if view not in VIEWS:
        view = "week"
    # Anchor: Monday of the current week, unless overridden.
    anchor = _parse_date(request.args.get("week_start"), today - timedelta(days=today.weekday()))
    selected_users = request.args.getlist("user_emails")
    start_filter = request.args.get("start")
    end_filter = request.args.get("end")
    range_start, range_end, prev_anchor, next_anchor = _view_range(view, anchor)

    conn = get_db_connection()
    try:
        events, user_colors = _fetch_events(
            conn, user, range_start, range_end, selected_users, start_filter, end_filter
        )
        all_users = (
            conn.execute("SELECT email, full_name FROM users ORDER BY full_name").fetchall()
            if is_privileged(user["role"])
            else []
        )
    finally:
        conn.close()

    by_day: dict[str, list[dict]] = {}
    for event in events:
        by_day.setdefault(event["start_time"][:10], []).append(event)

    month_start = month_end = None
    if view == "month":
        month_start, month_end = _month_bounds(anchor)

    def day_row(day: date) -> dict:
        row = {"date": day, "events": by_day.get(day.isoformat(), [])}
        if month_start is not None:
            row["in_month"] = month_start <= day <= month_end
        return row

    days = [
        day_row(range_start + timedelta(days=offset))
        for offset in range((range_end - range_start).days + 1)
    ]
    # Week view is one seven-day table; the month grid is rows
    # of seven day cells starting on a Monday.
    weeks = [days[offset : offset + 7] for offset in range(0, len(days), 7)]
    month_label = month_start.strftime("%B %Y") if month_start else None

    def _url(view_name: str, anchor_date: date) -> str:
        query = {"view": view_name, "week_start": anchor_date.isoformat()}
        if selected_users:
            query["user_emails"] = selected_users
        return url_for("schedule.schedule") + "?" + urllib.parse.urlencode(query, doseq=True)

    # Clear drops the user filter (and only the user filter).
    clear_url = (
        url_for("schedule.schedule")
        + "?"
        + urllib.parse.urlencode({"view": view, "week_start": anchor.isoformat()})
    )
    # Export mirrors the page exactly: same view, anchor, users,
    # and start/end narrowing.
    export_url = (
        url_for("schedule.export_ics")
        + "?"
        + urllib.parse.urlencode(request.args.to_dict(flat=False), doseq=True)
    )

    return render_template(
        "schedule.html",
        user=user,
        view=view,
        views=VIEWS,
        view_labels=VIEW_LABELS,
        view_urls={name: _url(name, anchor) for name in VIEWS},
        prev_url=_url(view, prev_anchor),
        next_url=_url(view, next_anchor),
        clear_url=clear_url,
        export_url=export_url,
        anchor=anchor,
        range_start=range_start,
        range_end=range_end,
        days=days,
        weeks=weeks,
        events=events,
        month_label=month_label,
        today_iso=today.isoformat(),
        badges=EVENT_TYPE_BADGES,
        all_users=[dict(u) for u in all_users],
        selected_users=selected_users,
        user_colors=user_colors,
        # The editor (add/edit/delete) is Admin/Supervisor
        # only; Standard users get the read-only page.
        can_edit=is_privileged(user["role"]),
    )


def _redirect_back():
    """Back to the schedule page at the view/anchor the
    editor form carried, so a save lands where you were."""
    view = request.form.get("view") or "week"
    if view not in VIEWS:
        view = "week"
    today = date.today()
    anchor = _parse_date(request.form.get("week_start"), today - timedelta(days=today.weekday()))
    return redirect(url_for("schedule.schedule", view=view, week_start=anchor.isoformat()))


def _validate_event_form(form, conn):
    """The editor's fields, cleaned — or (None, an error
    message). Events are same-day: one date plus start/end
    times, like the seed's shifts."""
    user_email = (form.get("user_email") or "").strip()
    title = (form.get("event_title") or "").strip()
    event_type = (form.get("event_type") or "").strip()
    day = (form.get("date") or "").strip()
    start = (form.get("start_time") or "").strip()
    end = (form.get("end_time") or "").strip()
    if (
        not user_email
        or not conn.execute("SELECT 1 FROM users WHERE email = ?", (user_email,)).fetchone()
    ):
        return None, "Choose a person for the event."
    if not title:
        return None, "The event needs a title."
    if event_type not in EVENT_TYPE_BADGES:
        return None, "Choose a valid event type."
    try:
        day_parsed = date.fromisoformat(day)
        start_time = datetime.strptime(start, "%H:%M").time()
        end_time = datetime.strptime(end, "%H:%M").time()
    except ValueError:
        return None, "Check the date and times."
    start_dt = datetime.combine(day_parsed, start_time)
    end_dt = datetime.combine(day_parsed, end_time)
    if end_dt <= start_dt:
        return None, "The end time must be after the start time."
    return (
        {
            "user_email": user_email,
            "event_title": title,
            "event_type": event_type,
            "start_time": start_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "end_time": end_dt.strftime("%Y-%m-%d %H:%M:%S"),
        },
        None,
    )


def _require_can_edit():
    if not is_privileged(get_current_user()["role"]):
        abort(403, "Admin or Supervisor only")


@bp.route("/schedule/events/new", methods=["POST"])
@login_required
def new_event():
    _require_can_edit()
    conn = get_db_connection()
    try:
        clean, error = _validate_event_form(request.form, conn)
        if error:
            flash(error, "error")
            return _redirect_back()
        conn.execute(
            "INSERT INTO schedule (user_email, event_title, start_time, end_time, event_type)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                clean["user_email"],
                clean["event_title"],
                clean["start_time"],
                clean["end_time"],
                clean["event_type"],
            ),
        )
        conn.commit()
    finally:
        conn.close()
    flash("Event added.", "success")
    return _redirect_back()


@bp.route("/schedule/events/<int:event_id>/edit", methods=["POST"])
@login_required
def edit_event(event_id: int):
    _require_can_edit()
    conn = get_db_connection()
    try:
        if not conn.execute("SELECT 1 FROM schedule WHERE id = ?", (event_id,)).fetchone():
            abort(404)
        clean, error = _validate_event_form(request.form, conn)
        if error:
            flash(error, "error")
            return _redirect_back()
        conn.execute(
            "UPDATE schedule SET user_email = ?, event_title = ?, start_time = ?,"
            " end_time = ?, event_type = ? WHERE id = ?",
            (
                clean["user_email"],
                clean["event_title"],
                clean["start_time"],
                clean["end_time"],
                clean["event_type"],
                event_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()
    flash("Event updated.", "success")
    return _redirect_back()


@bp.route("/schedule/events/<int:event_id>/delete", methods=["POST"])
@login_required
def delete_event(event_id: int):
    _require_can_edit()
    conn = get_db_connection()
    try:
        if not conn.execute("SELECT 1 FROM schedule WHERE id = ?", (event_id,)).fetchone():
            abort(404)
        conn.execute("DELETE FROM schedule WHERE id = ?", (event_id,))
        conn.commit()
    finally:
        conn.close()
    flash("Event deleted.", "success")
    return _redirect_back()


def _ics_time(value: str) -> str:
    """``2026-11-23 09:00:00`` to floating local ``20261123T090000``.

    The stored times are naive wall-clock times, so the export
    keeps them floating (no Z) rather than claiming a zone.
    """
    return value[:10].replace("-", "") + "T" + value[11:16].replace(":", "") + "00"


def _ics_text(value: str) -> str:
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> list[str]:
    """Fold one ICS line at 75 octets (continuation lines start
    with a space). All values here are short, but a long title
    must not produce an over-long line."""
    encoded = line.encode("utf-8")
    if len(encoded) <= 75:
        return [line]
    chunks: list[str] = []
    current = ""
    for char in line:
        if len((current + char).encode("utf-8")) > (75 if not chunks else 74):
            chunks.append(current)
            current = " " + char
        else:
            current += char
    chunks.append(current)
    return chunks


@bp.route("/schedule/export.ics")
@login_required
def export_ics():
    """The current schedule view as an .ics file, for sending to
    a user or importing into another calendar. Exactly what the
    page shows: same view, anchor, user filter, and narrowing."""
    user = get_current_user()
    today = date.today()
    view = request.args.get("view") or "week"
    if view not in VIEWS:
        view = "week"
    anchor = _parse_date(request.args.get("week_start"), today - timedelta(days=today.weekday()))
    range_start, range_end, _, _ = _view_range(view, anchor)
    conn = get_db_connection()
    try:
        events, _user_colors = _fetch_events(
            conn,
            user,
            range_start,
            range_end,
            request.args.getlist("user_emails"),
            request.args.get("start"),
            request.args.get("end"),
        )
    finally:
        conn.close()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//workspace-monitor//Schedule//EN",
        "CALSCALE:GREGORIAN",
    ]
    for event in events:
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{event['id']}@workspace-monitor",
                f"DTSTAMP:{stamp}",
                f"DTSTART:{_ics_time(event['start_time'])}",
                f"DTEND:{_ics_time(event['end_time'])}",
                f"SUMMARY:{_ics_text(event['event_title'])}",
                "DESCRIPTION:"
                + _ics_text(
                    f"{event['event_type']} — {event['display_name']}" f" ({event['user_email']})"
                ),
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    body = "\r\n".join(line for raw in lines for line in _fold(raw)) + "\r\n"
    return Response(
        body,
        mimetype="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="workspace-schedule.ics"'},
    )
