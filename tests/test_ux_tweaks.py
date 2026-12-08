"""UX tweaks: onboarding handoff, early diagnostic finish, then personalisation."""

import os
import shutil
import sqlite3
import tempfile
import unittest
from urllib.parse import quote


class UxTweakTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import app as app_module
        cls.mod = app_module
        cls._orig_db = app_module.db.DB_PATH

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="sabal-ux-")
        self.mod.db.DB_PATH = os.path.join(self.tmp, "user_progress.db")
        self.mod.db.init_db()
        self.mod.db.init_active_quizzes_table()
        self.mod.db.init_diagnostic_table()
        self.uid = self.mod.db.create_user(email="u@example.com", display_name="U")["id"]

    def tearDown(self):
        self.mod.db.DB_PATH = self._orig_db
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _login(self):
        c = self.mod.app.test_client()
        with c.session_transaction() as s:
            s["user_id"] = self.uid
        return c

    def _start_diagnostic(self, c):
        loc = c.post("/diagnostic", follow_redirects=False).headers["Location"]
        return loc.split("/")[2]          # /diagnostic/<quiz_id>/0

    # Task 2 ---------------------------------------------------------------
    def test_onboarding_hands_off_to_the_diagnostic(self):
        c = self._login()
        r = c.post("/onboarding", data={"display_name": "A", "exam_date": "2026-12-20",
                                        "target_score": 80}, follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["Location"], "/diagnostic")

    # Task 3 ---------------------------------------------------------------
    def test_diagnostic_can_finish_early(self):
        c = self._login()
        quiz_id = self._start_diagnostic(c)
        quiz = self.mod.db.load_quiz(quiz_id)
        for i in range(5):
            q = quiz["questions"][i]
            c.post(f"/diagnostic/{quiz_id}/{i}/answer", data={"selected": q["correct_answer"]})

        r = c.get(f"/diagnostic/{quiz_id}/finish", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.headers["Location"], f"/diagnostic/results/{quiz_id}")
        self.assertEqual(c.get(f"/diagnostic/results/{quiz_id}").status_code, 200)

    def test_finish_before_answering_anything_is_refused(self):
        c = self._login()
        quiz_id = self._start_diagnostic(c)
        r = c.get(f"/diagnostic/{quiz_id}/finish", follow_redirects=False)
        self.assertEqual(r.headers["Location"], "/diagnostic")

    def test_finish_link_appears_only_after_five_questions(self):
        c = self._login()
        quiz_id = self._start_diagnostic(c)
        early = c.get(f"/diagnostic/{quiz_id}/1").get_data(as_text=True)
        self.assertNotIn("/finish", early)
        late = c.get(f"/diagnostic/{quiz_id}/5").get_data(as_text=True)
        self.assertIn(f"/diagnostic/{quiz_id}/finish", late)

    # Task 4 ---------------------------------------------------------------
    def test_quiz_route_serves_only_the_requested_topic(self):
        topics = self.mod.kb.get_landmark_impact_topics()
        topic = next(t["name"] for t in topics if t["count"] >= 3)
        c = self._login()
        r = c.get("/quiz/landmark-impact?count=3&topic=" + quote(topic), follow_redirects=False)
        quiz_id = r.headers["Location"].split("/")[3]
        quiz = self.mod.db.load_quiz(quiz_id)
        self.assertTrue(quiz["questions"])
        self.assertEqual({q["topic"] for q in quiz["questions"]}, {topic})

    # Task 5 ---------------------------------------------------------------
    def _seed_mastery(self, domain, topic, attempted, correct):
        with sqlite3.connect(self.mod.db.DB_PATH) as c:
            c.execute("INSERT INTO topic_mastery (user_id, domain, topic, total_attempted, total_correct)"
                      " VALUES (?, ?, ?, ?, ?)", (self.uid, domain, topic, attempted, correct))

    def test_no_measured_topics_means_no_recommendation(self):
        self.assertEqual(self.mod._build_recommendations(self.uid), [])

    def test_lowest_measured_topic_is_recommended_first(self):
        self._seed_mastery("landmark-impact", "Civil Rights Act 1964", 2, 0)
        self._seed_mastery("landmark-impact", "Marbury v Madison", 10, 4)   # domain 33%, still weak
        recs = self.mod._build_recommendations(self.uid)
        self.assertTrue(recs)
        self.assertEqual(recs[0]["topic"], "Civil Rights Act 1964")

    # Task 6 ---------------------------------------------------------------
    def test_due_cards_become_the_next_action(self):
        qid = self.mod.kb.get_all_quiz_questions(count=1)[0]["id"]
        with sqlite3.connect(self.mod.db.DB_PATH) as c:
            c.execute("INSERT INTO review_queue (user_id, question_id, domain, topic, next_review)"
                      " VALUES (?, ?, 'landmark-impact', 'Civil Rights Act 1964', '2020-01-01T00:00:00')",
                      (self.uid, qid))
        html = self._login().get("/").get_data(as_text=True)
        self.assertIn("due for review", html)
        self.assertIn('href="/quiz/review"', html)

    def test_new_user_is_still_sent_to_the_diagnostic(self):
        html = self._login().get("/").get_data(as_text=True)
        self.assertIn("Take the 20-question diagnostic", html)

    # Task 8 ---------------------------------------------------------------
    def test_signup_session_lands_on_the_dashboard(self):
        c = self.mod.app.test_client()
        r = c.post("/signup", data={"email": "new@example.com", "display_name": "New"},
                   follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        html = c.get("/").get_data(as_text=True)
        self.assertIn("Take the 20-question diagnostic", html)

    def test_registered_page_says_you_are_signed_in(self):
        html = self._login().get("/registered").get_data(as_text=True)
        self.assertIn("signed in on this device", html)

    # Task 9 ---------------------------------------------------------------
    def _answer_public_practice(self, done, total):
        qid = self.mod.kb.get_landmark_impact_questions(count=1)[0]["id"]
        c = self.mod.app.test_client()
        return c.post("/practice/landmark-impact/answer",
                      data={"question_id": qid, "selected": "a deliberate wrong answer",
                            "c": done, "t": total}).get_data(as_text=True)

    def test_practice_offers_an_account_after_five_questions(self):
        self.assertIn("Nothing on this page was saved", self._answer_public_practice(4, 5))

    def test_practice_does_not_pitch_before_five(self):
        self.assertNotIn("Nothing on this page was saved", self._answer_public_practice(0, 1))


if __name__ == "__main__":
    unittest.main()
