import json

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
            self.assertError(self.call(tool, "P004", "parent"))

    def test_unavailable_roadmaps(self):
        self.assertError(self.read("get_roadmap", "ST015"), "not_found")
        self.assertError(self.read("get_roadmap", "ST002"), "needs_clarification")
        progress = self.read("get_progress", "ST002")["data"]["entries"]
        self.assertEqual(progress[-1]["log_id"], "L057")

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
