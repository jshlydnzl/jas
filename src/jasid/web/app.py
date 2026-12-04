"""The local-only JASID web interface."""

import os
import secrets
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import APIRouter, Cookie, Depends, FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware

from jasid.applications.forms import LIMITS, STATUS_OPTIONS, validate
from jasid.auth.google import GoogleSettings, GoogleSignIn
from jasid.auth.session import SESSION_COOKIE, Sessions
from jasid.storage.applications import ApplicationStore
from jasid.web.api import application_key, create_router
from jasid.web.auth import create_auth_router
from jasid.web.frontend import serve_frontend

templates = Jinja2Templates(directory=Path(__file__).with_name("templates"))


def create_app(
    database_path: Path | None = None, *, frontend_dir: Path | None = None,
    sign_in: GoogleSignIn | None = None, sessions: Sessions | None = None,
) -> FastAPI:
    if database_path is None:
        configured_path = os.environ.get("JASID_DB_PATH")
        database_path = (
            Path(configured_path).expanduser()
            if configured_path
            else Path.home() / ".jasid" / "applications.sqlite3"
        )
    store = ApplicationStore(database_path)
    if sign_in is None and (settings := GoogleSettings.load(database_path.parent)):
        sign_in = GoogleSignIn(settings)
    sessions = sessions if sessions is not None else Sessions()
    form_token = secrets.token_urlsafe(32)

    def require_session(session: str = Cookie(default="", alias=SESSION_COOKIE)):
        if sessions.email(session) is None:
            raise HTTPException(401, "Sign in to open your JASID workspace.")

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        await run_in_threadpool(store.initialize)
        yield

    app = FastAPI(
        title="JASID", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.include_router(create_auth_router(sign_in, sessions, form_token))
    app.include_router(create_router(store, form_token), dependencies=[Depends(require_session)])
    if serve_frontend(app, frontend_dir):
        return app
    html = APIRouter(dependencies=[Depends(require_session)])

    def render(request: Request, name: str, *, status_code: int = 200, **context):
        return templates.TemplateResponse(
            request=request,
            name=f"{name}.html",
            context=context,
            status_code=status_code,
            headers={"Cache-Control": "no-store", "X-Frame-Options": "DENY"},
        )

    def get_application(application_id: int):
        application = store.get(application_id)
        if application is None:
            raise HTTPException(404, "Application not found.")
        return application

    def form_page(request: Request, values, application_id=None, errors=None):
        return render(
            request,
            "form",
            status_code=422 if errors else 200,
            values=values,
            application_id=application_id,
            errors=errors or {},
            token=form_token,
            statuses=STATUS_OPTIONS,
            limits=LIMITS,
        )

    async def save(request: Request, application_id: int | None = None):
        async with request.form() as form:
            submitted_token = form.get("form_token")
            if not isinstance(submitted_token, str) or not secrets.compare_digest(
                submitted_token.encode(), form_token.encode()
            ):
                raise HTTPException(403, "Reload the form before saving.")
            values, errors = validate(
                {key: value for key, value in form.items() if isinstance(value, str)}
            )
        if errors:
            if application_id is not None:
                await run_in_threadpool(get_application, application_id)
            return form_page(request, values, application_id, errors)
        if application_id is None:
            application_id = await run_in_threadpool(store.add, values)
        elif not await run_in_threadpool(store.update, application_id, values):
            raise HTTPException(404, "Application not found.")
        return RedirectResponse(f"/applications/{application_id}", status_code=303)

    @html.get("/", response_class=HTMLResponse)
    def index(request: Request, q: str = ""):
        query = q.strip()
        return render(request, "list", records=store.search(query), query=query)

    @html.get("/applications/new", response_class=HTMLResponse)
    def new_application(request: Request):
        return form_page(request, {"applied_on": date.today().isoformat(), "status": "Applied"})

    @html.post("/applications", response_class=HTMLResponse)
    async def add_application(request: Request):
        return await save(request)

    @html.get("/applications/{application_id}", response_class=HTMLResponse)
    def application_detail(request: Request, application_id: int = application_key):
        return render(request, "detail", record=get_application(application_id))

    @html.get("/applications/{application_id}/edit", response_class=HTMLResponse)
    def edit_application(request: Request, application_id: int = application_key):
        return form_page(request, dict(get_application(application_id)), application_id)

    @html.post("/applications/{application_id}/edit", response_class=HTMLResponse)
    async def update_application(request: Request, application_id: int = application_key):
        return await save(request, application_id)

    app.include_router(html)
    return app


app = create_app(frontend_dir=Path(__file__).resolve().parents[3] / "frontend" / "dist")
