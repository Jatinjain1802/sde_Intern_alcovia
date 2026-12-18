from unittest.mock import patch

from core import State, load
from tests.test_http import HttpCase


class ScheduleTests(HttpCase):
    def setUp(self):
        self.request("/reset", {})

    def move(self, when, session="S001", caller="ST001", role="teen"):
        return self.call("reschedule_session", caller, role, session_id=session, new_datetime=when)

    def listed_start(self, sid, session):
        rows = self.call("list_sessions", sid, "teen", student_id=sid)["data"]["sessions"]
        return next(s["start"] for s in rows if s["session_id"] == session)

    def test_sample_visibility_restart_and_reset(self):
        old = self.listed_start("ST014", "S005")
        self.sample("reschedule_session")
        new = "2026-12-28T17:30:00+05:30"
        self.assertEqual(self.listed_start("ST014", "S005"), new)
        self.server.state = State(self.log)
        self.assertEqual(self.listed_start("ST014", "S005"), new)
        self.request("/reset", {})
        self.assertEqual(self.listed_start("ST014", "S005"), old)
        self.assertEqual(self.log.read_bytes(), b"")

    def test_invalid_or_unchanged(self):
        old = self.listed_start("ST001", "S001")
        for value in ["2026-12-22T12:30:00Z", "2026-12-26T18:00", "2026-12-32T17:00Z",
                      "2026-12-26T12:00+05:99", "2026-12-25T12:00+24:00", "2026-12-20T09:00Z",
                      "9999-12-31T23:59Z", "0001-01-01T01:00+22:00", "tomorrow", None]:
            self.assertError(self.move(value))
        self.assertEqual(self.listed_start("ST001", "S001"), old)
        self.assertEqual(self.log.read_bytes(), b"")

    def test_ineligible_or_out_of_scope(self):
        target = "2026-12-27T10:00Z"
        for session, caller in [("S006", "ST002"), ("S007", "ST007"), ("S008", "ST010"), ("S009", "ST004")]:
            self.assertError(self.move(target, session, caller))
        with patch.dict(self.server.state.students["ST001"], status="paused"):
            self.assertError(self.move(target))
        denied = self.move(target, "S005")
        self.assertError(denied, "forbidden")
        self.assertEqual(denied, self.move(target, "S999"))
        self.assertError(self.move(target, "S001", "C02", "coach"), "forbidden")
        self.assertEqual(self.log.read_bytes(), b"")

    def test_notice_for_both_starts(self):
        self.assertError(self.move("2026-12-21T16:29:59Z"))
        self.assertTrue(self.move("2026-12-21T16:30:00Z")["ok"])
        self.assertTrue(self.move("2026-12-22T10:00Z")["ok"])

    def test_intervals(self):
        # S002 shares M01 with S001. S003 and S004 share a student.
        for value in ("2026-12-26T15:16:00+05:30", "2026-12-26T16:44:00+05:30"):
            error = self.move(value)
            self.assertError(error)
            self.assertNotIn("ST005", str(error))
        self.assertError(self.move("2026-12-24T17:30+05:30", "S003", "ST006"))
        self.assertTrue(self.move("2026-12-26T15:15:00+05:30")["ok"])
        self.assertTrue(self.move("2026-12-26T16:45:00+05:30")["ok"])

    def test_break_uses_ist(self):
        self.assertError(self.move("2026-12-29T23:16+05:30"))
        self.assertError(self.move("2027-01-03T18:29Z"))
        self.assertTrue(self.move("2026-12-29T23:15+05:30")["ok"])
        self.assertTrue(self.move("2027-01-03T18:30Z")["ok"])

    def test_monthly_limit_is_shared_and_persistent(self):
        self.assertTrue(self.move("2026-12-27T13:00Z")["ok"])
        self.assertTrue(self.move("2027-01-05T10:00Z", "S016", "P001", "parent")["ok"])
        self.assertTrue(self.move("2027-01-08T09:00Z", "S001", "C01", "coach")["ok"])
        self.server.state = State(self.log)
        before = self.log.read_bytes()
        self.assertError(self.move("2027-01-09T09:00Z"))
        self.assertEqual(self.log.read_bytes(), before)
        self.assertEqual(self.listed_start("ST001", "S001"), "2027-01-08T09:00Z")
        self.request("/reset", {})
        self.assertTrue(self.move("2027-01-09T09:00Z")["ok"])

    def test_write_failure_does_not_move(self):
        old = self.listed_start("ST001", "S001")
        with patch("pathlib.Path.replace", side_effect=PermissionError) as write_mock:
            self.assertError(self.move("2026-12-27T13:00Z"))
        self.assertEqual(self.listed_start("ST001", "S001"), old)
        write_mock.assert_called_once()
        self.assertEqual(self.server.state.actions, [])
        self.assertEqual(self.log.read_bytes(), b"")

    def test_all_examples_and_discovery(self):
        specs = self.request("/tools")
        self.assertEqual(len(specs), 8)
        by_name = {s["name"]: s for s in specs}
        for example in load("sample_calls"):
            name = example["tool"]
            self.assertTrue(by_name[name]["description"])
            schema = by_name[name]["parameters"]
            self.assertEqual(schema["type"], "object")
            self.assertFalse(schema["additionalProperties"])
            args = example["request"]["args"]
            self.assertLessEqual(set(schema["required"]), args.keys())
            self.assertLessEqual(args.keys(), schema["properties"].keys())
            for field in schema["properties"].values():
                self.assertEqual(field["type"], "string")
                self.assertTrue(field["description"])
            self.sample(name)
