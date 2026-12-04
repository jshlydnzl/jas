"""Serve the built React application from the same loopback origin as its API."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


def serve_frontend(app: FastAPI, directory: Path | None) -> bool:
    if directory is None or not (directory / "index.html").is_file():
        return False

    def shell():
        return FileResponse(
            directory / "index.html",
            headers={"Cache-Control": "no-cache", "X-Frame-Options": "DENY"},
        )

    app.mount("/assets", StaticFiles(directory=directory / "assets"), name="assets")
    for route in ("/", "/login", "/applications/new", "/applications/{id}", "/applications/{id}/edit"):
        app.add_api_route(route, shell, methods=["GET"], include_in_schema=False)
    return True
