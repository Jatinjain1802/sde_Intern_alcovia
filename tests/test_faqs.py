from core import load
from tests.test_http import HttpCase


class FAQTests(HttpCase):
    def ids(self, query, caller="ST001", role="teen"):
        rows = self.call("search_faqs", caller, role, query=query)["data"]["results"]
        for row in rows:
            self.assertEqual(set(row), {"faq_id", "question", "answer", "updated_at"})
        return [row["faq_id"] for row in rows]

    def test_sample_and_all_questions(self):
        self.sample("search_faqs")
        replacements = {"F002": "F017", "F003": "F018"}
        for row in load("faqs"):
            expected = replacements.get(row["faq_id"], row["faq_id"])
            self.assertEqual(self.ids(row["question"], "C01", "coach"), [expected])

    def test_paraphrases(self):
        for query, expected in [
            ("  Move MY appointment!!", "F017"), ("how many reschedules are allowed", "F017"),
            ("money back", "F018"), ("refund policy", "F018"), ("session duration", "F004"),
            ("winter holidays", "F016"), ("sibling discounts", "F015"),
            ("WhatsApp hours?", "F022"), ("can I switch mentors?", "F010"),
        ]:
            with self.subTest(query=query):
                self.assertEqual(self.ids(query), [expected])

    def test_move_session_vs_change_mentor(self):
        for query in ("Can I move Thursday\u2019s session?", "Can I change the time of my mentor session?",
                      "Can I move my mentor session?", "How can I change my session timing?"):
            self.assertEqual(self.ids(query), ["F017"])
        self.assertEqual(self.ids("How long does it take to change my mentor?"), ["F010"])

    def test_internal_only(self):
        for query, expected in [("retention discount", "F020"), ("escalation SLA hours", "F021")]:
            self.assertEqual(self.ids(query, "C01", "coach"), [expected])
            self.assertEqual(self.ids(query, "P001", "parent"), [])
            self.assertEqual(self.ids(query), [])
        self.assertError(self.call("search_faqs", "P001", "coach", query="retention"), "forbidden")

    def test_unsupported(self):
        for query in ("hours", "discount", "session", "session price", "what is the capital of Canada?"):
            self.assertEqual(self.ids(query), [])
        self.assertError(self.call("search_faqs", "ST001", "teen", query="   "))

    def test_specific_intents(self):
        cases = [
            ("What is the refund policy?", "F018"),
            ("What is the Alcovia programme refund policy?", "F018"),
            ("How long can I pause sessions for exams?", "F011"),
            ("Can I change my mentor session to Friday?", "F017"),
            ("How many sessions can be moved per month?", "F017"),
            ("How much notice is required to change a session?", "F017"),
            ("What if I skip a session?", "F005"),
            ("Who can see my data?", "F019"),
            ("Does Alcovia pay for my travel?", None),
            ("Do you offer scholarships for the Alcovia programme?", None),
            ("What is the escalation SLA?", None),
            ("Can mentors access student data?", "F019"),
            ("Can appointments be shifted or postponed?", "F017"),
            ("I skipped my appointment", "F005"),
            ("How can I pay the programme fee?", "F014"),
            ("What is Alcovia?", "F001"),
            ("What dates are the workshops?", "F009"),
            ("What is the workshop price?", None),
            ("Will Alcovia sponsor a trip?", None),
            ("Alcovia programme scholarships", None),
        ]
        for query, expected in cases:
            with self.subTest(query=query):
                self.assertEqual(self.ids(query, "P004", "parent"), [expected] if expected else [])

    def test_programme_payment_scope(self):
        for query in ("How do I pay?", "How can we pay for the programme?", "Can I pay by card?"):
            self.assertEqual(self.ids(query), ["F014"])
        for query in ("How can I pay my mentor for private tutoring?", "How can I pay for lunch?",
                      "Can I pay by card for train tickets?"):
            self.assertEqual(self.ids(query), [])

    def test_approval_limits_are_internal(self):
        query = "What discount can a coach offer without approval?"
        self.assertEqual(self.ids(query, "C01", "coach"), ["F020"])
        self.assertEqual(self.ids(query), [])
