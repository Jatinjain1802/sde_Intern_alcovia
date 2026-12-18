"""Tool definitions, validation and shared access rules."""
import json
import unicodedata
from contextlib import suppress
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


ACTIONS = ("reschedule_session", "escalate_to_coach", "log_feedback")


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate JSON key.")
    return obj


def load(name):
    return json.loads((ROOT / "data" / f"{name}.json").read_text(encoding="utf-8"))


class ToolError(Exception):
    def __init__(self, message, code="invalid_request"):
        self.error = {"code": code, "message": message}


class State:
    def __init__(self, log=ROOT / "actions_log.jsonl"):
        self.log = log
        self.now = datetime.fromisoformat(load("meta")["now"])
        self.students = {s["student_id"]: s for s in load("students")}
        self.parents = {p["parent_id"]: p for p in load("parents")}
        self.coaches = {c["coach_id"]: c for c in load("coaches")}

        self.faqs = load("faqs")
        self.roadmaps = {r["student_id"]: r for r in load("roadmaps")}
        self.progress = {}
        for entry in load("progress_logs"):
            sid = entry["student_id"].upper()
            day = entry["date"]
            if "/" in day:
                day = datetime.strptime(day, "%d/%m/%Y").date().isoformat()
            self.progress.setdefault(sid, []).append({
                "student_id": sid, "date": day, "log_id": entry["log_id"], "text": entry["text"]
            })
        self.load_sessions()
        self.actions = []
        self.log_error = False
        self.replaying = False
        if self.log.exists():
            self.replay()

    def replay(self):
        # With the fixed fixture clock, a valid request regenerates the
        # exact event, including IDs, routing and the previous start.
        self.replaying = True
        try:
            with self.log.open(encoding="utf-8") as stream:
                for line in stream:
                    event = json.loads(line, object_pairs_hook=unique_object)
                    if not isinstance(event, dict) or event.get("tool") not in ACTIONS:
                        raise ValueError("Unknown action.")
                    body = {k: event.get(k) for k in ("role", "caller_id", "args")}
                    call(self, event["tool"], body)
                    if self.actions[-1] != event:
                        raise ValueError("Inconsistent action.")
        except (OSError, ValueError, RecursionError, ToolError):
            self.log_error = True
            self.actions.clear()
            self.load_sessions()
        finally:
            self.replaying = False

    def load_sessions(self):
        self.sessions = {}
        for session in load("sessions"):
            sid = session["session_id"]
            if sid in self.sessions and self.sessions[sid] != session:
                raise ValueError(f"Conflicting session records for {sid}")
            self.sessions[sid] = session

    def persist(self, actions):
        # This local server processes one request at a time. Replace the
        # small log atomically so even a failed append leaves it readable.
        temp = self.log.with_suffix(".jsonl.tmp")
        try:
            with temp.open("w", encoding="utf-8") as stream:
                for action in actions:
                    print(json.dumps(action), file=stream)
            temp.replace(self.log)
        except OSError:
            with suppress(OSError):
                temp.unlink(missing_ok=True)
            raise ToolError("Action log unavailable. No changes made.") from None

        self.actions = actions

    def append(self, action):
        if self.replaying:
            self.actions.append(action)
        else:
            self.persist([*self.actions, action])

    def reset(self):
        self.persist([])
        self.load_sessions()
        self.log_error = False

    def scope(self, role, caller):
        if role == "teen" and caller in self.students:
            return {caller}
        if role == "parent" and caller in self.parents:
            return {sid for sid in self.parents[caller]["student_ids"]
                    if sid in self.students and caller in self.students[sid]["parent_ids"]}
        if role == "coach" and caller in self.coaches:
            return {sid for sid in self.coaches[caller]["student_ids"]
                    if sid in self.students and caller == self.students[sid]["coach_id"]}
        raise ToolError("Caller and role could not be verified.", "forbidden")


class Context:
    def __init__(self, state, role, caller):
        self.state = state
        self.role = role
        self.caller = caller
        self.visible = state.scope(role, caller)

    def student(self, sid):
        if sid not in self.visible:
            raise ToolError("Student outside your scope. Use list_students.", "forbidden")
        return self.state.students[sid]


TOOLS = {}


def string(description, **constraints):
    return {"type": "string", "pattern": r"\S", "description": description, **constraints}


def tool(properties, required=()):
    def register(fn):
        schema = {"type": "object", "properties": properties, "required": list(required),
                  "additionalProperties": False}
        spec = {"name": fn.__name__, "description": " ".join(fn.__doc__.split()), "parameters": schema}
        TOOLS[fn.__name__] = (spec, fn)
        return fn
    return register


def call(state, name, body):
    if name not in TOOLS:
        raise ToolError("Unknown tool. See GET /tools.", "not_found")
    if not isinstance(body, dict) or set(body) != {"role", "caller_id", "args"}:
        raise ToolError("Supply role, caller_id and args only.")
    if any(not isinstance(body[k], str) or not body[k].strip() for k in ("role", "caller_id")):
        raise ToolError("Role and caller_id must be nonblank strings.")
    ctx = Context(state, body["role"], body["caller_id"])
    if state.log_error and (name in ACTIONS or name == "list_sessions"):
        raise ToolError("Action log unavailable. Stop and ask the operator to inspect it.")
    spec, handler = TOOLS[name]
    schema = spec["parameters"]
    args = body["args"]
    if not isinstance(args, dict) or args.keys() - schema["properties"].keys():
        raise ToolError("Use only the arguments listed in GET /tools.")
    for key, value in args.items():
        rule = schema["properties"][key]
        if not isinstance(value, str) or not value.strip():
            raise ToolError(f"{key} must be a nonblank string.")
        if key in ("text", "reason", "summary"):
            if not any(unicodedata.category(ch)[0] in "LNPS" for ch in value):
                raise ToolError(f"{key} must contain visible text.")
        if "enum" in rule and value not in rule["enum"]:
            raise ToolError(f"Unsupported value for {key}.")
        if rule.get("format") == "date":
            try:
                if date.fromisoformat(value).isoformat() != value:
                    raise ValueError
            except ValueError:
                raise ToolError(f"{key} must be a valid YYYY-MM-DD date.") from None
    missing = [key for key in schema["required"] if key not in args]
    if missing == ["student_id"] and len(ctx.visible) > 1:
        raise ToolError("Use list_students and ask which student to select.", "needs_clarification")
    if missing:
        raise ToolError(f"Missing required argument {missing[0]}.")
    if "student_id" in args:
        ctx.student(args["student_id"])
    return handler(ctx, args)


STUDENT = string("Exact student_id from list_students. Ask which student if ambiguous.")
