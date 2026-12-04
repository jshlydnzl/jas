import re
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from jasid.auth.session import SESSION_COOKIE, Sessions
from jasid.web.app import create_app


JOB_AD = (
    "Responsibilities: Build internal tools.\n"
    "Qualifications: Python and SQL.\n\n"
    "Salary: ₱25,000–₱35,000\n"
    "Benefits: HMO and hybrid work.\n"
)


class ManualApplicationTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.database = Path(temp) / "profile" / "applications.sqlite3"
        self.client = self.enterContext(self.new_client())

    def new_client(self):
        sessions = Sessions()
        client = TestClient(create_app(self.database, sessions=sessions), base_url="http://127.0.0.1")
        client.cookies.set(SESSION_COOKIE, sessions.start("owner@example.invalid"))
        return client

    def token(self, path="/applications/new"):
        response = self.client.get(path)
        self.assertEqual(response.status_code, 200)
        match = re.search(r'name="form_token" value="([^"]+)"', response.text)
        self.assertIsNotNone(match)
        return match[1]

    def add(self, **overrides):
        form = {
            "form_token": self.token(),
            "company": "Áraw% Labs",
            "role": "Junior Developer",
            "applied_on": "2026-12-04",
            "status": "Applied",
            "posting_url": "https://example.invalid/jobs/123",
            "job_ad": JOB_AD,
            "notes": "Follow up next Tuesday.",
            **overrides,
        }
        return self.client.post("/applications", data=form, follow_redirects=False)

    def test_save_search_and_reopen_application(self):
        created = self.add()
        self.assertEqual(created.status_code, 303)
        location = created.headers["location"]
        self.assertEqual(location, "/applications/1")
        with closing(sqlite3.connect(self.database)) as db:
            self.assertEqual(db.execute("SELECT job_ad FROM applications").fetchone(), (JOB_AD,))
        with self.new_client() as restarted:
            for keyword in (" ÁRAW% ", "junior developer"):
                results = restarted.get("/", params={"q": keyword})
                self.assertIn(f'href="{location}"', results.text)
            detail = restarted.get(location)
            self.assertEqual(detail.status_code, 200)
            self.assertIn(JOB_AD, detail.text)
            self.assertIn("Follow up next Tuesday.", detail.text)
            self.assertIn("https://example.invalid/jobs/123", detail.text)
        empty = self.client.get("/", params={"q": "_"})
        self.assertIn("No applications match", empty.text)

    def test_edit_status_and_notes_without_losing_ad(self):
        location = self.add().headers["location"]
        edit = f"{location}/edit"
        updated = self.client.post(
            edit,
            data={
                "form_token": self.token(edit),
                "company": "Áraw% Labs",
                "role": "Junior Developer",
                "applied_on": "2026-12-04",
                "status": "Interview",
                "job_ad": JOB_AD,
                "notes": "Interview Monday at 10.",
            },
            follow_redirects=False,
        )
        self.assertEqual(updated.status_code, 303)
        self.assertEqual(updated.headers["location"], location)
        detail = self.client.get(location).text
        self.assertIn("Interview Monday at 10.", detail)
        self.assertIn("<dd>Interview</dd>", detail)
        self.assertIn(JOB_AD, detail)

    def test_validation_keeps_input_but_does_not_save(self):
        response = self.add(company=" ", applied_on="2026-02-30", posting_url="javascript:bad")
        self.assertEqual(response.status_code, 422)
        self.assertIn("Enter the company.", response.text)
        self.assertIn("Enter a date in YYYY-MM-DD format.", response.text)
        self.assertIn("Enter a full http or https link.", response.text)
        self.assertIn("Responsibilities: Build internal tools.", response.text)
        self.assertIn("No applications yet.", self.client.get("/").text)

    def test_saved_ad_is_plain_text_and_can_be_omitted(self):
        raw = "<script>not JavaScript</script>"
        created = self.add(job_ad=raw)
        detail = self.client.get(created.headers["location"])
        self.assertNotIn(raw, detail.text)
        self.assertIn("&lt;script&gt;not JavaScript&lt;/script&gt;", detail.text)
        no_ad = self.add(job_ad="", notes="", posting_url="")
        self.assertIn("No job ad saved.", self.client.get(no_ad.headers["location"]).text)

    def test_requires_form_token_and_trusted_host(self):
        self.assertEqual(self.client.post("/applications").status_code, 403)
        self.assertEqual(
            self.client.post("/applications", data={"form_token": "ñ"}).status_code, 403
        )
        self.assertEqual(self.client.get("/", headers={"Host": "external.invalid"}).status_code, 400)
        self.assertIn("No applications yet.", self.client.get("/").text)

    def test_missing_application_returns_not_found(self):
        for suffix in ("", "/edit"):
            self.assertEqual(self.client.get(f"/applications/999{suffix}").status_code, 404)
        self.assertEqual(
            self.client.post("/applications/999/edit", data={"form_token": self.token()}).status_code,
            404,
        )
