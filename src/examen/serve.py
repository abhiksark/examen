# src/examen/serve.py
"""FastAPI app for the Examen quiz runner.

Routing and request orchestration only. The moving parts live in focused
modules: examen.codeview (file slicing + highlighting), examen.viewmodel
(verdicts, heatmap bins, beads), examen.sessions (live-session registry),
examen.adaptive (the loop), examen.store (SQLite).
"""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from examen.adaptive.loop import (
    NoMoreQuestionsError,
    QuestionPool,
    SessionState,
    init_session_state,
    is_session_complete,
    on_correct,
    on_wrong,
    select_next_question,
)
from examen.adaptive.scoring import (
    brier_score,
    jaccard_similarity,
    miscalibration_delta,
)
from examen.artifact.loader import load_artifact
from examen.artifact.types import Artifact, Question
from examen.codeview import build_code_blocks
from examen.sessions import SessionRegistry
from examen.store.repo import upsert_repo
from examen.store.schema import open_db as _open_db_file
from examen.store.schema import open_db_ephemeral
from examen.store.session import (
    AnswerRecord,
    SessionRecord,
    finalize_session,
    insert_answer,
    insert_session,
)
from examen.store.topic import resolve_topic
from examen.viewmodel import (
    CHIP_LABELS,
    build_beads,
    grade_caption,
    heatmap_grid,
    review_items,
    score_to_grade,
    strip_path,
    topic_verdict,
)


def _question_pool_from_artifact(artifact: Artifact) -> QuestionPool:
    drill_map: dict[str, list[Question]] = {t["id"]: [] for t in artifact["topics"]}
    for tid, qs in artifact["drill_questions"].items():
        drill_map.setdefault(tid, []).extend(qs)
    return QuestionPool(baseline=artifact["questions"], drill_by_topic=drill_map)


def _find_question_opt(artifact: Artifact, qid: str) -> Question | None:
    for q in artifact["questions"]:
        if q["id"] == qid:
            return q
    for qs in artifact["drill_questions"].values():
        for q in qs:
            if q["id"] == qid:
                return q
    return None


def _find_question(artifact: Artifact, qid: str) -> Question:
    q = _find_question_opt(artifact, qid)
    if q is None:
        raise HTTPException(status_code=404, detail=f"question {qid} not found")
    return q


def _grade(question: Question, choices: list[str]) -> float:
    """Return correctness in [0, 1] for this answer to this question."""
    if question["type"] == "mc":
        if len(choices) != 1:
            return 0.0
        return 1.0 if choices[0] == question["answer"]["correct"] else 0.0
    if question["type"] == "blast_radius":
        user_set = set(choices)
        correct_set = set(question["answer"]["correct_set"])
        if question["answer"].get("scoring") == "exact":
            return 1.0 if user_set == correct_set else 0.0
        return jaccard_similarity(user_set, correct_set)
    return 0.0


def _all_questions_by_id(artifact: Artifact) -> dict[str, Question]:
    questions = {q["id"]: q for q in artifact["questions"]}
    for drill_questions in artifact["drill_questions"].values():
        for q in drill_questions:
            questions[q["id"]] = q
    return questions


def _weighted_average(
    rows: list[tuple[str, int, float, float]],
    questions_by_id: dict[str, Question],
    value_index: int,
) -> float:
    weighted_total = 0.0
    total_weight = 0.0
    for row in rows:
        question = questions_by_id.get(row[0])
        weight = float(question.get("weight", 1.0)) if question is not None else 1.0
        weighted_total += float(row[value_index]) * weight
        total_weight += weight
    return weighted_total / total_weight if total_weight else 0.0


def _finalize(
    conn: sqlite3.Connection,
    session_id: str,
    artifact: Artifact,
    state: SessionState,
) -> None:
    """Compute aggregates from the answer table and write topic_session + session totals.

    Idempotent.
    """
    # No-op if already finalized
    row = conn.execute(
        "SELECT completed_at FROM session WHERE session_id = ?",
        (session_id,),
    ).fetchone()
    if row is None or row[0] is not None:
        return
    answer_rows = conn.execute(
        "SELECT question_id, topic_id, score, miscalibration_delta "
        "FROM answer WHERE session_id = ?",
        (session_id,),
    ).fetchall()
    questions_by_id = _all_questions_by_id(artifact)
    topics_by_id = {t["id"]: t for t in artifact["topics"]}

    overall_score = _weighted_average(answer_rows, questions_by_id, 2)
    overall_calibration = _weighted_average(answer_rows, questions_by_id, 3)
    qcount = len(answer_rows)

    # Per-topic aggregates → topic_session rows
    grouped_answer_rows: dict[int, list[tuple[str, int, float, float]]] = {}
    for row in answer_rows:
        grouped_answer_rows.setdefault(row[1], []).append(row)

    for topic_id, topic_answer_rows in grouped_answer_rows.items():
        first_question = questions_by_id.get(topic_answer_rows[0][0])
        if first_question is None:
            continue
        artifact_topic = topics_by_id[first_question["topic_id"]]
        qcount_t = len(topic_answer_rows)
        t_score = _weighted_average(topic_answer_rows, questions_by_id, 2)
        t_calib = _weighted_average(topic_answer_rows, questions_by_id, 3)
        # floor_difficulty from in-memory state (0 means never passed, store as NULL)
        floor = state.topics[artifact_topic["id"]].floor_difficulty
        floor_value: int | None = floor if floor >= 1 else None
        conn.execute(
            "INSERT INTO topic_session("
            "session_id, topic_id, questions_count, topic_score, "
            "topic_calibration, floor_difficulty, cluster_file_set_json) "
            "VALUES(?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(session_id, topic_id) DO NOTHING",
            (
                session_id, topic_id, qcount_t, t_score, t_calib,
                floor_value, json.dumps(artifact_topic["files"]),
            ),
        )

    finalize_session(
        conn,
        session_id=session_id,
        total_questions_shown=qcount,
        overall_score=overall_score,
        overall_calibration=overall_calibration,
    )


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

    demo_mode = os.environ.get("EXAMEN_DEMO_MODE") == "1"
    app.state.demo_mode = demo_mode

    @app.get("/healthz", response_class=PlainTextResponse)
    def healthz() -> str:
        return "ok"

    if demo_mode:
        @app.get("/")
        async def landing(request: Request) -> Response:
            return templates.TemplateResponse(
                request=request,
                name="landing.html",
                context={},
            )

        @app.get("/demo")
        async def demo_redirect() -> RedirectResponse:
            return RedirectResponse(url="/start", status_code=307)
    else:
        @app.get("/")
        async def root() -> RedirectResponse:
            return RedirectResponse(url="/start", status_code=307)

    @app.get("/start")
    async def start(request: Request) -> Response:
        return templates.TemplateResponse(
            request=request,
            name="start.html",
            context={"artifact": app.state.artifact, "demo_mode": demo_mode},
        )

    @app.post("/session/start")
    async def session_start(request: Request) -> Response:
        artifact: Artifact = app.state.artifact
        topic_ids = [t["id"] for t in artifact["topics"]]
        question_budget = len(artifact["questions"])
        state = init_session_state(topic_ids=topic_ids, question_budget=question_budget)
        pool = _question_pool_from_artifact(artifact)
        session_id = f"{artifact['quiz_id']}-{uuid.uuid4().hex[:8]}"
        sessions.create(session_id, state=state, pool=pool)

        conn = open_db()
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
        topic_label = next(
            t["label"] for t in artifact["topics"] if t["id"] == question["topic_id"]
        )
        return _render_question(
            request, session_id, question, 1, question_budget, topic_label, state,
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
    ) -> Response:
        sessions.set_current(session_id, question["id"])
        return templates.TemplateResponse(
            request=request,
            name="question.html",
            context={
                "question": question,
                "session_id": session_id,
                "topic_label": topic_label,
                "qnum": qnum, "qtotal": qtotal,
                "code_blocks": build_code_blocks(
                    Path(app.state.artifact["repo"]["root"]),
                    question["context"]["files"],
                ),
                "chip_labels": CHIP_LABELS,
                "beads": build_beads(state, qnum),
            },
        )

    def _render_current_question(
        request: Request,
        session_id: str,
        artifact: Artifact,
    ) -> Response | None:
        current_qid = sessions.current(session_id)
        if current_qid is None:
            return None
        current_q = _find_question(artifact, current_qid)
        state = sessions.state(session_id)
        topic_label = next(
            t["label"] for t in artifact["topics"]
            if t["id"] == current_q["topic_id"]
        )
        return _render_question(
            request,
            session_id,
            current_q,
            state.questions_answered + 1,
            len(artifact["questions"]),
            topic_label,
            state,
        )

    @app.post("/session/{session_id}/question/{question_id}/submit")
    async def submit_answer(session_id: str, question_id: str, request: Request) -> Response:
        # Early exit if session is already finalized; detect duplicates.
        conn_check = open_db()
        try:
            finished_row = conn_check.execute(
                "SELECT completed_at FROM session WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if finished_row and finished_row[0]:
                return RedirectResponse(url=f"/session/{session_id}/results", status_code=303)
            already_answered = conn_check.execute(
                "SELECT 1 FROM answer WHERE session_id = ? AND question_id = ?",
                (session_id, question_id),
            ).fetchone()
        finally:
            conn_check.close()

        # Live state is in-memory only; a restart loses it. Degrade to a
        # friendly page. 200 (not 4xx) so the htmx body-swap still happens.
        if session_id not in sessions:
            return _expired(request)

        artifact: Artifact = app.state.artifact
        question = _find_question_opt(artifact, question_id)
        if question is None:  # stale or forged question id — don't 500/404, degrade
            return _expired(request)

        current_qid = sessions.current(session_id)
        if current_qid is None:
            return _expired(request)

        current_response = _render_current_question(request, session_id, artifact)
        if current_response is None:
            return _expired(request)

        if question_id != current_qid:
            return current_response

        if already_answered is not None:
            # Duplicate submit (double-click / retry). Idempotent: re-render
            # whatever question is currently on screen, record nothing.
            return current_response

        form = await request.form()
        confidence_raw = form.get("confidence")
        if not isinstance(confidence_raw, str):
            raise HTTPException(status_code=400, detail="confidence must be int 1..5")
        try:
            confidence = int(confidence_raw)
        except ValueError:
            raise HTTPException(status_code=400, detail="confidence must be int 1..5") from None
        if confidence not in {1, 2, 3, 4, 5}:
            raise HTTPException(status_code=400, detail="confidence out of range")

        choices = list(form.getlist("choice"))
        # Coerce to plain strings (form values are always str for non-file inputs)
        choices_str: list[str] = [c if isinstance(c, str) else "" for c in choices]
        # Drop empties so a stray "" doesn't pass the min-1 check.
        choices_str = [c for c in choices_str if c]

        # Both question types require at least one selection. mc has `required` on
        # the radios so the browser blocks empty submits client-side, but a scripted
        # POST or an old browser can still slip through — guard server-side too.
        if not choices_str:
            raise HTTPException(status_code=400, detail="select at least one answer")

        correctness = _grade(question, choices_str)
        weight = float(question.get("weight", 1.0))
        score = brier_score(correctness=correctness, confidence=confidence)
        miscalib = miscalibration_delta(correctness=correctness, confidence=confidence)

        conn = open_db()
        try:
            artifact = app.state.artifact
            topic = next(t for t in artifact["topics"] if t["id"] == question["topic_id"])
            repo_row = conn.execute(
                "SELECT repo_id FROM session WHERE session_id = ?", (session_id,),
            ).fetchone()
            if repo_row is None:  # session row gone (e.g. pruned mid-flight)
                return _expired(request)
            repo_id = repo_row[0]
            topic_id, _ = resolve_topic(
                conn, repo_id=repo_id,
                label=topic["label"], files=topic["files"],
            )
            now_iso = datetime.now(UTC).isoformat(timespec="seconds")
            insert_answer(conn, AnswerRecord(
                session_id=session_id, question_id=question_id, topic_id=topic_id,
                question_type=question["type"], difficulty=question["difficulty"],
                is_drill=bool(question.get("is_drill", False)),
                confidence=confidence, correctness=correctness, score=score,
                miscalibration_delta=miscalib,
                shown_at=now_iso, answered_at=now_iso,
            ))

            # Update in-memory adaptive state
            state = sessions.state(session_id)
            t_state = state.topics[question["topic_id"]]
            t_state.miscalib += weight * miscalib
            state.questions_answered += 1
            state.budget_remaining -= 1
            if correctness >= 0.5:
                on_correct(state, topic_id=question["topic_id"])
            else:
                on_wrong(state, topic_id=question["topic_id"])

            # Decide: next question or results?
            if is_session_complete(state):
                _finalize(conn, session_id, app.state.artifact, state)
                sessions.discard(session_id)
                return RedirectResponse(url=f"/session/{session_id}/results", status_code=303)
            try:
                next_q = select_next_question(state, sessions.pool(session_id))
            except NoMoreQuestionsError:
                _finalize(conn, session_id, app.state.artifact, state)
                sessions.discard(session_id)
                return RedirectResponse(url=f"/session/{session_id}/results", status_code=303)

            state.asked_question_ids.add(next_q["id"])
            state.topics[next_q["topic_id"]].questions_asked += 1
            topic_label = next(t["label"] for t in artifact["topics"]
                               if t["id"] == next_q["topic_id"])
            next_qnum = state.questions_answered + 1
            return _render_question(
                request, session_id, next_q, next_qnum,
                len(artifact["questions"]), topic_label, state,
            )
        finally:
            conn.close()

    @app.get("/session/{session_id}/results")
    async def results(session_id: str, request: Request) -> Response:
        conn = open_db()
        try:
            row = conn.execute(
                "SELECT total_questions_shown, overall_score, overall_calibration "
                "FROM session WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if row is None:  # stale/shared results link — friendly page, not a 404
                return _expired(request)
            qshown, overall_score, overall_calib = row
            repo_path_row = conn.execute(
                "SELECT r.canonical_path FROM session s JOIN repo r USING(repo_id) "
                "WHERE s.session_id = ?",
                (session_id,),
            ).fetchone()
            repo_path = repo_path_row[0] if repo_path_row else None
            topic_rows = conn.execute(
                "SELECT ts.topic_id, t.current_label, ts.topic_score, "
                "       ts.topic_calibration, ts.floor_difficulty, "
                "       (SELECT AVG(a.confidence) FROM answer a "
                "        WHERE a.session_id = ts.session_id "
                "          AND a.topic_id = ts.topic_id) AS avg_confidence "
                "FROM topic_session ts JOIN topic t USING(topic_id) "
                "WHERE ts.session_id = ? ORDER BY t.current_label",
                (session_id,),
            ).fetchall()
            topics: list[dict[str, Any]] = [
                {
                    "id": r[0], "label": r[1], "score": r[2], "calibration": r[3],
                    "floor": r[4],
                    "avg_confidence": r[5] if r[5] is not None else 3.0,
                }
                for r in topic_rows
            ]
            answer_rows = conn.execute(
                "SELECT question_id, confidence, correctness FROM answer "
                "WHERE session_id = ? ORDER BY answered_at",
                (session_id,),
            ).fetchall()
        finally:
            conn.close()

        for t in topics:
            t["abbr"] = (
                t["label"].split("/")[-1][:4]
                if "/" in t["label"] else t["label"][:4]
            ).strip()
            t["avg_confidence"] = float(t.get("avg_confidence", 3.0))
            t["verdict"] = topic_verdict(
                score=float(t["score"]),
                calibration=float(t["calibration"]),
                floor=int(t.get("floor") or 0),
            )
            t["warn"] = t["avg_confidence"] >= 3.5 and float(t["score"]) < 0.4

        heatmap = heatmap_grid(topics)
        topics_sorted = sorted(topics, key=lambda x: x["score"])  # worst first

        review = review_items(
            [
                {"question_id": r[0], "confidence": r[1], "correctness": r[2]}
                for r in answer_rows
            ],
            app.state.artifact,
        )

        return templates.TemplateResponse(
            request=request, name="results.html",
            context={
                "qshown": qshown, "overall_score": overall_score or 0.0,
                "overall_calib": overall_calib or 0.0,
                "topics": topics_sorted,
                "heatmap": heatmap,
                "review": review,
                "repo_path": repo_path,
                "demo_mode": app.state.demo_mode,
                "session_id": session_id,
            },
        )

    @app.get("/session/{session_id}/card")
    async def share_card(session_id: str, request: Request) -> Response:
        """Self-contained, screenshot-ready results card. File paths stripped."""
        conn = open_db()
        try:
            row = conn.execute(
                "SELECT total_questions_shown, overall_score, overall_calibration "
                "FROM session WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if row is None:
                return _expired(request)
            qshown, overall_score, overall_calib = row
            topic_rows = conn.execute(
                "SELECT t.current_label, ts.topic_score "
                "FROM topic_session ts JOIN topic t USING(topic_id) "
                "WHERE ts.session_id = ? ORDER BY ts.topic_score",
                (session_id,),
            ).fetchall()
        finally:
            conn.close()

        score = overall_score or 0.0
        grade = score_to_grade(score)
        topics = [
            {"label": strip_path(label), "pct": round(float(tscore) * 100)}
            for label, tscore in topic_rows
        ]
        return templates.TemplateResponse(
            request=request,
            name="card.html",
            context={
                "grade": grade,
                "caption": grade_caption(grade),
                "score_pct": round(score * 100),
                "calibration": overall_calib or 0.0,
                "qshown": qshown,
                "topics": topics,
            },
        )

    return app
