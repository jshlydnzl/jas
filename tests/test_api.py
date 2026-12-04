import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from jas.auth.session import SESSION_COOKIE, Sessions
from jas.storage.applications import ApplicationStore
from jas.web.app import create_app


APPLICATION = {
    "company": "Demo Labs",
    "role": "Junior Developer",
    "applied_on": "2026-12-04",
    "status": "Applied",
    "posting_url": "https://example.invalid/jobs/1",
    "job_ad": "Benefits: HMO.\n\nQualifications: Python.\n",
    "notes": "",
}


class ApplicationApiTests(unittest.TestCase):
    def setUp(self):
        temp = Path(self.enterContext(TemporaryDirectory()))
        self.database = temp / "applications.sqlite3"
        self.frontend = temp / "dist"
        (self.frontend / "assets").mkdir(parents=True)
        (self.frontend / "index.html").write_text('<div id="root"></div>', encoding="utf-8")
        (self.frontend / "assets" / "app.js").write_text("/* bundled app */", encoding="utf-8")
        sessions = Sessions()
        self.client = self.enterContext(TestClient(
            create_app(self.database, frontend_dir=self.frontend, sessions=sessions),
            base_url="http://127.0.0.1",
        ))
        self.client.cookies.set(SESSION_COOKIE, sessions.start("owner@example.invalid"))

    def test_serves_react_shell_assets_and_json_from_one_origin(self):
        for path in ("/", "/login", "/applications/new", "/applications/1", "/applications/1/edit"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertIn('<div id="root"></div>', response.text)
        self.assertEqual(self.client.get("/assets/app.js").text, "/* bundled app */")
        self.assertEqual(self.client.get("/api/applications").json(), [])
        self.assertEqual(self.client.get("/api/unknown").status_code, 404)

    def test_keeps_existing_records_and_edits_via_json(self):
        database = ApplicationStore(self.database)
        application_id = database.add(APPLICATION)
        path = f"/api/applications/{application_id}"
        response = self.client.get(path)
        self.assertEqual(response.json(), {**APPLICATION, "id": application_id})
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        config = self.client.get("/api/form")
        self.assertEqual(config.headers["Cache-Control"], "no-store")
        self.assertIn("Interview", config.json()["statuses"])
        headers = {"X-JAS-Form-Token": config.json()["token"]}
        saved = self.client.put(path, json={**APPLICATION, "status": "Interview"}, headers=headers)
        self.assertEqual(saved.json(), {"id": application_id})
        self.assertEqual(database.get(application_id)["status"], "Interview")
        response = self.client.get("/api/applications", params={"q": "  JUNIOR  "})
        self.assertEqual([row["id"] for row in response.json()], [application_id])
        self.assertNotIn("job_ad", response.json()[0])
        self.assertEqual(database.get(application_id)["job_ad"], APPLICATION["job_ad"])
        self.assertEqual(self.client.get("/api/applications/999").status_code, 404)

    def test_creates_with_token_and_rejects_invalid_input(self):
        invalid = {**APPLICATION, "company": " ", "posting_url": "javascript:bad"}
        self.assertEqual(self.client.post("/api/applications", json=APPLICATION).status_code, 403)
        token = self.client.get("/api/form").json()["token"]
        headers = {"X-JAS-Form-Token": token}
        rejected = self.client.post("/api/applications", json=invalid, headers=headers)
        self.assertEqual(rejected.status_code, 422)
        self.assertIn("company", rejected.json()["detail"])
        self.assertIn("posting_url", rejected.json()["detail"])
        self.assertEqual(self.client.get("/api/applications").json(), [])
        saved = self.client.post("/api/applications", json=APPLICATION, headers=headers)
        self.assertEqual(saved.status_code, 201)
        detail = self.client.get(f'/api/applications/{saved.json()["id"]}')
        self.assertEqual(detail.json()["job_ad"], APPLICATION["job_ad"])
        self.assertEqual(
            self.client.get("/api/form", headers={"Host": "external.invalid"}).status_code,
            400,
        )

    def test_deletes_only_the_chosen_application_with_valid_tokens(self):
        database = ApplicationStore(self.database)
        first = database.add(APPLICATION)
        second = database.add({**APPLICATION, "company": "Keep This Co"})
        path = f"/api/applications/{first}"
        version = self.client.get(path).headers["ETag"]
        token = self.client.get("/api/form").json()["token"]
        self.assertEqual(self.client.delete(path, headers={"If-Match": version}).status_code, 403)
        self.assertEqual(self.client.delete(path, headers={"X-JAS-Form-Token": token}).status_code, 428)
        headers = {"X-JAS-Form-Token": token, "If-Match": version}
        self.assertEqual(self.client.delete(path, headers=headers).status_code, 204)
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.delete(path, headers=headers).status_code, 404)
        self.assertEqual([row["id"] for row in self.client.get("/api/applications").json()], [second])

    def test_stale_detail_cannot_delete_an_edited_or_replaced_application(self):
        database = ApplicationStore(self.database)
        original = database.add(APPLICATION)
        path = f"/api/applications/{original}"
        version = self.client.get(path).headers["ETag"]
        token = self.client.get("/api/form").json()["token"]
        headers = {"X-JAS-Form-Token": token, "If-Match": version}
        database.update(original, {**APPLICATION, "notes": "A new note"})
        self.assertEqual(self.client.delete(path, headers=headers).status_code, 412)
        current = self.client.get(path).headers["ETag"]
        self.assertEqual(self.client.delete(path, headers={**headers, "If-Match": current}).status_code, 204)
        self.assertEqual(database.add({**APPLICATION, "company": "Replacement Co"}), original)
        self.assertEqual(self.client.delete(path, headers=headers).status_code, 412)
        self.assertEqual(database.get(original)["company"], "Replacement Co")
