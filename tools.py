"""Student read tools. All student_id parameters are authorized in core.call."""
from datetime import datetime

from core import STUDENT, ToolError, string, tool


@tool({"name": string("Optional case-insensitive part of the student's name.")})
def list_students(ctx, args):
    """Find accessible students before using an ID. If several match, ask which one. Never guess an ID."""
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
    return " ".join(text.casefold().split())


@tool({"student_id": STUDENT}, required=["student_id"])
def get_roadmap(ctx, args):
    """Read goals and milestones. If missing or contradicted by later logs, ask the coach to confirm."""
    sid = args["student_id"]
    roadmap = ctx.state.roadmaps.get(sid)
    if not roadmap:
        raise ToolError("No roadmap recorded for this student.", "not_found")
    completed = {normalize(m["title"]) for goal in roadmap["goals"]
                 for m in goal["milestones"] if m["status"] == "done"}
    for entry in ctx.state.progress.get(sid, []):
        if entry["date"] > roadmap["updated_at"]:
            text = normalize(entry["text"])
            if any(f"'{title}' is still pending" in text for title in completed):
                raise ToolError("Newer progress disputes a completed milestone. Confirm with the coach.",
                                "needs_clarification")
    return roadmap


@tool({"student_id": STUDENT,
       "from": string("First day, inclusive (YYYY-MM-DD).", format="date"),
       "to": string("Last day, inclusive (YYYY-MM-DD).", format="date")}, required=["student_id"])
def get_progress(ctx, args):
    """Read dated progress entries, oldest first. Omit either bound for an open range. Empty means no records."""
    start, end = args.get("from", "0001-01-01"), args.get("to", "9999-12-31")
    if start > end:
        raise ToolError("from must not be later than to.")
    entries = ctx.state.progress.get(args["student_id"], [])
    return {"entries": sorted((e for e in entries if start <= e["date"] <= end),
                              key=lambda e: e["date"])}


def start_time(session):
    return datetime.fromisoformat(session["start"])


def public_session(session):
    fields = ("session_id", "student_id", "type", "mentor_name", "start", "duration_min", "status")
    return {**{k: session[k] for k in fields}, "summary": session["summary_for_family"] or None}


@tool({"student_id": STUDENT,
       "status": string("Use upcoming for booked future sessions or past for elapsed starts.",
                        enum=["upcoming", "past"])}, required=["student_id"])
def list_sessions(ctx, args):
    """Find sessions in chronological order. Omit status for all including cancellations. Null means no family summary."""
    result = []
    for session in ctx.state.sessions.values():
        if session["student_id"] != args["student_id"]:
            continue
        future = start_time(session) > ctx.state.now
        if args.get("status") == "upcoming" and (not future or session["status"] != "scheduled"):
            continue
        if args.get("status") == "past" and future:
            continue
        result.append(public_session(session))
    return {"sessions": sorted(result, key=start_time)}
