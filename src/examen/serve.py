# src/examen/serve.py
"""FastAPI app for the Examen quiz runner."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from examen.adaptive.loop import (
    QuestionPool,
    SessionState,
    init_session_state,
    select_next_question,
)
from examen.artifact.loader import load_artifact
from examen.store.repo import upsert_repo
from examen.store.schema import open_db
from examen.store.session import SessionRecord, insert_session

# In-memory session state cache (keyed by session_id).
# Single-process, single-user; lost on restart (which is fine for v1 — resume
# rebuilds state from the answer table).
_SESSION_STATES: dict[str, SessionState] = {}
_SESSION_POOLS: dict[str, QuestionPool] = {}


def _question_pool_from_artifact(artifact: dict) -> QuestionPool:  # type: ignore[type-arg]
    drill_map: dict[str, list] = {t["id"]: [] for t in artifact["topics"]}  # type: ignore[type-arg]
    for tid, qs in artifact.get("drill_questions", {}).items():
        drill_map.setdefault(tid, []).extend(qs)
    return QuestionPool(baseline=artifact["questions"], drill_by_topic=drill_map)


def _find_question(artifact: dict, qid: str) -> dict:  # type: ignore[type-arg]
    for q in artifact["questions"]:
        if q["id"] == qid:
            return q  # type: ignore[no-any-return]
    for qs in artifact.get("drill_questions", {}).values():
        for q in qs:
            if q["id"] == qid:
                return q  # type: ignore[no-any-return]
    raise HTTPException(status_code=404, detail=f"question {qid} not found")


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

    @app.post("/session/start")
    async def session_start(request: Request):  # type: ignore[no-untyped-def]
        artifact = app.state.artifact
        topic_ids = [t["id"] for t in artifact["topics"]]
        question_budget = len(artifact["questions"])
        state = init_session_state(topic_ids=topic_ids, question_budget=question_budget)
        pool = _question_pool_from_artifact(artifact)
        session_id = artifact["quiz_id"]
        _SESSION_STATES[session_id] = state
        _SESSION_POOLS[session_id] = pool

        conn = open_db(app.state.history_db_path)
        try:
            repo = upsert_repo(
                conn,
                canonical_path=artifact["repo"]["root"],
                display_name=Path(artifact["repo"]["root"]).name,
            )
            insert_session(conn, SessionRecord(
                session_id=session_id, repo_id=repo.repo_id,
                commit_sha=artifact["repo"]["commit"], branch=artifact["repo"].get("branch"),
                mode_kind=artifact["mode"]["kind"],
                mode_params_json=json.dumps(artifact["mode"]["params"]),
                artifact_path=str(app.state.artifact_path),
                generator_model=artifact["generator"]["model"],
                codegraph_version=artifact["generator"]["codegraph_version"],
                generated_at=artifact["generated_at"],
            ))
        finally:
            conn.close()

        question = select_next_question(state, pool)
        state.asked_question_ids.add(question["id"])
        state.topics[question["topic_id"]].questions_asked += 1
        topic_label = next(t["label"] for t in artifact["topics"] if t["id"] == question["topic_id"])
        return templates.TemplateResponse(
            request=request,
            name="question_stage1.html",
            context={
                "question": question,
                "session_id": session_id,
                "topic_label": topic_label,
                "qnum": 1, "qtotal": question_budget,
            },
        )

    # Confidence locks live alongside session state in memory.
    # Key: (session_id, question_id) -> confidence (1..5)
    confidence_locks: dict[tuple[str, str], int] = {}
    app.state.confidence_locks = confidence_locks

    def _render_stage2(  # type: ignore[no-untyped-def]
        request: Request,
        session_id: str,
        question: dict,  # type: ignore[type-arg]
        qnum: int,
        qtotal: int,
        topic_label: str,
    ):
        return templates.TemplateResponse(
            request=request,
            name="question_stage2.html",
            context={
                "question": question, "session_id": session_id,
                "qnum": qnum, "qtotal": qtotal, "topic_label": topic_label,
                "locked_confidence": confidence_locks[(session_id, question["id"])],
            },
        )

    @app.post("/session/{session_id}/question/{question_id}/confidence")
    async def commit_confidence(session_id: str, question_id: str, request: Request):  # type: ignore[no-untyped-def]
        form = await request.form()
        confidence_raw = form.get("confidence")
        try:
            confidence = int(confidence_raw)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="confidence must be int 1..5") from None
        if confidence not in {1, 2, 3, 4, 5}:
            raise HTTPException(status_code=400, detail="confidence out of range")

        key = (session_id, question_id)
        if key in confidence_locks:
            raise HTTPException(status_code=409, detail="confidence already committed")
        confidence_locks[key] = confidence

        artifact = app.state.artifact
        question = _find_question(artifact, question_id)
        topic_label = next(t["label"] for t in artifact["topics"] if t["id"] == question["topic_id"])
        state = _SESSION_STATES[session_id]
        qnum = state.questions_answered + 1
        qtotal = len(artifact["questions"])
        return _render_stage2(request, session_id, question, qnum, qtotal, topic_label)

    @app.get("/session/{session_id}/question/{question_id}/answer")
    async def stage2_direct(session_id: str, question_id: str, request: Request):  # type: ignore[no-untyped-def]
        key = (session_id, question_id)
        if key not in confidence_locks:
            raise HTTPException(status_code=409, detail="confidence not committed")
        artifact = app.state.artifact
        question = _find_question(artifact, question_id)
        topic_label = next(t["label"] for t in artifact["topics"] if t["id"] == question["topic_id"])
        state = _SESSION_STATES[session_id]
        return _render_stage2(
            request, session_id, question,
            state.questions_answered + 1, len(artifact["questions"]), topic_label,
        )

    return app
