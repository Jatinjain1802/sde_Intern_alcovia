"""Actions are local records only. No messages are dispatched."""
from core import STUDENT, ToolError, string, tool


def record(ctx, name, args, **details):
    ctx.state.append({"tool": name, "caller_id": ctx.caller, "role": ctx.role,
                      "timestamp": ctx.state.now.isoformat(), "args": args, **details})


def next_id(ctx, key, prefix):
    n = sum(key in event for event in ctx.state.actions) + 1
    return f"{prefix}-{n:04d}"


@tool({"student_id": STUDENT, "text": string("Visible feedback or complaint in the caller's words.")},
      required=["student_id", "text"])
def log_feedback(ctx, args):
    """
    Record the caller's feedback or complaint once. Ask for visible text if missing.
    This creates no coach task. Do not promise a reply or retry a successful call.
    """
    feedback_id = next_id(ctx, "feedback_id", "FB")
    record(ctx, "log_feedback", args, feedback_id=feedback_id)
    return {"feedback": {"feedback_id": feedback_id, "student_id": args["student_id"]}}


@tool({"student_id": STUDENT, "reason": string("Visible topic, e.g. mentor_change."),
       "summary": string("Visible summary of events and the help requested.")},
      required=["student_id", "reason", "summary"])
def escalate_to_coach(ctx, args):
    """
    Create a follow-up task when human help is requested. No message is sent.
    Ask for missing context. If routing is unclear, verify the assignment before retrying.
    """
    sid = args["student_id"]
    coach_id = ctx.student(sid).get("coach_id")
    coach = ctx.state.coaches.get(coach_id)
    if not coach or sid not in coach["student_ids"]:
        raise ToolError("Cannot verify coach assignment. Check before retrying.", "needs_clarification")
    task_id = next_id(ctx, "task_id", "T")
    record(ctx, "escalate_to_coach", args, coach_id=coach_id, task_id=task_id)
    return {"task": {"task_id": task_id, "student_id": sid, "coach_id": coach_id,
                     "reason": args["reason"]}}
