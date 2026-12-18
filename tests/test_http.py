import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path

from server import make_server
from core import State, load


class HttpCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.log = Path(temp.name) / "actions_log.jsonl"
        cls.server = make_server(0, State(cls.log))
        cls.addClassCleanup(cls.server.server_close)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, body=None):
        con = HTTPConnection(*self.server.server_address, timeout=3)
        try:
            if body is None:
                con.request("GET", path)
            else:
                raw = body if isinstance(body, bytes) else json.dumps(body).encode()
                con.request("POST", path, raw, {"Content-Type": "application/json"})
            response = con.getresponse()
            self.assertEqual(response.status, 200)
            return json.load(response)
        finally:
            con.close()

    def call(self, tool, caller, role, **args):
        return self.request("/tools/" + tool, {"caller_id": caller, "role": role, "args": args})

    def sample(self, tool):
        case = next(c for c in load("sample_calls") if c["tool"] == tool)
        self.assertEqual(self.request("/tools/" + tool, case["request"]), case["response"])

    def assertError(self, response, code="invalid_request"):
        self.assertFalse(response["ok"])
        self.assertNotIn("data", response)
        self.assertEqual(response["error"]["code"], code)
        self.assertTrue(response["error"]["message"])


class StudentTests(HttpCase):
    def students(self, caller, role, **args):
        return self.call("list_students", caller, role, **args)["data"]["students"]

    def test_sample(self):
        self.sample("list_students")

    def test_tool_contracts(self):
        # Each pair lists required and optional arguments respectively.
        expected = {
            "list_students": (set(), {"name"}),
            "get_roadmap": ({"student_id"}, set()),
            "list_sessions": ({"student_id"}, {"status"}),
            "get_progress": ({"student_id"}, {"from", "to"}),
            "search_faqs": ({"query"}, set()),
            "reschedule_session": ({"session_id", "new_datetime"}, set()),
            "escalate_to_coach": ({"student_id", "reason", "summary"}, set()),
            "log_feedback": ({"student_id", "text"}, set()),
        }
        specs = self.request("/tools")
        self.assertCountEqual([s["name"] for s in specs], expected.keys())
        for spec in specs:
            required, optional = expected[spec["name"]]
            self.assertTrue(spec["description"].strip())
            schema = spec["parameters"]
            self.assertEqual(schema["type"], "object")
            self.assertFalse(schema["additionalProperties"])
            self.assertCountEqual(schema["required"], required)
            self.assertEqual(schema["properties"].keys(), required | optional)
            for key, field in schema["properties"].items():
                self.assertEqual(field["type"], "string")
                self.assertTrue(field["description"].strip())
                self.assertNotRegex("   ", field["pattern"])
                if key == "status":
                    self.assertCountEqual(field["enum"], ["past", "upcoming"])
                if key in ("from", "to"):
                    self.assertEqual(field["format"], "date")

    def test_denials_do_not_reveal_student_existence(self):
        self.request("/reset", {})
        for caller, role in (("C01", "coach"), ("ST001", "teen"), ("P001", "parent")):
            for tool, args in [("get_roadmap", {}), ("log_feedback", {"text": "Issue"}),
                               ("escalate_to_coach", {"reason": "support", "summary": "Help"})]:
                known = self.call(tool, caller, role, student_id="ST003", **args)
                unknown = self.call(tool, caller, role, student_id="ST999", **args)
                self.assertError(known, "forbidden")
                self.assertEqual(known, unknown)
        self.assertEqual(self.log.read_bytes(), b"")

    def test_invalid_inputs(self):
        for body in [b"{", [], {}, {"caller_id": "P001", "role": "parent", "args": []}]:
            self.assertError(self.request("/tools/list_students", body))
        for args in ({"name": 5}, {"name": " "}, {"student_id": "ST002"}, {"role_override": "coach"}):
            self.assertError(self.call("list_students", "ST001", "teen", **args))
        self.assertError(self.call("list_students", " ", "parent"))
        self.assertError(self.call("unknown", "P001", "parent"), "not_found")

    def test_role_spoofing(self):
        for caller, role in [("P001", "coach"), ("ST001", "parent"), ("C01", "teen"),
                             ("C01", "admin"), ("P999", "parent")]:
            self.assertError(self.call("list_students", caller, role), "forbidden")

    def test_parent_relationships(self):
        children = self.students("P004", "parent")
        self.assertEqual([s["student_id"] for s in children], ["ST005", "ST006"])
        for parent in ("P006", "P007"):
            self.assertEqual([s["student_id"] for s in self.students(parent, "parent")], ["ST008"])

    def test_paused_and_self_only(self):
        rows = self.students("ST013", "teen")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "paused")

    def test_ambiguous_name_and_scope(self):
        rows = self.students("C02", "coach", name="  AaRAV ")
        self.assertEqual([s["student_id"] for s in rows], ["ST003", "ST011"])
        self.assertEqual(rows[1]["name"], "aarav khanna")
        self.assertEqual(self.students("C01", "coach", name="Aarav"), [])
        self.assertEqual(self.students("P003", "parent", name="khanna"), [])

    def test_reset(self):
        self.log.write_text("test", encoding="utf-8")
        self.assertTrue(self.request("/reset", {})["ok"])
        self.assertEqual(self.log.read_bytes(), b"")
