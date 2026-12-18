import json

from core import State
from tests.test_http import HttpCase


class IntegrityTests(HttpCase):
    def setUp(self):
        self.request("/reset", {})

    def feedback(self, text):
        return self.call("log_feedback", "P004", "parent", student_id="ST005", text=text)

    def test_duplicate_members(self):
        for raw in (
            b'{"caller_id":"P001","caller_id":"P004","role":"parent",'
            b'"args":{"student_id":"ST005","text":"Hello"}}',
            b'{"caller_id":"P004","role":"parent",'
            b'"args":{"student_id":"ST005","student_id":"ST006","text":"Hi"}}',
            b'{"caller_id":"P004","role":"parent",'
            b'"args":{"student_id":"ST005","text":"Hi","te\\u0078t":"Bye"}}',
        ):
            self.assertError(self.request("/tools/log_feedback", raw))
        self.assertEqual(self.log.read_bytes(), b"")

    def test_visible_text_required(self):
        for value in ("\u200b", "\u200d\u200c", "\ufeff\u2060 ", "\x00\n", "\u0301\ufe0f"):
            self.assertError(self.feedback(value))
            for reason, summary in [(value, "Please help"), ("support", value)]:
                self.assertError(self.call("escalate_to_coach", "P004", "parent", student_id="ST005",
                                           reason=reason, summary=summary))
        self.assertEqual(self.log.read_bytes(), b"")
        for value in ("\u092c\u095d\u093f\u092f\u093e", "\U0001f44d", "Cafe\u0301\nmerci"):
            self.assertTrue(self.feedback(value)["ok"])
            self.assertEqual(self.server.state.actions[-1]["args"]["text"], value)

    def test_damaged_log_after_successful_move(self):
        original = self.server.state.sessions["S005"]["start"]
        self.sample("reschedule_session")
        valid = self.log.read_bytes()
        event = json.loads(valid)
        malformed = [b"null", b"\xff", b"{", b'{"tool":"unknown"}', b'{"tool":"log_feedback"}',
                     json.dumps(dict(event, role=[])).encode(), valid,
                     json.dumps(dict(event, args={**event["args"], "new_datetime": "invalid"})).encode()]
        for bad in malformed:
            with self.subTest(bad=bad):
                damaged = valid + bad + b"\n"
                self.log.write_bytes(damaged)
                self.server.state = State(self.log)
                self.assertEqual(self.server.state.sessions["S005"]["start"], original)
                self.assertEqual(self.server.state.actions, [])
                self.assertEqual(len(self.request("/tools")), 8)
                self.assertTrue(self.call("list_students", "P004", "parent")["ok"])
                self.assertError(self.call("list_sessions", "P004", "parent", student_id="ST005"))
                self.assertError(self.feedback("Please help"))
                self.assertEqual(self.log.read_bytes(), damaged)
                self.assertTrue(self.request("/reset", {})["ok"])
                self.assertEqual(self.log.read_bytes(), b"")
                self.assertTrue(self.feedback("Recovered")["ok"])

    def test_mixed_log_replays_without_rewriting(self):
        for name in ("reschedule_session", "escalate_to_coach", "log_feedback"):
            self.sample(name)
        before = self.log.read_bytes()
        restored = State(self.log)
        self.assertEqual(restored.actions, self.server.state.actions)
        self.assertEqual(restored.sessions, self.server.state.sessions)
        self.assertEqual(before, self.log.read_bytes())
