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


if __name__ == "__main__":
    unittest.main()
