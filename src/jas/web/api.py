"""JSON endpoints for the local application tracker."""

import secrets
from datetime import date

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Response
from pydantic import BaseModel

from jas.applications.forms import LIMITS, STATUS_OPTIONS, validate
from jas.storage.applications import ApplicationStore, revision

application_key = Path(ge=1, le=2**63 - 1)


class ApplicationInput(BaseModel):
    company: str = ""
    role: str = ""
    applied_on: str = ""
    status: str = ""
    posting_url: str = ""
    job_ad: str = ""
    notes: str = ""


def no_cache(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def create_router(store: ApplicationStore, form_token: str) -> APIRouter:
    router = APIRouter(prefix="/api", dependencies=[Depends(no_cache)])

    def require_token(token: str = Header(default="", alias="X-JAS-Form-Token")) -> None:
        if not secrets.compare_digest(token.encode(), form_token.encode()):
            raise HTTPException(403, "Reload the page and try again.")

    def checked(input_data: ApplicationInput) -> dict[str, str]:
        values, errors = validate(input_data.model_dump())
        if errors:
            raise HTTPException(422, errors)
        return values

    @router.get("/form")
    def form():
        return {
            "token": form_token,
            "today": date.today().isoformat(),
            "statuses": STATUS_OPTIONS,
            "limits": LIMITS,
        }

    @router.get("/applications")
    def search(q: str = ""):
        return [dict(row) for row in store.search(q.strip())]

    @router.post("/applications", status_code=201, dependencies=[Depends(require_token)])
    def add(input_data: ApplicationInput):
        return {"id": store.add(checked(input_data))}

    @router.get("/applications/{application_id}")
    def detail(response: Response, application_id: int = application_key):
        row = store.get(application_id)
        if row is None:
            raise HTTPException(404, "Application not found.")
        response.headers["ETag"] = revision(row)
        return dict(row)

    @router.put("/applications/{application_id}", dependencies=[Depends(require_token)])
    def update(input_data: ApplicationInput, application_id: int = application_key):
        if not store.update(application_id, checked(input_data)):
            raise HTTPException(404, "Application not found.")
        return {"id": application_id}

    @router.delete("/applications/{application_id}", status_code=204, dependencies=[Depends(require_token)])
    def delete(
        application_id: int = application_key, expected_revision: str = Header(default="", alias="If-Match"),
    ):
        if not expected_revision:
            raise HTTPException(428, "Reload the application before deleting it.")
        removed = store.delete(application_id, expected_revision)
        if removed is None:
            raise HTTPException(404, "Application not found.")
        if not removed:
            raise HTTPException(412, "This application changed. Reload it before deleting.")

    return router
