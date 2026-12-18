"""Student read tools. All student_id parameters are authorized in core.call."""
import re
from datetime import datetime, timedelta

from core import STUDENT, ToolError, string, tool


@tool({"name": string("Optional case-insensitive part of the student's name.")})
def list_students(ctx, args):
    """
    Find students in the caller's scope. Omit name to list all. If several match,
    ask which student before using an ID. Never guess or retry forbidden access.
    """
    query = args.get("name", "").strip().casefold()
    result = []
    for sid in sorted(ctx.visible):
        student = ctx.student(sid)
        name = student["name"].strip()
        if query in name.casefold():
            result.append({"student_id": sid, "name": name, "grade": student["grade"],
                           "coach_id": student["coach_id"], "status": student["status"]})
    return {"students": result}


def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


def disputes_completion(text, completed):
    # Require an explicit status next to the milestone in the same clause.
    status = (r"(?:(?:is |remains |was )?(?:still )?"
              r"(?:incomplete|pending|not (?:yet )?(?:submitted|complete|done))"
              r"|has not (?:yet )?been submitted)\b")
    resolved = r"^(?: but| and)? (?:is now|now|has since been) (?:complete|completed|done|submitted)\b"
    for clause in re.split(r"[.!?;\n]", text):
        words = normalize(clause)
        for title in completed:
            match = re.search(rf"\b{re.escape(title)} {status}", words)
            if match and not re.match(resolved, words[match.end():]):
                return True
    return False


@tool({"student_id": STUDENT}, required=["student_id"])
def get_roadmap(ctx, args):
    """
    Read goals and milestones. On not_found, report that no roadmap is recorded.
    On needs_clarification, resolve the student choice or confirm disputed progress with the coach.
    """
    sid = args["student_id"]
    roadmap = ctx.state.roadmaps.get(sid)
    if not roadmap:
        raise ToolError("No roadmap recorded for this student.", "not_found")
    completed = {normalize(m["title"]) for goal in roadmap["goals"]
                 for m in goal["milestones"] if m["status"] == "done"}
    for entry in ctx.state.progress.get(sid, []):
        if entry["date"] > roadmap["updated_at"]:
            if disputes_completion(entry["text"], completed):
                raise ToolError("Newer progress disputes a completed milestone. Confirm with the coach.",
                                "needs_clarification")
    return roadmap


@tool({"student_id": STUDENT,
       "from": string("First day, inclusive (YYYY-MM-DD).", format="date"),
       "to": string("Last day, inclusive (YYYY-MM-DD).", format="date")}, required=["student_id"])
def get_progress(ctx, args):
    """
    Read progress oldest first. Omit either date for an open range. Empty means no entries.
    On invalid_request, check the date format and that from is no later than to.
    """
    start, end = args.get("from", "0001-01-01"), args.get("to", "9999-12-31")
    if start > end:
        raise ToolError("from must not be later than to.")
    entries = ctx.state.progress.get(args["student_id"], [])
    return {"entries": sorted((e for e in entries if start <= e["date"] <= end),
                              key=lambda e: e["date"])}


def start_time(session):
    return datetime.fromisoformat(session["start"])


def overlaps_break(start, end):
    """Check a short, half-open booking in local IST against the annual break."""
    def closed(day):
        return (day.month, day.day) >= (12, 30) or (day.month, day.day) <= (1, 3)

    return closed(start) or closed(end - timedelta(microseconds=1))


def public_session(session):
    fields = ("session_id", "student_id", "type", "mentor_name", "start", "duration_min", "status")
    return {**{k: session[k] for k in fields}, "summary": session["summary_for_family"] or None}


@tool({"student_id": STUDENT,
       "status": string("Use upcoming for booked future sessions or past for elapsed starts.",
                        enum=["upcoming", "past"])}, required=["student_id"])
def list_sessions(ctx, args):
    """
    Find sessions in time order. Omit status for all, including cancellations.
    Null means no family summary. On a break conflict, ask the coach before promising a booking.
    """
    result = []
    for session in ctx.state.sessions.values():
        if session["student_id"] != args["student_id"]:
            continue
        start = start_time(session).astimezone(ctx.state.now.tzinfo)
        future = start > ctx.state.now
        if args.get("status") == "upcoming":
            if not future or session["status"] != "scheduled":
                continue
            if overlaps_break(start, start + timedelta(minutes=session["duration_min"])):
                raise ToolError("Booking conflicts with winter break. Confirm with the coach.",
                                "needs_clarification")
        if args.get("status") == "past" and future:
            continue
        result.append(public_session(session))
    return {"sessions": sorted(result, key=start_time)}
