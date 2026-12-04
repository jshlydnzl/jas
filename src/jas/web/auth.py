"""Google sign-in and local session endpoints."""

import secrets
from dataclasses import dataclass
from threading import Lock
from time import monotonic

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Response
from fastapi.responses import RedirectResponse

from jas.auth.google import CALLBACK_PATH, DEFAULT_REDIRECT, GoogleSignIn, NotWorkspaceOwner, SignInError
from jas.auth.session import SESSION_COOKIE, SESSION_TTL, Sessions
from jas.web.api import no_cache

STATE_COOKIE = "jas_login_state"
STATE_TTL = 600


@dataclass(frozen=True)
class PendingSignIn:
    state: str
    verifier: str
    nonce: str
    expires: float


def create_auth_router(provider: GoogleSignIn | None, sessions: Sessions, form_token: str) -> APIRouter:
    router = APIRouter(prefix="/api/auth", dependencies=[Depends(no_cache)])
    lock = Lock()
    pending: PendingSignIn | None = None

    def require_token(token: str = Header(default="", alias="X-JAS-Form-Token")):
        if not secrets.compare_digest(token.encode(), form_token.encode()):
            raise HTTPException(403, "Reload JAS and try again.")

    @router.get("")
    def status(session: str = Cookie(default="", alias=SESSION_COOKIE)):
        return {
            "configured": provider is not None,
            "email": sessions.email(session),
            "redirect_uri": provider.settings.redirect_uri if provider else DEFAULT_REDIRECT,
            "form_token": form_token,
        }

    @router.post("/login", dependencies=[Depends(require_token)])
    def login(response: Response):
        nonlocal pending
        if provider is None:
            raise HTTPException(409, "Google sign-in is not configured on this device yet.")
        with lock:
            pending = PendingSignIn(
                secrets.token_urlsafe(32), secrets.token_urlsafe(48),
                secrets.token_urlsafe(32), monotonic() + STATE_TTL,
            )
            response.set_cookie(
                STATE_COOKIE, pending.state, max_age=STATE_TTL, path=CALLBACK_PATH,
                httponly=True, samesite="lax",
            )
            return {"authorization_url": provider.authorization_url(
                pending.state, pending.verifier, pending.nonce,
            )}

    def redirect(target: str, *, clear_state: bool = True):
        response = RedirectResponse(
            target, status_code=303,
            headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"},
        )
        if clear_state:
            response.delete_cookie(STATE_COOKIE, path=CALLBACK_PATH, httponly=True)
        return response

    @router.get("/callback")
    def callback(
        state: str = "", code: str = "", error: str = "",
        state_cookie: str = Cookie(default="", alias=STATE_COOKIE),
    ):
        nonlocal pending
        with lock:
            if (
                provider is None or pending is None or pending.expires <= monotonic()
                or not secrets.compare_digest(state.encode(), pending.state.encode())
                or not secrets.compare_digest(state_cookie.encode(), pending.state.encode())
            ):
                return redirect("/login?result=expired", clear_state=False)
            attempt, pending = pending, None
        if error == "access_denied":
            return redirect("/login?result=cancelled")
        if error or not code:
            return redirect("/login?result=failed")

        try:
            email = provider.verify(code, attempt.verifier, attempt.nonce)
        except NotWorkspaceOwner:
            return redirect("/login?result=not-owner")
        except SignInError:
            return redirect("/login?result=failed")

        response = redirect("/?notice=signed-in")
        response.set_cookie(
            SESSION_COOKIE, sessions.start(email), max_age=SESSION_TTL, httponly=True,
            samesite="lax",
        )
        return response

    @router.post("/logout", status_code=204, dependencies=[Depends(require_token)])
    def logout(response: Response, session: str = Cookie(default="", alias=SESSION_COOKIE)):
        sessions.stop(session)
        response.delete_cookie(SESSION_COOKIE, httponly=True)

    return router
