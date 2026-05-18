# src/examen/serve.py
"""FastAPI app for the Examen quiz runner."""

from __future__ import annotations

import html
import json
import os
import re
import sqlite3
import uuid
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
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
    contribution,
    jaccard_similarity,
    miscalibration_delta,
)
from examen.artifact.loader import load_artifact
from examen.store.repo import upsert_repo
from examen.store.schema import open_db as _open_db_file
from examen.store.session import (
    AnswerRecord,
    SessionRecord,
    finalize_session,
    insert_answer,
    insert_session,
)
from examen.store.topic import resolve_topic

# In-memory session state cache (keyed by session_id).
# Single-process, single-user; lost on restart (which is fine for v1 — resume
# rebuilds state from the answer table).
_SESSION_STATES: dict[str, SessionState] = {}
_SESSION_POOLS: dict[str, QuestionPool] = {}

CHIP_LABELS = ["no idea", "guessing", "could be wrong", "pretty sure", "certain"]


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


def _grade(question: dict, choices: list[str]) -> float:  # type: ignore[type-arg]
    """Return correctness in [0, 1] for this answer to this question."""
    if question["type"] == "mc":
        if len(choices) != 1:
            return 0.0
        return 1.0 if choices[0] == question["answer"]["correct"] else 0.0
    if question["type"] == "blast_radius":
        user_set = set(choices)
        correct_set = set(question["answer"]["correct_set"])
        return jaccard_similarity(user_set, correct_set)
    return 0.0


def _parse_lines_spec(spec: str) -> list[tuple[int, int]]:
    """Parse a lines spec like '38', '38-48', '38,55-60'.

    Returns a list of (start, end) inclusive ranges (1-indexed).
    Returns [] if the spec is unparseable; callers treat empty as
    'show the whole file with a note'.
    """
    if not spec or not spec.strip():
        return []
    out: list[tuple[int, int]] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            lo_s, hi_s = part.split("-", 1)
            try:
                lo, hi = int(lo_s.strip()), int(hi_s.strip())
            except ValueError:
                return []
            out.append((lo, hi))
        else:
            try:
                n = int(part)
            except ValueError:
                return []
            out.append((n, n))
    return out


def _load_code_context(repo_root: Path, file_ref: dict) -> str:  # type: ignore[type-arg]
    """Load and slice file contents per the artifact's file ref.

    file_ref is {"path": str, "lines": str}. Failures degrade to a parenthesized
    note rather than raising; the runner should never 500 because the user moved
    the runner to a different machine than where the artifact was generated.
    """
    rel: str = file_ref["path"]
    spec: str = file_ref.get("lines", "")

    try:
        candidate = (repo_root / rel).resolve()
        repo_resolved = repo_root.resolve()
        candidate.relative_to(repo_resolved)
    except (ValueError, OSError):
        return "(invalid path)"

    if not candidate.is_file():
        return f"(file not available at {rel})"

    text = candidate.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()

    ranges = _parse_lines_spec(spec)
    if not ranges:
        return text.rstrip("\n") + f"\n\n(unparseable line spec: {spec})"

    chunks: list[str] = []
    truncated = False
    for lo, hi in ranges:
        clipped_hi = min(hi, len(lines))
        if clipped_hi < hi:
            truncated = True
        if lo < 1 or lo > len(lines):
            continue
        chunks.append("\n".join(lines[lo - 1 : clipped_hi]))

    result = "\n".join(chunks) if chunks else ""
    if truncated:
        result += "\n(truncated)"
    return result


_PY_KEYWORDS = (
    "def class if elif else return raise try except finally "
    "for while import from as with yield lambda pass break continue "
    "in is not and or None True False async await global nonlocal"
).split()
_PY_KEYWORD_RE = re.compile(r"\b(" + "|".join(_PY_KEYWORDS) + r")\b")
_PY_STRING_RE = re.compile(r"('''.*?'''|\"\"\".*?\"\"\"|\".*?\"|'.*?')", re.DOTALL)
_PY_COMMENT_RE = re.compile(r"(#[^\n]*)")


def _highlight_python(src: str) -> str:
    """Light regex-based Python syntax wrapping.

    Wraps keywords in <b>, comments in <i class="cm">, and string literals in
    <span class="str">. HTML-escapes the input first so any markup inside the
    source becomes safe entities before our wrappers go in.

    Not a real tokenizer: doesn't handle f-string expressions or nested quoting
    perfectly. Acceptable — this is visual emphasis, not parsing. Failure mode
    is wrong emphasis, never wrong rendering.
    """
    if not src:
        return ""
    # quote=False keeps ' and " as-is so the string regex can match them;
    # < and > are still escaped, which is the safety-critical part.
    escaped = html.escape(src, quote=False)
    # Order matters: strings first (so keywords inside strings don't get
    # wrapped), then comments, then keywords on what's left.
    escaped = _PY_STRING_RE.sub(r'<span class="str">\1</span>', escaped)
    escaped = _PY_COMMENT_RE.sub(r'<i class="cm">\1</i>', escaped)
    # Apply keyword wrapping only to segments OUTSIDE existing tags, so we
    # don't accidentally bold the word 'class' that lives inside the attribute
    # of a <span class="str"> wrapper we just inserted.
    parts = re.split(r"(<[^>]+>)", escaped)
    for i, part in enumerate(parts):
        if not part.startswith("<"):
            parts[i] = _PY_KEYWORD_RE.sub(r"<b>\1</b>", part)
    return "".join(parts)


def _build_code_blocks(repo_root: Path, files: list[dict]) -> list[dict]:  # type: ignore[type-arg]
    out: list[dict] = []  # type: ignore[type-arg]
    for f in files:
        raw = _load_code_context(repo_root, f)
        # Use the lowest start line if parseable, else fall back to 1.
        ranges = _parse_lines_spec(f.get("lines", ""))
        start = ranges[0][0] if ranges else 1
        lines_label = f.get("lines", "")
        filename = f"{f['path']}:{lines_label}" if lines_label else f["path"]
        # If raw came back as a degradation note (starts with '(') just html-escape it.
        if raw.startswith("("):
            highlighted = html.escape(raw)
        else:
            highlighted = _highlight_python(raw) if f["path"].endswith(".py") else html.escape(raw)
        out.append({
            "filename": filename,
            "lineno_start": start,
            "highlighted_html": highlighted,
        })
    return out


def _build_beads(state: SessionState, qnum: int) -> list[dict]:  # type: ignore[type-arg]
    total = max(qnum, state.questions_answered + state.budget_remaining)
    out: list[dict] = []  # type: ignore[type-arg]
    for i in range(1, total + 1):
        if i < qnum:
            st = "past"
        elif i == qnum:
            st = "current"
        else:
            st = "future"
        out.append({"state": st, "kind": "baseline"})
    return out


def _topic_verdict(*, score: float, calibration: float, floor: int) -> str:
    """One-line verdict for a topic on the results screen.

    First match wins. Drives the topic-card microcopy. The phrasing is
    deliberately verbatim and slightly opinionated — this is the moment the
    tool earns its name.
    """
    if score >= 0.8 and abs(calibration) <= 0.1:
        return "You knew it, and you knew you knew it. Solid."
    if score >= 0.6 and calibration <= -0.2:
        return "Got most right, but more confident than warranted."
    if score < 0.5 and calibration <= -0.2:
        return "You were confidently wrong here. Worth re-reading the recent diff."
    if score < 0.5 and calibration >= 0.0:
        return "Calibrated — you said you weren't sure, and you weren't."
    if score >= 0.6 and calibration >= 0.1:
        return "Got it right, mostly when you committed. Some hesitation."
    return "Mixed signal. Worth a second pass when you have time."


def _conf_band(avg_conf: float) -> str:
    if avg_conf >= 3.5:
        return "very_sure"
    if avg_conf >= 2.5:
        return "somewhat"
    return "unsure"


def _score_bucket(score: float) -> int:
    """Bin score in [0,1] into 0..4."""
    # Treat 1.0 as the top bucket (not its own out-of-range bin).
    if score >= 1.0:
        return 4
    if score < 0.0:
        return 0
    return int(score * 5)


def _heatmap_grid(topics: list[dict]) -> dict[str, list[list[dict]]]:  # type: ignore[type-arg]
    """Bin topics into a 3x5 grid: (confidence_band, correctness_bucket).

    Topic dicts must carry `avg_confidence` (1–5 float) and `score` (0–1 float).
    Returns an ordered dict keyed by confidence band (very_sure, somewhat,
    unsure), each value a 5-element list of topic lists.
    """
    grid: dict[str, list[list[dict]]] = {  # type: ignore[type-arg]
        "very_sure": [[] for _ in range(5)],
        "somewhat": [[] for _ in range(5)],
        "unsure": [[] for _ in range(5)],
    }
    for t in topics:
        band = _conf_band(float(t["avg_confidence"]))
        bucket = _score_bucket(float(t["score"]))
        grid[band][bucket].append(t)
    return grid


def _finalize(conn: sqlite3.Connection, session_id: str, artifact: dict) -> None:  # type: ignore[type-arg]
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
    # Overall aggregates from answer table
    overall = conn.execute(
        "SELECT AVG(score), AVG(miscalibration_delta), COUNT(*) "
        "FROM answer WHERE session_id = ?",
        (session_id,),
    ).fetchone()
    overall_score = overall[0] if overall[0] is not None else 0.0
    overall_calibration = overall[1] if overall[1] is not None else 0.0
    qcount = overall[2] or 0

    # Per-topic aggregates → topic_session rows
    topic_rows = conn.execute(
        """
        SELECT topic_id, COUNT(*), AVG(score), AVG(miscalibration_delta)
        FROM answer
        WHERE session_id = ?
        GROUP BY topic_id
        """,
        (session_id,),
    ).fetchall()

    state = _SESSION_STATES[session_id]

    for topic_id, qcount_t, t_score, t_calib in topic_rows:
        label_row = conn.execute(
            "SELECT current_label FROM topic WHERE topic_id = ?", (topic_id,),
        ).fetchone()
        label = label_row[0]
        # Find the artifact topic matching this label to get the file set
        artifact_topic = next(
            (t for t in artifact["topics"] if t["label"] == label),
            None,
        )
        if artifact_topic is None:
            continue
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

    if ephemeral:
        db_url = "sqlite:///:memory:"
        # Use a named shared-cache in-memory database so multiple open calls
        # within the same process all see the same data.
        from examen.store.schema import _apply_migration, _current_schema_version  # noqa: PLC0415

        _seed_conn = sqlite3.connect(
            "file:examen_ephemeral?mode=memory&cache=shared",
            uri=True,
            isolation_level=None,
            check_same_thread=False,
        )
        _seed_conn.execute("PRAGMA journal_mode = WAL")
        _seed_conn.execute("PRAGMA foreign_keys = ON")
        if _current_schema_version(_seed_conn) is None:
            _apply_migration(_seed_conn, "v1_initial.sql")

        # Pin the seed connection to app.state so it survives function return.
        # SQLite tears down a shared-cache :memory: database when its last
        # connection closes — losing _seed_conn would silently wipe the schema.
        app.state._seed_conn = _seed_conn

        def open_db() -> sqlite3.Connection:
            conn = sqlite3.connect(
                "file:examen_ephemeral?mode=memory&cache=shared",
                uri=True,
                isolation_level=None,
                check_same_thread=False,
            )
            conn.execute("PRAGMA foreign_keys = ON")
            return conn
    else:
        if history_db_path is None:
            raise ValueError("history_db_path is required when ephemeral=False")
        db_url = f"sqlite:///{history_db_path}"
        _file_db_path = history_db_path

        def open_db() -> sqlite3.Connection:
            return _open_db_file(_file_db_path)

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
        async def landing(request: Request):  # type: ignore[no-untyped-def]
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
    async def start(request: Request):  # type: ignore[no-untyped-def]
        return templates.TemplateResponse(
            request=request,
            name="start.html",
            context={"artifact": app.state.artifact, "demo_mode": demo_mode},
        )

    @app.post("/session/start")
    async def session_start(request: Request):  # type: ignore[no-untyped-def]
        artifact = app.state.artifact
        topic_ids = [t["id"] for t in artifact["topics"]]
        question_budget = len(artifact["questions"])
        state = init_session_state(topic_ids=topic_ids, question_budget=question_budget)
        pool = _question_pool_from_artifact(artifact)
        session_id = f"{artifact['quiz_id']}-{uuid.uuid4().hex[:8]}"
        _SESSION_STATES[session_id] = state
        _SESSION_POOLS[session_id] = pool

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
        return templates.TemplateResponse(
            request=request,
            name="question_stage1.html",
            context={
                "question": question,
                "session_id": session_id,
                "topic_label": topic_label,
                "qnum": 1, "qtotal": question_budget,
                "code_blocks": _build_code_blocks(
                    Path(app.state.artifact["repo"]["root"]),
                    question.get("context", {}).get("files", []),
                ),
                "chip_labels": CHIP_LABELS,
                "beads": _build_beads(state, 1),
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
        state = _SESSION_STATES[session_id]
        return templates.TemplateResponse(
            request=request,
            name="question_stage2.html",
            context={
                "question": question, "session_id": session_id,
                "qnum": qnum, "qtotal": qtotal, "topic_label": topic_label,
                "locked_confidence": confidence_locks[(session_id, question["id"])],
                "code_blocks": _build_code_blocks(
                    Path(app.state.artifact["repo"]["root"]),
                    question.get("context", {}).get("files", []),
                ),
                "chip_labels": CHIP_LABELS,
                "beads": _build_beads(state, qnum),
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
        topic_label = next(
            t["label"] for t in artifact["topics"] if t["id"] == question["topic_id"]
        )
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
        topic_label = next(
            t["label"] for t in artifact["topics"] if t["id"] == question["topic_id"]
        )
        state = _SESSION_STATES[session_id]
        return _render_stage2(
            request, session_id, question,
            state.questions_answered + 1, len(artifact["questions"]), topic_label,
        )

    @app.post("/session/{session_id}/question/{question_id}/submit")
    async def submit_answer(session_id: str, question_id: str, request: Request):  # type: ignore[no-untyped-def]
        # Early exit if session is already finalized
        conn_check = open_db()
        try:
            finished_row = conn_check.execute(
                "SELECT completed_at FROM session WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if finished_row and finished_row[0]:
                return RedirectResponse(url=f"/session/{session_id}/results", status_code=303)
        finally:
            conn_check.close()

        key = (session_id, question_id)
        if key not in confidence_locks:
            raise HTTPException(status_code=409, detail="confidence not committed")
        confidence = confidence_locks[key]

        form = await request.form()
        choices = list(form.getlist("choice"))
        # Coerce to plain strings (form values are always str for non-file inputs)
        choices_str: list[str] = [c if isinstance(c, str) else "" for c in choices]
        # Drop empties so a stray "" doesn't pass the min-1 check.
        choices_str = [c for c in choices_str if c]

        question = _find_question(app.state.artifact, question_id)
        # Both question types require at least one selection. mc has `required` on
        # the radios so the browser blocks empty submits client-side, but a scripted
        # POST or an old browser can still slip through — guard server-side too.
        if not choices_str:
            raise HTTPException(status_code=400, detail="select at least one answer")

        correctness = _grade(question, choices_str)
        weight = float(question.get("weight", 1.0))
        contrib = contribution(correctness=correctness, confidence=confidence, weight=weight)
        miscalib = miscalibration_delta(correctness=correctness, confidence=confidence)

        conn = open_db()
        try:
            artifact = app.state.artifact
            topic = next(t for t in artifact["topics"] if t["id"] == question["topic_id"])
            repo_id = conn.execute(
                "SELECT repo_id FROM session WHERE session_id = ?", (session_id,),
            ).fetchone()[0]
            topic_id, _ = resolve_topic(
                conn, repo_id=repo_id,
                label=topic["label"], files=topic["files"],
            )
            now_iso = datetime.now(UTC).isoformat(timespec="seconds")
            insert_answer(conn, AnswerRecord(
                session_id=session_id, question_id=question_id, topic_id=topic_id,
                question_type=question["type"], difficulty=question["difficulty"],
                is_drill=bool(question.get("is_drill", False)),
                confidence=confidence, correctness=correctness, score=contrib,
                miscalibration_delta=miscalib,
                shown_at=now_iso, answered_at=now_iso,
            ))

            # Update in-memory adaptive state
            state = _SESSION_STATES[session_id]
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
                _finalize(conn, session_id, app.state.artifact)
                return RedirectResponse(url=f"/session/{session_id}/results", status_code=303)
            try:
                next_q = select_next_question(state, _SESSION_POOLS[session_id])
            except NoMoreQuestionsError:
                _finalize(conn, session_id, app.state.artifact)
                return RedirectResponse(url=f"/session/{session_id}/results", status_code=303)

            state.asked_question_ids.add(next_q["id"])
            state.topics[next_q["topic_id"]].questions_asked += 1
            topic_label = next(t["label"] for t in artifact["topics"]
                               if t["id"] == next_q["topic_id"])
            next_qnum = state.questions_answered + 1
            return templates.TemplateResponse(
                request=request, name="question_stage1.html",
                context={
                    "question": next_q, "session_id": session_id,
                    "topic_label": topic_label,
                    "qnum": next_qnum,
                    "qtotal": len(artifact["questions"]),
                    "code_blocks": _build_code_blocks(
                        Path(app.state.artifact["repo"]["root"]),
                        next_q.get("context", {}).get("files", []),
                    ),
                    "chip_labels": CHIP_LABELS,
                    "beads": _build_beads(state, next_qnum),
                },
            )
        finally:
            conn.close()

    @app.get("/session/{session_id}/results")
    async def results(session_id: str, request: Request):  # type: ignore[no-untyped-def]
        conn = open_db()
        try:
            row = conn.execute(
                "SELECT total_questions_shown, overall_score, overall_calibration "
                "FROM session WHERE session_id = ?",
                (session_id,),
            ).fetchone()
            if row is None:
                raise HTTPException(status_code=404, detail="session not found")
            qshown, overall_score, overall_calib = row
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
            topics: list[dict] = [  # type: ignore[type-arg]
                {
                    "id": r[0], "label": r[1], "score": r[2], "calibration": r[3],
                    "floor": r[4],
                    "avg_confidence": r[5] if r[5] is not None else 3.0,
                }
                for r in topic_rows
            ]
        finally:
            conn.close()

        for t in topics:
            t["abbr"] = (
                t["label"].split("/")[-1][:4]
                if "/" in t["label"] else t["label"][:4]
            ).strip()
            t["avg_confidence"] = float(t.get("avg_confidence", 3.0))
            t["verdict"] = _topic_verdict(
                score=float(t["score"]),
                calibration=float(t["calibration"]),
                floor=int(t.get("floor") or 0),
            )
            t["warn"] = t["avg_confidence"] >= 3.5 and float(t["score"]) < 0.4

        heatmap = _heatmap_grid(topics)
        topics_sorted = sorted(topics, key=lambda x: x["score"])  # worst first

        return templates.TemplateResponse(
            request=request, name="results.html",
            context={
                "qshown": qshown, "overall_score": overall_score or 0.0,
                "overall_calib": overall_calib or 0.0,
                "topics": topics_sorted,
                "heatmap": heatmap,
            },
        )

    return app
