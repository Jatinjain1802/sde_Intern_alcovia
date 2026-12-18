"""Tool definitions, validation and shared access rules."""
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent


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

    def reset(self):
        self.log.write_text("", encoding="utf-8")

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
        spec = {"name": fn.__name__, "description": fn.__doc__, "parameters": schema}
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
    spec, handler = TOOLS[name]
    schema = spec["parameters"]
    args = body["args"]
    if not isinstance(args, dict) or args.keys() - schema["properties"].keys():
        raise ToolError("Use only the arguments listed in GET /tools.")
    for key in schema["required"]:
        if key not in args:
            raise ToolError(f"Missing required argument {key}.")
    for key, value in args.items():
        rule = schema["properties"][key]
        if not isinstance(value, str) or not value.strip():
            raise ToolError(f"{key} must be a nonblank string.")
        if "enum" in rule and value not in rule["enum"]:
            raise ToolError(f"Unsupported value for {key}.")
    return handler(ctx, args)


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
