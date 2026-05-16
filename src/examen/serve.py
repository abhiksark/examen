# src/examen/serve.py
"""FastAPI app for the Examen quiz runner."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from examen.artifact.loader import load_artifact


def build_app(*, artifact_path: Path, history_db_path: Path) -> FastAPI:
    app = FastAPI(title="Examen", docs_url=None, redoc_url=None)

    static_dir = Path(__file__).parent / "static"
    template_dir = Path(__file__).parent / "templates"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    templates = Jinja2Templates(directory=str(template_dir))

    app.state.artifact_path = artifact_path
    app.state.history_db_path = history_db_path
    app.state.artifact = load_artifact(artifact_path)

    @app.get("/healthz")
    async def healthz() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    @app.get("/")
    async def root() -> RedirectResponse:
        return RedirectResponse(url="/start", status_code=307)

    @app.get("/start")
    async def start(request: Request):  # type: ignore[no-untyped-def]
        return templates.TemplateResponse(
            request=request,
            name="start.html",
            context={"artifact": app.state.artifact},
        )

    return app
