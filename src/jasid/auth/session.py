"""An opaque, expiring browser session for one local workspace owner."""

import secrets
from dataclasses import dataclass, field
from threading import Lock
from time import monotonic

SESSION_COOKIE = "jasid_session"
SESSION_TTL = 12 * 60 * 60


@dataclass(frozen=True)
class ActiveSession:
    token: str = field(repr=False)
    email: str
    expires: float


class Sessions:
    def __init__(self):
        self._active: ActiveSession | None = None
        self._lock = Lock()

    def start(self, email: str) -> str:
        token = secrets.token_urlsafe(32)
        with self._lock:
            self._active = ActiveSession(token, email, monotonic() + SESSION_TTL)
        return token

    def _matches(self, token: str) -> bool:
        active = self._active
        return active is not None and secrets.compare_digest(token.encode(), active.token.encode())

    def email(self, token: str) -> str | None:
        with self._lock:
            active = self._active
            if active and active.expires > monotonic() and self._matches(token):
                return active.email
            return None

    def stop(self, token: str):
        with self._lock:
            if self._matches(token):
                self._active = None
