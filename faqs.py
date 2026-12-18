"""Exact question lookup followed by conservative topic matching."""
import re

from core import string, tool


def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


# Match topics on both the query and question, without relying on FAQ IDs.
# Each tuple lists required concepts. Alternatives within a concept use |.
TOPICS = [
    (r"alcovia", r"program(?:me)?|what is alcovia$"),
    (r"re ?schedul\w*",),
    (r"refund\w*|money back",),
    (r"sessions?|appointments?|check ins?", r"how long|duration|length|minutes"),
    (r"miss(?:ed|es|ing)?|no show", r"sessions?|appointments?"),
    (r"contact|reach|message|talk to", r"coach"),
    (r"progress reports?|parent reports?|parent updates?",),
    (r"download|install", r"app"),
    (r"workshops?",),
    (r"change|switch|replace|different|new", r"mentors?"),
    (r"paus\w*|put on hold",),
    (r"road ?map",),
    (r"progress", r"track\w*|monitor\w*|measur\w*"),
    (r"payments?|pay|upi|install?ments?",),
    (r"siblings?|second child",),
    (r"winter|december", r"break|holidays?|vacation|closure"),
    (r"privacy|data protection|student data|data protected|data security",),
    (r"retention|renewal",),
    (r"escalations?|sla",),
    (r"whats ?app|support hours",),
    (r"certificates?|certification",),
    (r"university|college", r"applications?|apply|admissions?"),
]


def topics(text):
    words = set(text.split())
    if words & {"session", "sessions", "appointment", "appointments"}:
        moving = words & {"move", "moving", "postpone", "reschedule", "rescheduling"}
        retiming = "change" in words and words & {"time", "timing", "timings"}
        if moving or retiming:
            text = "reschedule"
    return {groups for groups in TOPICS
            if all(re.search(rf"\b(?:{pattern})\b", text) for pattern in groups)}


@tool({"query": string("A specific policy question, e.g. how much notice to reschedule?")},
      required=["query"])
def search_faqs(ctx, args):
    """Look up current programme policies. If no results, ask for a more specific question or refer to a coach."""
    query = normalize(args["query"])
    latest = {}
    for row in ctx.state.faqs:
        key = normalize(row["question"])
        if row["updated_at"] <= ctx.state.now.date().isoformat():
            if key not in latest or latest[key]["updated_at"] < row["updated_at"]:
                latest[key] = row

    wanted = topics(query)
    results = []
    for question, row in latest.items():
        if row["audience"] != "all" and not (row["audience"] == "internal" and ctx.role == "coach"):
            continue
        if question == query or (query not in latest and wanted & topics(question)):
            results.append({k: row[k] for k in ("faq_id", "question", "answer", "updated_at")})
    return {"results": results}
