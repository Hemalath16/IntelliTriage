"""Schedule and availability helpers for IntelliTriage.

This module contains no clinical rules. It only interprets doctor-entered
availability and schedule records for operational routing.
"""

from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


ALLOWED_AVAILABILITY_STATUSES = {
    "AVAILABLE",
    "BUSY",
    "ON_BREAK",
    "LATE",
    "UNAVAILABLE",
    "ON_CALL",
}


def parse_timezone(name):
    if not isinstance(name, str) or not name.strip():
        name = "Asia/Kolkata"
    try:
        return ZoneInfo(name.strip())
    except ZoneInfoNotFoundError as exc:
        raise ValueError("Unknown schedule timezone") from exc


def schedule_is_active(schedule, now_utc=None):
    """Return whether a schedule covers the current local day/time.

    day_of_week follows Python weekday numbering: Monday=0 ... Sunday=6.
    Overnight shifts are supported.
    """
    if not isinstance(schedule, dict) or not schedule.get("is_active", True):
        return False

    now_utc = now_utc or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        raise ValueError("now_utc must be timezone-aware")

    tz = parse_timezone(schedule.get("timezone") or "Asia/Kolkata")
    local_now = now_utc.astimezone(tz)

    try:
        start = time.fromisoformat(str(schedule.get("start_time")))
        end = time.fromisoformat(str(schedule.get("end_time")))
        day = int(schedule.get("day_of_week"))
    except (TypeError, ValueError):
        return False

    if day < 0 or day > 6:
        return False

    current_time = local_now.timetz().replace(tzinfo=None)
    current_day = local_now.weekday()

    if start == end:
        return False

    if start < end:
        return current_day == day and start <= current_time < end

    # Overnight shift: the part after midnight belongs to the previous day.
    previous_day = (current_day - 1) % 7
    return (
        (current_day == day and current_time >= start)
        or (previous_day == day and current_time < end)
    )


def availability_label(record):
    if not isinstance(record, dict):
        return "STATUS_NOT_RECORDED"
    value = str(record.get("availability_status") or "").upper()
    return value if value in ALLOWED_AVAILABILITY_STATUSES else "STATUS_NOT_RECORDED"


def parse_expected_available_at(value):
    if value in (None, ""):
        return None
    if not isinstance(value, str):
        raise ValueError("expected_available_at must be an ISO 8601 timestamp")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except (ValueError, OverflowError) as exc:
        raise ValueError("expected_available_at must be a valid ISO 8601 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("expected_available_at must include a timezone")
    return parsed.astimezone(timezone.utc).isoformat()
