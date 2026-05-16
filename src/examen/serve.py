# src/examen/serve.py
"""FastAPI app for the Examen quiz runner."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles


def build_app(*, artifact_path: Path, history_db_path: Path) -> FastAPI:
    app = FastAPI(title="Examen", docs_url=None, redoc_url=None)

    static_dir = Path(__file__).parent / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/healthz")
    async def healthz() -> JSONResponse:
        return JSONResponse({"status": "ok"})

    app.state.artifact_path = artifact_path
    app.state.history_db_path = history_db_path
    return app
