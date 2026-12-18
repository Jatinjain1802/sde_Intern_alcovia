"""Exact question lookup followed by conservative topic matching."""
import re

from core import string, tool


def normalize(text):
    return " ".join(re.findall(r"\w+", text.casefold()))


# First matching intent wins, independent of fixture order. Each tuple
# requires every concept, with alternatives separated by |.
SESSION = r"sessions?|appointments?|check ins?"
PAYMENT = (
    r"payment (?:methods?|options?|modes?)|ways to pay|how (?:can|do|should) (?:i|we) pay$"
    r"|pay (?:for )?(?:the |my )?(?:alcovia |program(?:me)? )?fees?$"
    r"|pay (?:for )?(?:the )?(?:alcovia|program(?:me)?)$"
    r"|pay (?:by|with|via|in) (?:a )?(?:(?:debit |credit )?cards?|upi|net banking|install?ments?)$"
    r"|^(?:upi|install?ments?)$"
)
TOPICS = [
    (r"refund\w*|money back",),
    (r"escalations?|sla",),
    (r"discount\w*", r"coach\w*|retention|renewal|without approval"),
    (r"paus\w*|put on hold",),
    (r"re ?schedul\w*",),
    (r"miss(?:ed|es|ing)?|skip(?:ped|s|ping)?|no show", SESSION),
    (r"change|switch|replace|different|new", r"mentors?"),
    (SESSION, r"how long|duration|length|minutes"),
    (r"contact|reach|message|talk to", r"coach"),
    (r"progress reports?|parent reports?|parent updates?",),
    (r"download|install", r"app"),
    (r"workshops?", r"when|what time|what day|dates?|schedule|timings?|how often|^workshops?$"),
    (r"road ?map",),
    (r"progress", r"track\w*|monitor\w*|measur\w*"),
    (r"siblings?|second child", r"discount\w*|fee\w*|cheaper"),
    (r"winter|december", r"break|holidays?|vacation|closure"),
    (r"privacy|data protection|student data|data protected|data security|data access",),
    (r"whats ?app|support hours",),
    (r"certificates?|certification",),
    (r"university|college", r"applications?|apply|admissions?"),
    (PAYMENT,),
    (r"^(?:(?:what is|tell me about|describe) (?:the )?)?alcovia(?: program(?:me)?)?$",),
]


def topic(text):
    words = set(text.split())
    if re.search(rf"\b(?:{SESSION})\b", text):
        if words & {"move", "moved", "moving", "postpone", "postponed", "change", "shift"}:
            text += " reschedule"
    if "data" in words and words & {"see", "view", "access", "visible", "protect"}:
        text += " privacy"
    if words & {"retention", "renewal"}:
        text += " discount"
    for concepts in TOPICS:
        if all(re.search(rf"\b(?:{pattern})\b", text) for pattern in concepts):
            return concepts
    return None


@tool({"query": string("A specific policy question, e.g. how much notice to reschedule?")},
      required=["query"])
def search_faqs(ctx, args):
    """
    Find current programme policies available to this caller. Ask one specific question.
    If empty, request details or refer to a coach. Never infer an answer.
    """
    query = normalize(args["query"])
    latest = {}
    for row in ctx.state.faqs:
        key = normalize(row["question"])
        if row["updated_at"] <= ctx.state.now.date().isoformat():
            if key not in latest or latest[key]["updated_at"] < row["updated_at"]:
                latest[key] = row

    wanted = topic(query)
    results = []
    for question, row in latest.items():
        if row["audience"] != "all" and not (row["audience"] == "internal" and ctx.role == "coach"):
            continue
        if question == query or (query not in latest and wanted and wanted == topic(question)):
            results.append({k: row[k] for k in ("faq_id", "question", "answer", "updated_at")})
    return {"results": results}
