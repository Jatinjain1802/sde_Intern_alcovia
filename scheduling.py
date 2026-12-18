"""Move a booking only after validating the full proposed interval."""
import re
from datetime import datetime, timedelta

from actions import record
from core import ToolError, string, tool
from tools import overlaps_break, public_session, start_time


NOTICE = timedelta(hours=12)
MONTHLY_LIMIT = 3
TIMESTAMP = (r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}"
             r"(?::[0-9]{2}(?:[.][0-9]{1,6})?)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])$")


def interval(value, duration, zone):
    try:
        if not re.fullmatch(TIMESTAMP, value):
            raise ValueError
        start = datetime.fromisoformat(value).astimezone(zone)
        return start, start + timedelta(minutes=duration)
    except (ValueError, OverflowError):
        raise ToolError("Supply a valid date and time including Z or a UTC offset.") from None


def check_slot(state, session, start, end):
    # Half-open intervals allow a session to end exactly at the next start.
    if overlaps_break(start, end):
        raise ToolError("No sessions during winter break. Ask for another date.")
    for other in state.sessions.values():
        if other is session or other["status"] != "scheduled":
            continue
        if not any(session[k] == other[k] for k in ("student_id", "mentor_id")):
            continue
        other_start = start_time(other).astimezone(state.now.tzinfo)
        other_end = other_start + timedelta(minutes=other["duration_min"])
        if start < other_end and end > other_start:
            raise ToolError("That slot is unavailable. Ask for another time.")


@tool({"session_id": string("Confirmed session_id from list_sessions. Never infer a booking."),
       "new_datetime": string("Confirmed ISO time with offset, e.g. 2026-12-28T17:30:00+05:30.",
                              pattern=TIMESTAMP)}, required=["session_id", "new_datetime"])
def reschedule_session(ctx, args):
    """
    Move an active student's confirmed booking. Both starts need 12 hours' notice.
    Limit three moves per student per IST month. Avoid Dec 30 through Jan 3.
    Stop on forbidden. For an unavailable slot, ask before trying another time.
    """
    state = ctx.state
    session = state.sessions.get(args["session_id"])
    if not session or session["student_id"] not in ctx.visible:
        raise ToolError("Session unavailable to this caller. Use list_sessions.", "forbidden")
    sid = session["student_id"]
    if ctx.student(sid)["status"] != "active" or session["status"] != "scheduled":
        raise ToolError("Only scheduled sessions of active students can move.")
    start, end = interval(args["new_datetime"], session["duration_min"], state.now.tzinfo)
    original = start_time(session)
    if original == start:
        raise ToolError("Choose a different start time.")
    if min(original, start) < state.now + NOTICE:
        raise ToolError("Both starts must be at least 12 hours from now.")
    moves = sum(event["tool"] == "reschedule_session" and event["student_id"] == sid
                and event["timestamp"][:7] == state.now.isoformat()[:7] for event in state.actions)
    if moves >= MONTHLY_LIMIT:
        raise ToolError("Monthly reschedule limit reached.")
    check_slot(state, session, start, end)
    record(ctx, "reschedule_session", args, student_id=sid, previous_start=session["start"])
    session["start"] = args["new_datetime"]
    return {"session": public_session(session)}
