"""Schedule: server-rendered views, read-only.

v2's Streamlit calendar used a JavaScript calendar widget; here
every view is rendered server-side, which is what makes the
static freeze work (the tables are in the HTML, not built by a
client-side widget). There is still no create/edit/delete:
events come from the seed data or direct database edits.
Standard users always see only their own events, even if they
pass another user's email in the filter.

Views (``?view=``): ``week`` (default, one row per day),
``fortnight`` (two week tables), ``month`` (a real calendar
grid for the anchor's month), ``list`` (a flat chronological
table for 30 days from the anchor). The anchor is the
``week_start`` date (Monday of the current week by default);
prev/next step by the view's span, and the view switcher and
prev/next links preserve the user filter.
"""

from __future__ import annotations

import calendar as calendar_module
import urllib.parse
from datetime import date, timedelta

from flask import Blueprint, render_template, request, url_for

from workspace_monitor.auth import is_privileged
from workspace_monitor.database import get_db_connection
from workspace_monitor.helpers import get_current_user, login_required
from workspace_monitor.user_colors import build_user_colors

bp = Blueprint("schedule", __name__)

VIEWS = ("week", "fortnight", "month", "list")

VIEW_LABELS = {
    "week": "Week",
    "fortnight": "2 weeks",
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
        return default


def _month_bounds(anchor: date) -> tuple[date, date]:
    first = anchor.replace(day=1)
    last_day = calendar_module.monthrange(anchor.year, anchor.month)[1]
    return first, anchor.replace(day=last_day)


def _step_month(anchor: date, months: int) -> date:
    month = anchor.month - 1 + months
    return anchor.replace(year=anchor.year + month // 12, month=month % 12 + 1, day=1)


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

    if view == "fortnight":
        range_start, range_end = anchor, anchor + timedelta(days=13)
        prev_anchor, next_anchor = anchor - timedelta(days=14), anchor + timedelta(days=14)
        prev_label, next_label = "Previous 2 weeks", "Next 2 weeks"
    elif view == "month":
        month_start, month_end = _month_bounds(anchor)
        # The grid runs Monday to Sunday, so it may include days
        # from the neighbouring months; query the whole grid span
        # so those cells show their events too.
        range_start = month_start - timedelta(days=month_start.weekday())
        range_end = month_end + timedelta(days=6 - month_end.weekday())
        prev_anchor, next_anchor = _step_month(anchor, -1), _step_month(anchor, 1)
        prev_label, next_label = "Previous month", "Next month"
    elif view == "list":
        range_start, range_end = anchor, anchor + timedelta(days=29)
        prev_anchor, next_anchor = anchor - timedelta(days=30), anchor + timedelta(days=30)
        prev_label, next_label = "Previous 30 days", "Next 30 days"
    else:
        range_start, range_end = anchor, anchor + timedelta(days=6)
        prev_anchor, next_anchor = anchor - timedelta(days=7), anchor + timedelta(days=7)
        prev_label, next_label = "Previous week", "Next week"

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
    conn = get_db_connection()
    try:
        rows = conn.execute(
            "SELECT s.*, u.full_name FROM schedule s"
            f" LEFT JOIN users u ON u.email = s.user_email {where}"
            " ORDER BY s.start_time ASC LIMIT 500",
            params,
        ).fetchall()
        all_users = (
            conn.execute("SELECT email, full_name FROM users ORDER BY full_name").fetchall()
            if is_privileged(user["role"])
            else []
        )
        # Colours come from the full roster order, so a user's
        # schedule colour matches their attendance map pin.
        # The roster list itself is never rendered for Standard
        # users — only their own events' colours are.
        roster_emails = [row[0] for row in conn.execute("SELECT email FROM users").fetchall()]
    finally:
        conn.close()

    user_colors = build_user_colors(roster_emails)
    events = [dict(r) for r in rows]
    for event in events:
        # The name is the event's identity: full name, bold, with
        # the user's colour dot. The email wrapped mid-word in the
        # narrow day-cards and said nothing at a glance.
        event["display_name"] = event.get("full_name") or event["user_email"]
        event["color"] = user_colors[event["user_email"]]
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
    # Fortnight renders as two week tables; the month grid as
    # rows of seven day cells starting on a Monday.
    weeks = [days[offset : offset + 7] for offset in range(0, len(days), 7)]
    month_label = month_start.strftime("%B %Y") if month_start else None

    def _url(view_name: str, anchor_date: date) -> str:
        query = {"view": view_name, "week_start": anchor_date.isoformat()}
        if selected_users:
            query["user_emails"] = selected_users
        return url_for("schedule.schedule") + "?" + urllib.parse.urlencode(query, doseq=True)

    return render_template(
        "schedule.html",
        user=user,
        view=view,
        views=VIEWS,
        view_labels=VIEW_LABELS,
        view_urls={name: _url(name, anchor) for name in VIEWS},
        prev_url=_url(view, prev_anchor),
        next_url=_url(view, next_anchor),
        prev_label=prev_label,
        next_label=next_label,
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
    )
