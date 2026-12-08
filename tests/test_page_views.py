"""Page counters must ignore crawlers, or every funnel number is fiction."""

import os
import shutil
import tempfile
import unittest

BOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 Safari/605.1.15"


class PageCountTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import app as app_module
        cls.mod = app_module
        cls._orig_db = app_module.db.DB_PATH

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="sabal-count-")
        self.mod.db.DB_PATH = os.path.join(self.tmp, "user_progress.db")
        self.mod.db.init_db()

    def tearDown(self):
        self.mod.db.DB_PATH = self._orig_db
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _hits(self, page):
        with self.mod.db._get_conn() as c:
            row = c.execute("SELECT SUM(hits) h FROM page_views WHERE page=?", (page,)).fetchone()
            return row["h"] or 0

    def test_crawler_does_not_count(self):
        c = self.mod.app.test_client()
        c.get("/", environ_base={"HTTP_USER_AGENT": BOT})
        self.assertEqual(self._hits("landing"), 0)

    def test_browser_counts(self):
        c = self.mod.app.test_client()
        c.get("/", environ_base={"HTTP_USER_AGENT": BROWSER})
        self.assertEqual(self._hits("landing"), 1)

    def test_missing_user_agent_does_not_count(self):
        # A request with no UA is a script, not a person.
        c = self.mod.app.test_client()
        c.get("/", environ_base={"HTTP_USER_AGENT": ""})
        self.assertEqual(self._hits("landing"), 0)

    def test_signup_page_counts_for_a_browser(self):
        c = self.mod.app.test_client()
        c.get("/signup", environ_base={"HTTP_USER_AGENT": BROWSER})
        self.assertEqual(self._hits("signup"), 1)

    def test_signup_page_ignores_a_crawler(self):
        c = self.mod.app.test_client()
        c.get("/signup", environ_base={"HTTP_USER_AGENT": BOT})
        self.assertEqual(self._hits("signup"), 0)


if __name__ == "__main__":
    unittest.main()
