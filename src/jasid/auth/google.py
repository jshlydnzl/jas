"""Google OpenID Connect. Requests identity only, not Gmail access."""

import base64
import hashlib
import json
import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlencode

import httpx2
import jwt

CALLBACK_PATH = "/api/auth/callback"
DEFAULT_REDIRECT = f"http://127.0.0.1:8000{CALLBACK_PATH}"
DEV_REDIRECT = f"http://127.0.0.1:5173{CALLBACK_PATH}"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
ISSUERS = ("https://accounts.google.com", "accounts.google.com")


class SignInError(Exception):
    """The Google identity was not verified."""


class NotWorkspaceOwner(SignInError):
    """The verified Google account is not the configured local owner."""


@dataclass(frozen=True)
class GoogleSettings:
    client_id: str
    client_secret: str = field(repr=False)
    owner: str
    redirect_uri: str = DEFAULT_REDIRECT

    @classmethod
    def load(cls, directory: Path) -> "GoogleSettings | None":
        path = Path(os.getenv("JASID_GOOGLE_CLIENT_FILE") or directory / "google-oauth.json")
        redirect = os.getenv("JASID_GOOGLE_REDIRECT_URI") or DEFAULT_REDIRECT
        if redirect not in {DEFAULT_REDIRECT, DEV_REDIRECT}:
            return None
        try:
            web = json.loads(path.expanduser().read_text(encoding="utf-8"))["web"]
            owner = os.getenv("JASID_GOOGLE_OWNER_EMAIL") or (directory / "owner-email.txt").read_text(encoding="utf-8")
            client_id, secret = web["client_id"], web["client_secret"]
        except (OSError, ValueError, TypeError, KeyError):
            return None
        if not all(isinstance(value, str) and value.strip() for value in (client_id, secret, owner)):
            return None
        return cls(client_id.strip(), secret.strip(), owner.strip(), redirect)


class GoogleSignIn:
    def __init__(self, settings: GoogleSettings, *, transport: httpx2.BaseTransport | None = None):
        self.settings = settings
        self.transport = transport
        self.keys = jwt.PyJWKClient(KEYS_URL, timeout=10)

    def authorization_url(self, state: str, verifier: str, nonce: str) -> str:
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        params = {
            "client_id": self.settings.client_id,
            "redirect_uri": self.settings.redirect_uri,
            "scope": "openid email",
            "response_type": "code",
            "state": state,
            "nonce": nonce,
            "prompt": "select_account",
            "code_challenge": challenge.rstrip(b"=").decode(),
            "code_challenge_method": "S256",
        }
        return f"{AUTH_URL}?{urlencode(params)}"

    def verify(self, code: str, verifier: str, nonce: str) -> str:
        try:
            with httpx2.Client(timeout=10, transport=self.transport) as http:
                response = http.post(TOKEN_URL, data={
                    "code": code,
                    "code_verifier": verifier,
                    "client_id": self.settings.client_id,
                    "client_secret": self.settings.client_secret,
                    "redirect_uri": self.settings.redirect_uri,
                    "grant_type": "authorization_code",
                })
                response.raise_for_status()
                token = response.json()["id_token"]
            claims = jwt.decode(
                token, self.keys.get_signing_key_from_jwt(token).key,
                algorithms=["RS256"], audience=self.settings.client_id, issuer=ISSUERS,
                options={"require": ["exp", "iat", "iss", "aud", "sub", "nonce"], "strict_aud": True},
            )
        except (httpx2.HTTPError, jwt.PyJWTError, ValueError, KeyError, TypeError) as error:
            raise SignInError from error
        email, received_nonce = claims.get("email"), claims.get("nonce")
        if (
            not isinstance(received_nonce, str)
            or not secrets.compare_digest(received_nonce.encode(), nonce.encode())
            or not isinstance(email, str)
            or claims.get("email_verified") is not True
        ):
            raise SignInError
        if email.casefold() != self.settings.owner.casefold():
            raise NotWorkspaceOwner
        if not (email.lower().endswith(("@gmail.com", "@googlemail.com")) or claims.get("hd")):
            raise SignInError
        return email
