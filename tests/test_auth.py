import base64
import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from time import time
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import httpx2
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from jas.auth.google import CALLBACK_PATH, DEFAULT_REDIRECT, ISSUERS, TOKEN_URL, GoogleSettings, GoogleSignIn
from jas.auth.session import SESSION_COOKIE, SESSION_TTL, Sessions
from jas.storage.applications import ApplicationStore
from jas.web.app import create_app
from jas.web.auth import STATE_COOKIE


class SignInTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        self.database = directory / "applications.sqlite3"
        self.owner = "owner.test@gmail.com"
        self.settings = GoogleSettings("test-client", "test-secret", self.owner)
        self.claims = {}
        self.requests = []
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.provider = GoogleSignIn(self.settings, transport=httpx2.MockTransport(self.google))
        self.enterContext(patch.object(
            self.provider.keys, "get_signing_key_from_jwt", return_value=SimpleNamespace(key=self.key.public_key()),
        ))
        self.app = create_app(self.database, sign_in=self.provider)
        self.client = self.enterContext(TestClient(self.app, base_url="http://127.0.0.1"))
        self.headers = {"X-JAS-Form-Token": self.client.get("/api/auth").json()["form_token"]}

    def google(self, request):
        self.requests.append(request)
        self.assertEqual(request.url, TOKEN_URL)
        token = jwt.encode(self.claims, self.key, algorithm="RS256")
        return httpx2.Response(200, json={"id_token": token, "access_token": "ignore-me"})

    def start(self):
        response = self.client.post("/api/auth/login", headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertIn("HttpOnly", response.headers["Set-Cookie"])
        parts = urlsplit(response.json()["authorization_url"])
        self.assertEqual(parts.hostname, "accounts.google.com")
        query = parse_qs(parts.query)
        self.claims = {
            "iss": ISSUERS[0], "sub": "test-identity", "aud": self.settings.client_id,
            "exp": int(time()) + 60, "iat": int(time()), "nonce": query["nonce"][0],
            "email": self.owner, "email_verified": True,
        }
        return query

    def finish(self, query, **overrides):
        return self.client.get(
            CALLBACK_PATH, params={"state": query["state"][0], "code": "test-code", **overrides},
            follow_redirects=False,
        )

    def test_anonymous_requests_cannot_read_existing_records(self):
        entry = ApplicationStore(self.database).add({
            "company": "Private Workspace", "role": "Engineer", "applied_on": "2026-12-04",
            "status": "Applied", "posting_url": "", "job_ad": "Private listing", "notes": "",
        })
        for route in ("/api/applications", f"/api/applications/{entry}", "/api/form",
                      f"/applications/{entry}", "/applications/new"):
            response = self.client.get(route)
            self.assertEqual(response.status_code, 401)
            self.assertNotIn("Private", response.text)
        self.assertEqual(self.client.post("/api/applications", json={}, headers=self.headers).status_code, 401)
        self.assertEqual(self.client.delete(
            f"/api/applications/{entry}", headers={**self.headers, "If-Match": '"sample"'},
        ).status_code, 401)
        self.assertEqual(self.client.get("/api/gmail").status_code, 404)

    def test_sign_in_checks_pkce_uses_identity_only_and_signs_out(self):
        self.assertEqual(self.client.post("/api/auth/login").status_code, 403)
        query = self.start()
        self.assertEqual(query["scope"], ["openid email"])
        self.assertEqual(query["redirect_uri"], [DEFAULT_REDIRECT])
        self.assertNotIn("access_type", query)
        response = self.finish(query)
        self.assertEqual(response.headers["location"], "/?notice=signed-in")
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertIn(SESSION_COOKIE, response.cookies)
        self.assertIn("SameSite=lax", response.headers["Set-Cookie"])
        token_request = parse_qs(self.requests[0].content.decode())
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(token_request["code_verifier"][0].encode()).digest()
        ).rstrip(b"=").decode()
        self.assertEqual(query["code_challenge"], [challenge])
        status = self.client.get("/api/auth").json()
        self.assertEqual(status["email"], self.owner)
        self.assertNotIn("ignore-me", str(status))
        self.assertEqual(self.client.get("/api/applications").json(), [])
        self.assertEqual(self.finish(query).headers["location"], "/login?result=expired")
        self.assertEqual(self.client.post("/api/auth/logout").status_code, 403)
        self.assertEqual(self.client.post("/api/auth/logout", headers=self.headers).status_code, 204)
        self.assertEqual(self.client.get("/api/applications").status_code, 401)

    def test_rejects_invalid_jwt_claims_and_non_owner(self):
        for claim, value, reason in (
            ("aud", "the-wrong-app", "failed"), ("iss", "https://wrong.invalid", "failed"),
            ("nonce", "wrong-nonce", "failed"), ("email_verified", False, "failed"),
            ("exp", int(time()) - 10, "failed"), ("email", "other.test@gmail.com", "not-owner"),
        ):
            with self.subTest(claim=claim):
                query = self.start()
                self.claims[claim] = value
                self.assertEqual(self.finish(query).headers["location"], f"/login?result={reason}")
                self.assertEqual(self.client.get("/api/applications").status_code, 401)

    def test_requires_the_browser_state_cookie(self):
        query = self.start()
        self.client.cookies.clear()
        self.assertEqual(self.finish(query).headers["location"], "/login?result=expired")
        self.assertEqual(self.requests, [])
        self.client.cookies.set(STATE_COOKIE, query["state"][0], domain="127.0.0.1", path=CALLBACK_PATH)
        self.assertEqual(self.finish(query, error="access_denied").headers["location"],
                         "/login?result=cancelled")

    def test_unconfigured_app_refuses_sign_in(self):
        with TestClient(create_app(self.database), base_url="http://127.0.0.1") as client:
            status = client.get("/api/auth").json()
            self.assertFalse(status["configured"])
            self.assertEqual(client.post(
                "/api/auth/login", headers={"X-JAS-Form-Token": status["form_token"]},
            ).status_code, 409)

    def test_session_expires(self):
        sessions = Sessions()
        with patch("jas.auth.session.monotonic", return_value=0):
            token = sessions.start(self.owner)
            self.assertEqual(sessions.email(token), self.owner)
        with patch("jas.auth.session.monotonic", return_value=SESSION_TTL):
            self.assertIsNone(sessions.email(token))
