# src/examen/serve.py
"""FastAPI app for the Examen quiz runner.

Routing and request orchestration only. The moving parts live in focused
modules: examen.runtime/recovery (live state and replay), examen.results
(grading and persisted aggregates), examen.viewmodel (template data),
examen.sessions (live cache), and examen.store (SQLite).
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import FormData

from examen.adaptive.loop import SessionState
from examen.adaptive.scoring import (
    brier_score,
    miscalibration_delta,
)
from examen.artifact.loader import load_artifact
from examen.artifact.types import Artifact, Question
from examen.codeview import build_code_blocks
from examen.gitmeta import read_git_snapshot, staleness_messages
from examen.recovery import restore_session
from examen.results import (
    finalize_results,
    load_session_result,
)
from examen.runtime import (
    apply_answer_to_state,
    find_question,
    grade_question,
    replay_session,
    select_and_mark_next,
    selected_choices_are_valid,
    serialize_artifact_snapshot,
)
from examen.sessions import SessionRegistry
from examen.store.repo import upsert_repo
from examen.store.schema import open_db as _open_db_file
from examen.store.schema import open_db_ephemeral
from examen.store.session import (
    AnswerRecord,
    SessionRecord,
    get_current_question,
    insert_answer,
    insert_session,
    latest_resumable_session,
    set_current_question,
)
from examen.store.topic import resolve_topic
from examen.viewmodel import (
    CHIP_LABELS,
    build_beads,
    build_card_view,
    build_results_view,
)


def _topic_label(artifact: Artifact, topic_id: str) -> str:
    """Return the configured display label for one artifact topic."""
    return next(topic["label"] for topic in artifact["topics"] if topic["id"] == topic_id)


def build_app(
    *,
    artifact_path: Path,
    history_db_path: Path | None = None,
    ephemeral: bool = False,
) -> FastAPI:
    app = FastAPI(title="Examen", docs_url=None, redoc_url=None)

    static_dir = Path(__file__).parent / "static"
    template_dir = Path(__file__).parent / "templates"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    templates = Jinja2Templates(directory=str(template_dir))

    open_db: Callable[[], sqlite3.Connection]
    if ephemeral:
        db_url = "sqlite:///:memory:"
        open_db, _seed_conn = open_db_ephemeral()
        # Pin the seed connection to app.state so it survives function return;
        # SQLite destroys the shared-cache db when its last connection closes.
        app.state._seed_conn = _seed_conn
    else:
        if history_db_path is None:
            raise ValueError("history_db_path is required when ephemeral=False")
        db_url = f"sqlite:///{history_db_path}"
        _file_db_path = history_db_path

        def _open_file_db() -> sqlite3.Connection:
            return _open_db_file(_file_db_path)

        open_db = _open_file_db

    sessions = SessionRegistry()
    app.state.sessions = sessions
    app.state.artifact_path = artifact_path
    app.state.history_db_path = history_db_path
    app.state.db_url = db_url
    app.state.artifact = load_artifact(artifact_path)
    app.state.artifact_snapshot = serialize_artifact_snapshot(app.state.artifact)

    demo_mode = os.environ.get("EXAMEN_DEMO_MODE") == "1"
    app.state.demo_mode = demo_mode

    @app.get("/healthz", response_class=PlainTextResponse)
    async def healthz() -> str:
        return "ok"

    if demo_mode:
        @app.get("/")
        def landing(request: Request) -> Response:
            return templates.TemplateResponse(
                request=request,
                name="landing.html",
                context={},
            )

        @app.get("/demo")
        def demo_redirect() -> RedirectResponse:
            return RedirectResponse(url="/start", status_code=307)
    else:
        @app.get("/")
        def root() -> RedirectResponse:
            return RedirectResponse(url="/start", status_code=307)

    def _staleness_for_artifact(artifact: Artifact) -> list[str]:
        """Non-blocking warnings when the working tree has moved past the quiz."""
        repo_root = Path(artifact["repo"]["root"])
        # Prefer the live checkout (cwd) when the artifact root is absolute and
        # matches; otherwise probe the artifact's recorded root.
        probe = Path.cwd()
        if repo_root.is_absolute() and repo_root.exists():
            probe = repo_root
        return staleness_messages(
            artifact_commit=str(artifact["repo"].get("commit") or ""),
            artifact_dirty=bool(artifact["repo"].get("dirty")),
            snapshot=read_git_snapshot(probe),
        )

    @app.get("/start")
    def start(request: Request) -> Response:
        artifact: Artifact = app.state.artifact
        conn = open_db()
        try:
            resume_session_id = latest_resumable_session(
                conn,
                artifact_json=app.state.artifact_snapshot,
            )
        finally:
            conn.close()
        return templates.TemplateResponse(
            request=request,
            name="start.html",
            context={
                "artifact": artifact,
                "demo_mode": demo_mode,
                "resume_session_id": resume_session_id,
                "staleness_messages": _staleness_for_artifact(artifact),
            },
        )

    @app.post("/session/start")
    def session_start(request: Request) -> Response:
        artifact: Artifact = app.state.artifact
        question_budget = len(artifact["questions"])
        replayed = replay_session(artifact, [])
        question = replayed.current_question
        if question is None:  # validated artifacts require at least one baseline question
            raise RuntimeError("quiz artifact did not produce an initial question")
        session_id = f"{artifact['quiz_id']}-{uuid.uuid4().hex[:8]}"

        conn = open_db()
        try:
            conn.execute("BEGIN IMMEDIATE")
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
                artifact_json=app.state.artifact_snapshot,
            ))
            current = set_current_question(
                conn,
                session_id=session_id,
                question_id=question["id"],
            )
            if current is None:
                raise RuntimeError("new session could not persist its first question")
            conn.commit()
        except Exception:
            if conn.in_transaction:
                conn.rollback()
            raise
        finally:
            conn.close()

        sessions.create(
            session_id,
            state=replayed.state,
            pool=replayed.pool,
            artifact=artifact,
        )
        sessions.set_current(
            session_id,
            question["id"],
            shown_at=current.shown_at,
        )
        topic_label = _topic_label(artifact, question["topic_id"])
        return _render_question(
            request,
            session_id,
            question,
            1,
            question_budget,
            topic_label,
            replayed.state,
        )

    def _expired(request: Request) -> Response:
        """Friendly 'this session is gone, start over' page.

        Returned with 200 (not 4xx) for any not-found/lost-session case so the
        htmx body-swap still fires — htmx ignores 4xx/5xx responses.
        """
        return templates.TemplateResponse(
            request=request, name="session_expired.html", context={},
        )

    def _render_question(
        request: Request,
        session_id: str,
        question: Question,
        qnum: int,
        qtotal: int,
        topic_label: str,
        state: SessionState,
        *,
        submission_error: str | None = None,
        status_code: int = 200,
    ) -> Response:
        """Render an already-active question without mutating durable state."""
        artifact = sessions.artifact(session_id)
        return templates.TemplateResponse(
            request=request,
            name="question.html",
            context={
                "question": question,
                "session_id": session_id,
                "topic_label": topic_label,
                "qnum": qnum, "qtotal": qtotal,
                "code_blocks": build_code_blocks(
                    Path(artifact["repo"]["root"]),
                    question["context"]["files"],
                ),
                "chip_labels": CHIP_LABELS,
                "beads": build_beads(state, qnum),
                "submission_error": submission_error,
            },
            status_code=status_code,
        )

    def _render_current_question(
        request: Request,
        session_id: str,
        *,
        submission_error: str | None = None,
        status_code: int = 200,
    ) -> Response | None:
        current_qid = sessions.current(session_id)
        if current_qid is None:
            return None
        artifact = sessions.artifact(session_id)
        current_q = find_question(artifact, current_qid)
        if current_q is None:
            return None
        state = sessions.state(session_id)
        topic_label = _topic_label(artifact, current_q["topic_id"])
        return _render_question(
            request,
            session_id,
            current_q,
            state.questions_answered + 1,
            len(artifact["questions"]),
            topic_label,
            state,
            submission_error=submission_error,
            status_code=status_code,
        )

    def _submission_error(
        request: Request,
        session_id: str,
        message: str,
    ) -> Response:
        """Show validation feedback without leaving an htmx client unchanged."""
        status_code = 200 if request.headers.get("HX-Request") == "true" else 400
        response = _render_current_question(
            request,
            session_id,
            submission_error=message,
            status_code=status_code,
        )
        return response if response is not None else _expired(request)

    @app.get("/session/{session_id}/resume")
    def resume_session(session_id: str, request: Request) -> Response:
        with sessions.locked(session_id):
            return _restore_response(session_id, request)

    def _restore_response(session_id: str, request: Request) -> Response:
        """Reconcile a stale cache from SQLite and render its authoritative state."""
        sessions.discard(session_id)
        status = restore_session(
            open_db=open_db,
            sessions=sessions,
            session_id=session_id,
        )
        if status == "completed":
            return RedirectResponse(
                url=f"/session/{session_id}/results",
                status_code=303,
            )
        if status != "live":
            return _expired(request)
        response = _render_current_question(request, session_id)
        return response if response is not None else _expired(request)

    def _submit_answer_locked(
        session_id: str,
        question_id: str,
        request: Request,
        form: FormData,
    ) -> Response:
        """Process one parsed submission while holding the registry transition lock."""
        # Every request reconciles from SQLite. A different app instance may
        # have advanced the durable session since this process cached it.
        sessions.discard(session_id)
        restore_status = restore_session(
            open_db=open_db,
            sessions=sessions,
            session_id=session_id,
        )
        if restore_status == "completed":
            return RedirectResponse(
                url=f"/session/{session_id}/results",
                status_code=303,
            )
        if restore_status != "live":
            return _expired(request)

        artifact = sessions.artifact(session_id)
        question = find_question(artifact, question_id)
        if question is None:
            return _expired(request)

        current_qid = sessions.current(session_id)
        if current_qid is None:
            return _restore_response(session_id, request)
        if question_id != current_qid:
            current_response = _render_current_question(request, session_id)
            return current_response if current_response is not None else _expired(request)

        confidence_raw = form.get("confidence")
        if not isinstance(confidence_raw, str):
            return _submission_error(request, session_id, "confidence must be int 1..5")
        try:
            confidence = int(confidence_raw)
        except ValueError:
            return _submission_error(request, session_id, "confidence must be int 1..5")
        if confidence not in {1, 2, 3, 4, 5}:
            return _submission_error(request, session_id, "confidence out of range")

        choices = list(form.getlist("choice"))
        choices_str = [choice if isinstance(choice, str) else "" for choice in choices]
        choices_str = [choice for choice in choices_str if choice]
        if not choices_str:
            return _submission_error(request, session_id, "select at least one answer")
        if not selected_choices_are_valid(question, choices_str):
            return _submission_error(request, session_id, "invalid answer selection")

        correctness = grade_question(question, choices_str)
        score = brier_score(correctness=correctness, confidence=confidence)
        miscalib = miscalibration_delta(correctness=correctness, confidence=confidence)
        shown_at = sessions.current_shown_at(session_id)
        if shown_at is None:
            return _restore_response(session_id, request)

        conn = open_db()
        try:
            conn.execute("BEGIN IMMEDIATE")
            topic = next(t for t in artifact["topics"] if t["id"] == question["topic_id"])
            repo_row = conn.execute(
                "SELECT repo_id, completed_at FROM session WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if repo_row is None:
                conn.rollback()
                sessions.discard(session_id)
                return _expired(request)
            if repo_row[1] is not None:
                conn.rollback()
                sessions.discard(session_id)
                return RedirectResponse(
                    url=f"/session/{session_id}/results",
                    status_code=303,
                )
            duplicate = conn.execute(
                "SELECT 1 FROM answer WHERE session_id = ? AND question_id = ?",
                (session_id, question_id),
            ).fetchone()
            if duplicate is not None:
                conn.rollback()
                return _restore_response(session_id, request)
            persisted_current = get_current_question(conn, session_id=session_id)
            if (
                persisted_current is None
                or persisted_current.question_id != question_id
                or persisted_current.shown_at != shown_at
            ):
                conn.rollback()
                return _restore_response(session_id, request)

            topic_id, _ = resolve_topic(
                conn,
                repo_id=repo_row[0],
                label=topic["label"],
                files=topic["files"],
            )
            answered_at = datetime.now(UTC).isoformat(timespec="microseconds")
            insert_answer(conn, AnswerRecord(
                session_id=session_id,
                question_id=question_id,
                topic_id=topic_id,
                question_type=question["type"],
                difficulty=question["difficulty"],
                is_drill=bool(question.get("is_drill", False)),
                confidence=confidence,
                correctness=correctness,
                score=score,
                miscalibration_delta=miscalib,
                shown_at=shown_at,
                answered_at=answered_at,
                selected_choices=choices_str,
            ))

            state = sessions.state(session_id)
            apply_answer_to_state(
                state,
                question,
                correctness=correctness,
                miscalibration=miscalib,
            )
            next_q = select_and_mark_next(state, sessions.pool(session_id))
            if next_q is None:
                finalize_results(
                    conn,
                    session_id=session_id,
                    artifact=artifact,
                    state=state,
                )
                conn.commit()
                sessions.discard(session_id)
                return RedirectResponse(
                    url=f"/session/{session_id}/results",
                    status_code=303,
                )

            next_current = set_current_question(
                conn,
                session_id=session_id,
                question_id=next_q["id"],
            )
            if next_current is None:
                raise RuntimeError("session disappeared while advancing its current question")
            sessions.set_current(
                session_id,
                next_q["id"],
                shown_at=next_current.shown_at,
            )
            conn.commit()
            topic_label = _topic_label(artifact, next_q["topic_id"])
            return _render_question(
                request,
                session_id,
                next_q,
                state.questions_answered + 1,
                len(artifact["questions"]),
                topic_label,
                state,
            )
        except Exception:
            if conn.in_transaction:
                conn.rollback()
            sessions.discard(session_id)
            raise
        finally:
            conn.close()

    def _submit_answer_serialized(
        session_id: str,
        question_id: str,
        request: Request,
        form: FormData,
    ) -> Response:
        with sessions.locked(session_id):
            return _submit_answer_locked(
                session_id,
                question_id,
                request,
                form,
            )

    @app.post("/session/{session_id}/question/{question_id}/submit")
    async def submit_answer(session_id: str, question_id: str, request: Request) -> Response:
        form = await request.form()
        return await run_in_threadpool(
            _submit_answer_serialized,
            session_id,
            question_id,
            request,
            form,
        )

    @app.get("/session/{session_id}/results")
    def results(session_id: str, request: Request) -> Response:
        conn = open_db()
        try:
            result = load_session_result(conn, session_id=session_id)
        finally:
            conn.close()
        if result is None:  # stale/shared results link — friendly page, not a 404
            return _expired(request)
        if not result.completed:
            return RedirectResponse(url=f"/session/{session_id}/resume", status_code=303)

        staleness: list[str] = []
        if result.artifact is not None:
            staleness = _staleness_for_artifact(result.artifact)
        return templates.TemplateResponse(
            request=request, name="results.html",
            context={
                **build_results_view(result, staleness=staleness),
                "demo_mode": app.state.demo_mode,
                "session_id": session_id,
            },
        )

    @app.get("/session/{session_id}/card")
    def share_card(session_id: str, request: Request) -> Response:
        """Self-contained, screenshot-ready results card. File paths stripped."""
        conn = open_db()
        try:
            result = load_session_result(conn, session_id=session_id)
        finally:
            conn.close()
        if result is None:
            return _expired(request)
        if not result.completed:
            return RedirectResponse(url=f"/session/{session_id}/resume", status_code=303)

        return templates.TemplateResponse(
            request=request,
            name="card.html",
            context={
                **build_card_view(result),
            },
        )

    return app
