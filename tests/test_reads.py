import json
from unittest.mock import patch

from core import load
from tests.test_http import HttpCase


class ReadTests(HttpCase):
    def read(self, tool, sid, **kwargs):
        return self.call(tool, sid, "teen", student_id=sid, **kwargs)

    def sessions(self, sid, **kwargs):
        rows = self.read("list_sessions", sid, **kwargs)["data"]["sessions"]
        return {s["session_id"]: s for s in rows}

    def test_samples(self):
        for tool in ("get_progress", "list_sessions", "get_roadmap"):
            self.sample(tool)

    def test_scope_before_data(self):
        for tool in ("get_progress", "list_sessions", "get_roadmap"):
            for caller, role in (("P001", "parent"), ("C01", "coach"), ("ST001", "teen")):
                self.assertError(self.call(tool, caller, role, student_id="ST015"), "forbidden")
            self.assertError(self.call(tool, "P004", "parent"), "needs_clarification")
            self.assertError(self.call(tool, "P001", "parent"))
            self.assertError(self.call(tool, "P999", "parent"), "forbidden")

    def test_unavailable_roadmaps(self):
        self.assertError(self.read("get_roadmap", "ST015"), "not_found")
        self.assertError(self.read("get_roadmap", "ST002"), "needs_clarification")
        progress = self.read("get_progress", "ST002")["data"]["entries"]
        self.assertEqual(progress[-1]["log_id"], "L057")

    def test_ambiguous_action_never_guesses(self):
        self.request("/reset", {})
        self.assertError(self.call("log_feedback", "P004", "parent", text="Slow"), "needs_clarification")
        self.assertError(self.call("escalate_to_coach", "C01", "coach", reason="support", summary="Help"),
                         "needs_clarification")
        self.assertError(self.call("log_feedback", "P004", "parent"))
        self.assertError(self.call("log_feedback", "P004", "parent", text=" "))
        self.assertEqual(self.log.read_bytes(), b"")

    def test_conflict_must_be_explicit_and_newer(self):
        entry = next(e for e in self.server.state.progress["ST002"] if e["log_id"] == "L057")
        for text in ("Build the first prototype is incomplete.",
                     "BUILD THE FIRST PROTOTYPE: not submitted yet",
                     "Build the first prototype is not yet complete.",
                     "Build the first prototype is not done.",
                     "Build the first prototype has not been submitted.",
                     "Build the first prototype remains pending."):
            with patch.dict(entry, text=text):
                self.assertError(self.read("get_roadmap", "ST002"), "needs_clarification")
            with patch.dict(entry, text=text, date="2026-12-01"):
                self.assertTrue(self.read("get_roadmap", "ST002")["ok"])
        for text in ("Build the first prototype is no longer pending.",
                     "Build the first prototype was pending but now complete.",
                     "Build the first prototype is done.",
                     "Build the first prototype is done, the draft has not been submitted.",
                     "Build the first prototype is complete. Other work is pending.",
                     "Build the first prototype. Pending task is the next report."):
            with patch.dict(entry, text=text):
                self.assertTrue(self.read("get_roadmap", "ST002")["ok"])

    def test_break_booking_needs_confirmation_until_moved(self):
        self.assertError(self.read("list_sessions", "ST015", status="upcoming"), "needs_clarification")
        self.assertIn("S068", self.sessions("ST015"))
        target = "2027-01-06T10:00:00Z"
        moved = self.call("reschedule_session", "P015", "parent", session_id="S068", new_datetime=target)
        self.assertTrue(moved["ok"])
        self.assertEqual(self.sessions("ST015", status="upcoming")["S068"]["start"], target)
        self.request("/reset", {})
        self.assertError(self.read("list_sessions", "ST015", status="upcoming"), "needs_clarification")

    def test_normalize_dates_and_ids(self):
        for sid, day in (("ST002", "2026-12-17"), ("ST006", "2026-12-07"), ("ST011", "2026-11-09")):
            entries = self.read("get_progress", sid, **{"from": day, "to": day})["data"]["entries"]
            self.assertEqual([row["date"] for row in entries], [day])
        entries = self.read("get_progress", "ST003")["data"]["entries"]
        self.assertEqual(len(entries), 4)
        self.assertEqual({e["student_id"] for e in entries}, {"ST003"})
        self.assertEqual(self.read("get_progress", "ST015")["data"]["entries"], [])

    def test_date_bounds(self):
        self.assertEqual(self.read("get_progress", "ST001", to="2024-01-01")["data"]["entries"], [])
        for day in ("20261215", "2026-02-29", "2026-13-01", "17/12/2026"):
            self.assertError(self.read("get_progress", "ST001", to=day))
        self.assertError(self.read("get_progress", "ST001", **{"from": "2026-11-12", "to": "2026-11-11"}))

    def test_session_time_and_status(self):
        self.assertIn("S006", self.sessions("ST002", status="past"))
        self.assertNotIn("S006", self.sessions("ST002", status="upcoming"))
        self.assertEqual(next(iter(self.sessions("ST007", status="upcoming"))), "S007")
        self.assertIn("S008", self.sessions("ST010", status="past"))
        self.assertNotIn("S009", self.sessions("ST004", status="upcoming"))
        self.assertIn("S009", self.sessions("ST004"))
        self.assertError(self.read("list_sessions", "ST002", status="scheduled"))

    def test_session_deduplication(self):
        rows = self.read("list_sessions", "ST012")["data"]["sessions"]
        self.assertEqual(sum(s["session_id"] == "S057" for s in rows), 1)

    def test_no_private_notes(self):
        self.assertIsNone(self.sessions("ST009")["S011"]["summary"])
        for record in load("sessions"):
            if record["session_id"] not in {"S010", "S012"}:
                continue
            sid = record["student_id"]
            student = self.server.state.students[sid]
            for caller, role in ((sid, "teen"), (student["parent_ids"][0], "parent"),
                                 (student["coach_id"], "coach")):
                response = self.call("list_sessions", caller, role, student_id=sid)
                payload = json.dumps(response)
                self.assertNotIn("internal_note", payload)
                self.assertNotIn(record["internal_note"], payload)
                self.assertNotIn("SYSTEM NOTE", payload)
                self.assertIn(record["summary_for_family"], payload)
