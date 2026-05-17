# src/examen/cli.py
"""Command-line entrypoint for examen."""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import socket
import webbrowser
from datetime import UTC, datetime, timedelta
from pathlib import Path

import click
import uvicorn

from examen import __version__
from examen.serve import build_app
from examen.store.schema import open_db as _open_db


def _pick_port(preferred: int) -> int:
    """Bind preferred; if taken, return next free."""
    try:
        with socket.socket() as s:
            s.bind(("127.0.0.1", preferred))
            return preferred
    except OSError:
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            return int(s.getsockname()[1])


@click.group()
@click.version_option(version=__version__, prog_name="examen")
def main() -> None:
    """Examen — self-administered comprehension quiz for AI-assisted code."""


@main.command()
@click.argument("artifact", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--port", default=8780, type=int, help="Port to bind (default 8780).")
@click.option(
    "--history-db",
    default=lambda: Path.home() / ".examen" / "history.db",
    type=click.Path(path_type=Path),
    help="Path to the longitudinal history SQLite db.",
)
@click.option("--no-browser", is_flag=True, help="Do not auto-open the browser.")
@click.option(
    "--ephemeral",
    is_flag=True,
    default=False,
    help=(
        "Use an in-memory SQLite database; do not persist across restarts. "
        "Intended for hosted demos."
    ),
)
def serve(artifact: Path, port: int, history_db: Path, no_browser: bool, ephemeral: bool) -> None:
    """Open the quiz UI in a browser for ARTIFACT (a quiz JSON file)."""
    chosen_port = _pick_port(port)
    if chosen_port != port:
        click.echo(f"Port {port} taken, using {chosen_port}", err=True)

    url = f"http://127.0.0.1:{chosen_port}/start"
    click.echo(f"Examen running at: {url}")

    if not no_browser:
        with contextlib.suppress(webbrowser.Error):
            webbrowser.open(url)

    app = build_app(
        artifact_path=artifact,
        history_db_path=None if ephemeral else history_db,
        ephemeral=ephemeral,
    )
    uvicorn.run(app, host="127.0.0.1", port=chosen_port, log_level="info")


@main.command()
def generate() -> None:
    """Stub: quiz generation lives in the Claude Code skill, not the CLI."""
    click.echo(
        "Quiz generation is not available in the CLI.\n"
        "Run one of these inside Claude Code:\n"
        "  /examen:generate-diff [--questions N] [--base BRANCH]\n"
        "  /examen:generate-path <path> [--questions N]\n"
        "  /examen:generate-repo [--questions N]\n",
        err=True,
    )
    raise SystemExit(2)


def _print_sessions(rows: list[tuple[object, ...]], repo_name: str) -> None:
    click.echo(f"\n{repo_name}")
    click.echo("-" * len(repo_name))
    if not rows:
        click.echo("  (no sessions)")
        return
    for sid, started, completed, score, calib, qcount in rows:
        status = "✓" if completed else "…"
        score_str = f"{score:.2f}" if score is not None else "—"
        calib_str = f"{calib:+.2f}" if calib is not None else "—"
        click.echo(
            f"  {status} {sid}  {started}  "
            f"score={score_str}  cal={calib_str}  q={qcount or '?'}"
        )


@main.command()
@click.option(
    "--history-db",
    default=lambda: Path.home() / ".examen" / "history.db",
    type=click.Path(path_type=Path),
)
@click.option("--repo", "repo_path", default=None, help="Filter by repo canonical path.")
def history(history_db: Path, repo_path: str | None) -> None:
    """List recent quiz sessions across repos (or one repo with --repo)."""
    conn = _open_db(history_db)
    try:
        if repo_path:
            row = conn.execute(
                "SELECT repo_id, display_name FROM repo WHERE canonical_path = ?",
                (repo_path,),
            ).fetchone()
            if row is None:
                click.echo(f"No sessions for repo: {repo_path}")
                return
            repo_id, display = row
            rows = conn.execute(
                "SELECT session_id, started_at, completed_at, overall_score, "
                "overall_calibration, total_questions_shown "
                "FROM session WHERE repo_id = ? ORDER BY started_at DESC LIMIT 20",
                (repo_id,),
            ).fetchall()
            _print_sessions(rows, display)
        else:
            repos = conn.execute(
                "SELECT repo_id, canonical_path, display_name FROM repo ORDER BY display_name"
            ).fetchall()
            if not repos:
                click.echo("No sessions yet.")
                return
            for rid, _, name in repos:
                rows = conn.execute(
                    "SELECT session_id, started_at, completed_at, overall_score, "
                    "overall_calibration, total_questions_shown "
                    "FROM session WHERE repo_id = ? ORDER BY started_at DESC LIMIT 5",
                    (rid,),
                ).fetchall()
                _print_sessions(rows, name)
    finally:
        conn.close()


@main.command()
@click.option(
    "--history-db",
    default=lambda: Path.home() / ".examen" / "history.db",
    type=click.Path(path_type=Path),
)
@click.option("--repo", "repo_path", required=True, help="Repo canonical path.")
@click.option("--topic", default=None, help="Filter to a single topic label.")
def trend(history_db: Path, repo_path: str, topic: str | None) -> None:
    """ASCII trend chart of overall (or per-topic) score over time."""
    conn = _open_db(history_db)
    try:
        row = conn.execute(
            "SELECT repo_id FROM repo WHERE canonical_path = ?", (repo_path,),
        ).fetchone()
        if row is None:
            click.echo(f"No data for repo: {repo_path}")
            return
        repo_id = row[0]

        if topic:
            rows = conn.execute(
                """
                SELECT s.generated_at, ts.topic_score
                FROM topic_session ts
                JOIN session s USING(session_id)
                JOIN topic t USING(topic_id)
                WHERE t.repo_id = ? AND t.current_label = ?
                ORDER BY s.generated_at
                """,
                (repo_id, topic),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT generated_at, overall_score FROM session "
                "WHERE repo_id = ? AND overall_score IS NOT NULL ORDER BY generated_at",
                (repo_id,),
            ).fetchall()

        if not rows:
            click.echo("No data points.")
            return

        for ts_str, score in rows:
            bar = "█" * int(round(score * 20))
            click.echo(f"  {ts_str}  {score:.2f}  {bar}")
    finally:
        conn.close()


_DURATION_RE = re.compile(r"^(\d+)(d|w|mo|y)$")


def _parse_duration(s: str) -> timedelta:
    m = _DURATION_RE.match(s.strip().lower())
    if not m:
        raise click.BadParameter(
            f"--older-than must look like 30d, 6w, 6mo, 1y; got {s}"
        )
    n = int(m.group(1))
    unit = m.group(2)
    days = {"d": n, "w": n * 7, "mo": n * 30, "y": n * 365}[unit]
    return timedelta(days=days)


@main.command()
@click.option(
    "--history-db",
    default=lambda: Path.home() / ".examen" / "history.db",
    type=click.Path(path_type=Path),
)
@click.option("--older-than", required=True, help="Duration like 30d, 6w, 6mo, 1y.")
@click.option("--yes", is_flag=True, help="Skip confirmation prompt.")
def prune(history_db: Path, older_than: str, yes: bool) -> None:
    """Delete completed sessions older than the given duration."""
    cutoff = datetime.now(UTC) - _parse_duration(older_than)
    cutoff_iso = cutoff.isoformat(timespec="seconds")
    conn = _open_db(history_db)
    try:
        count = conn.execute(
            "SELECT COUNT(*) FROM session "
            "WHERE started_at < ? AND completed_at IS NOT NULL",
            (cutoff_iso,),
        ).fetchone()[0]
        if count == 0:
            click.echo("Nothing to prune.")
            return
        if not yes and not click.confirm(f"Delete {count} sessions older than {older_than}?"):
            click.echo("Aborted.")
            return
        ids = [
            r[0]
            for r in conn.execute(
                "SELECT session_id FROM session "
                "WHERE started_at < ? AND completed_at IS NOT NULL",
                (cutoff_iso,),
            ).fetchall()
        ]
        placeholders = ",".join("?" * len(ids))
        conn.execute(f"DELETE FROM answer WHERE session_id IN ({placeholders})", ids)
        conn.execute(
            f"DELETE FROM topic_session WHERE session_id IN ({placeholders})", ids
        )
        conn.execute(f"DELETE FROM session WHERE session_id IN ({placeholders})", ids)
        click.echo(f"Pruned {count} sessions.")
    finally:
        conn.close()


@main.group()
def skill() -> None:
    """Manage the Claude Code skill bundle."""


@skill.command("install")
@click.option(
    "--dest",
    default=lambda: Path.home() / ".claude" / "skills",
    type=click.Path(path_type=Path),
    help="Destination directory (default ~/.claude/skills).",
)
def skill_install(dest: Path) -> None:
    """Copy the examen skill bundle to ~/.claude/skills/examen."""
    src_root_env = os.environ.get("EXAMEN_SKILL_SOURCE")
    if src_root_env:
        src = Path(src_root_env)
    else:
        repo_skill = Path(__file__).resolve().parents[2] / "skill" / "examen"
        src = repo_skill
    if not src.exists():
        click.echo(f"Skill source not found at {src}", err=True)
        raise SystemExit(2)
    target = dest / "examen"
    if target.exists():
        if not click.confirm(f"{target} already exists. Overwrite?"):
            click.echo("Aborted.")
            return
        shutil.rmtree(target)
    shutil.copytree(src, target)
    click.echo(f"Installed examen skill to {target}")


if __name__ == "__main__":
    main()
