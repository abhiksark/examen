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
from examen.artifact.loader import ArtifactLoadError, load_artifact
from examen.doctor import doctor_exit_code, format_doctor_report, run_doctor
from examen.paths import QuizNotFoundError, find_latest_quiz, resolve_repo_path
from examen.serve import build_app
from examen.store import queries
from examen.store.schema import open_db as _open_db

# Every history-touching command takes the same db-path option; declare once.
_history_db_option = click.option(
    "--history-db",
    default=lambda: Path.home() / ".examen" / "history.db",
    type=click.Path(path_type=Path),
    help="Path to the longitudinal history SQLite db.",
)

_repo_option = click.option(
    "--repo",
    "repo_path",
    default=None,
    help=(
        "Repo path for history lookups (default: current directory). "
        "`.` and relative paths are resolved to an absolute path."
    ),
)


def _pick_port(preferred: int, host: str = "127.0.0.1") -> int:
    """Bind preferred on host; if taken, return next free."""
    try:
        with socket.socket() as s:
            s.bind((host, preferred))
            return preferred
    except OSError:
        with socket.socket() as s:
            s.bind((host, 0))
            return int(s.getsockname()[1])


@click.group()
@click.version_option(version=__version__, prog_name="examen")
def main() -> None:
    """Examen — self-administered comprehension quiz for AI-assisted code."""


@main.command()
@click.argument(
    "artifact",
    required=False,
    type=click.Path(exists=True, dir_okay=False, path_type=Path),
)
@click.option("--port", default=8780, type=int, help="Port to bind (default 8780).")
@click.option(
    "--host",
    default="127.0.0.1",
    help=(
        "Address to bind (default 127.0.0.1, local-only). Use 0.0.0.0 to expose "
        "on all interfaces, e.g. inside a container."
    ),
)
@_history_db_option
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
@click.option(
    "--quiz-dir",
    default=None,
    type=click.Path(path_type=Path),
    help="When ARTIFACT is omitted, find the newest quiz-*.json in this directory.",
)
def serve(
    artifact: Path | None,
    port: int,
    host: str,
    history_db: Path,
    no_browser: bool,
    ephemeral: bool,
    quiz_dir: Path | None,
) -> None:
    """Open the quiz UI in a browser for ARTIFACT (a quiz JSON file).

    If ARTIFACT is omitted, serves the newest quiz-*.json under
    .examen/quizzes/ in the current directory (or --quiz-dir).
    """
    if artifact is None:
        try:
            artifact = find_latest_quiz(quiz_dir=quiz_dir)
        except QuizNotFoundError as e:
            click.echo(str(e), err=True)
            raise SystemExit(1) from None
        click.echo(f"Using latest quiz: {artifact}", err=True)

    chosen_port = _pick_port(port, host)
    if chosen_port != port:
        click.echo(f"Port {port} taken, using {chosen_port}", err=True)

    # 0.0.0.0/:: aren't browseable addresses; point the user at localhost.
    display_host = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    url = f"http://{display_host}:{chosen_port}/start"
    click.echo(f"Examen running at: {url}")

    if not no_browser:
        with contextlib.suppress(webbrowser.Error):
            webbrowser.open(url)

    app = build_app(
        artifact_path=artifact,
        history_db_path=None if ephemeral else history_db,
        ephemeral=ephemeral,
    )
    uvicorn.run(app, host=host, port=chosen_port, log_level="info")


@main.command()
@click.argument("artifact", type=click.Path(exists=True, dir_okay=False, path_type=Path))
def validate(artifact: Path) -> None:
    """Validate a quiz ARTIFACT against the schema without serving it.

    Catches malformed or stale generator output before you sit down to a quiz:
    schema violations, unsupported schema_version, and topic cross-reference
    errors. Exits non-zero on any problem.
    """
    try:
        art = load_artifact(artifact)
    except ArtifactLoadError as e:
        click.echo(f"INVALID: {e}", err=True)
        raise SystemExit(1) from None

    n_topics = len(art["topics"])
    n_baseline = len(art["questions"])
    n_drill = sum(len(qs) for qs in art["drill_questions"].values())
    types = sorted({q["type"] for q in art["questions"]})
    click.echo(
        f"OK: {artifact.name} — {n_baseline} questions "
        f"({n_drill} drills) across {n_topics} topics; types: {', '.join(types)}"
    )


@main.command()
def generate() -> None:
    """Stub: quiz generation lives in the agent skill, not the CLI process."""
    click.echo(
        "Quiz generation runs in your coding agent (Claude Code, Codex, or Grok Build),\n"
        "not inside this CLI. Install the skill, then ask the agent to generate:\n"
        "  examen skill install\n"
        "  examen doctor\n"
        "In the agent:\n"
        "  /examen:generate-diff [--questions N] [--base BRANCH]\n"
        "  /examen:generate-path <path> [--questions N]\n"
        "  /examen:generate-repo [--questions N]\n"
        "  (or: \"generate an examen quiz on this diff\")\n"
        "Then: examen serve\n",
        err=True,
    )
    raise SystemExit(2)


def _print_sessions(rows: list[queries.SessionSummaryRow], repo_name: str) -> None:
    click.echo(f"\n{repo_name}")
    click.echo("-" * len(repo_name))
    if not rows:
        click.echo("  (no sessions)")
        return
    for sid, started, completed, accuracy, calibration_score, bias, qcount in rows:
        status = "✓" if completed else "…"
        accuracy_str = f"{accuracy:.2f}" if accuracy is not None else "—"
        calibration_str = (
            f"{calibration_score:.2f}" if calibration_score is not None else "—"
        )
        bias_str = f"{bias:+.2f}" if bias is not None else "—"
        click.echo(
            f"  {status} {sid}  {started}  "
            f"accuracy={accuracy_str}  calibration={calibration_str}  "
            f"bias={bias_str}  q={qcount or '?'}"
        )


@main.command()
@_history_db_option
@_repo_option
def history(history_db: Path, repo_path: str | None) -> None:
    """List recent quiz sessions across repos (or one repo with --repo).

    When --repo is omitted, lists a few sessions per repo. Pass --repo . to
    filter to the current directory's absolute path.
    """
    conn = _open_db(history_db)
    try:
        if repo_path is not None:
            resolved = resolve_repo_path(repo_path)
            found = queries.repo_by_path(conn, resolved)
            if found is None:
                click.echo(f"No sessions for repo: {resolved}")
                return
            repo_id, display = found
            _print_sessions(
                queries.recent_sessions(conn, repo_id=repo_id, limit=20), display,
            )
        else:
            repos = queries.list_repos(conn)
            if not repos:
                click.echo("No sessions yet.")
                return
            for rid, _, name in repos:
                _print_sessions(
                    queries.recent_sessions(conn, repo_id=rid, limit=5), name,
                )
    finally:
        conn.close()


@main.command()
@_history_db_option
@click.option(
    "--repo",
    "repo_path",
    default=None,
    help="Repo path (default: current directory).",
)
@click.option("--topic", default=None, help="Filter to a single topic label.")
def trend(history_db: Path, repo_path: str | None, topic: str | None) -> None:
    """ASCII trend chart of overall (or per-topic) accuracy over time."""
    resolved = resolve_repo_path(repo_path)
    conn = _open_db(history_db)
    try:
        found = queries.repo_by_path(conn, resolved)
        if found is None:
            click.echo(f"No data for repo: {resolved}")
            return
        repo_id, _ = found

        rows = queries.score_trend(conn, repo_id=repo_id, topic_label=topic)
        if not rows:
            click.echo("No data points.")
            return

        for ts_str, accuracy in rows:
            bar = "█" * round(accuracy * 20)
            click.echo(f"  {ts_str}  {accuracy:.2f}  {bar}")
    finally:
        conn.close()


def _calib_flag(calibration: float) -> str:
    """Short annotation for a topic's calibration. Positive = overconfident."""
    if calibration >= 0.1:
        return "  (confidently wrong — re-read carefully)"
    if calibration <= -0.2:
        return "  (you knew more than you committed to)"
    return ""


def _suggest_generate_command(files: list[str], questions: int | None) -> str:
    """Build a ready-to-paste Claude Code generate command targeting `files`.

    Narrows to the deepest directory shared by the weak topics' files; falls
    back to whole-repo generation when they span the repo root.
    """
    dirs = [os.path.dirname(f) or "." for f in files if f]
    prefix = ""
    if dirs:
        try:
            prefix = os.path.commonpath(dirs)
        except ValueError:  # mixed absolute/relative paths — can't narrow safely
            prefix = ""
    suffix = f" --questions {questions}" if questions else ""
    if prefix in ("", "."):
        return f"/examen:generate-repo{suffix}"
    return f"/examen:generate-path {prefix}{suffix}"


@main.command()
@_history_db_option
@click.option(
    "--repo",
    "repo_path",
    default=None,
    help="Repo path (default: current directory).",
)
@click.option("--limit", default=3, type=int, help="Number of weak topics to target.")
@click.option(
    "--questions", default=None, type=int, help="Pass through to the generator command."
)
def revise(
    history_db: Path, repo_path: str | None, limit: int, questions: int | None,
) -> None:
    """Surface a repo's weakest topics and print a command to re-quiz them.

    Ranks topics by raw accuracy (worst first) from your history and prints a
    ready-to-paste Claude Code command that regenerates a quiz focused on those
    topics' files. The runner never calls an LLM; generation stays in the skill.

    Defaults to the current directory so `examen revise` works from a repo root.
    """
    resolved = resolve_repo_path(repo_path)
    conn = _open_db(history_db)
    try:
        found = queries.repo_by_path(conn, resolved)
        if found is None:
            click.echo(f"No history for repo: {resolved}. Take a quiz first.")
            return
        repo_id, display = found
        weak = queries.weakest_topics(conn, repo_id=repo_id, limit=limit)
        if not weak:
            click.echo(f"No scored topics yet for {display}. Take a quiz first.")
            return
        click.echo(f"\nWeakest topics in {display} (worst first):")
        files: list[str] = []
        for label, accuracy, bias, topic_files in weak:
            click.echo(f"  {accuracy:.2f}  {label}{_calib_flag(bias)}")
            files.extend(topic_files)
        click.echo(
            "\nTo drill these, paste into Claude Code / Codex / Grok Build "
            "from your repo root:"
        )
        click.echo(f"  {_suggest_generate_command(files, questions)}")
        click.echo("  (or: generate an examen quiz on those paths)\n")
    finally:
        conn.close()


@main.command()
@click.option(
    "--repo",
    "repo_path",
    default=None,
    type=click.Path(path_type=Path),
    help="Repo root to check for graph.db (default: current directory).",
)
def doctor(repo_path: Path | None) -> None:
    """Check that the local environment can run the post-merge quiz ritual."""
    root = Path(repo_path).expanduser().resolve() if repo_path is not None else Path.cwd()
    checks = run_doctor(root)
    click.echo(format_doctor_report(checks), nl=False)
    raise SystemExit(doctor_exit_code(checks))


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
@_history_db_option
@click.option("--older-than", required=True, help="Duration like 30d, 6w, 6mo, 1y.")
@click.option("--yes", is_flag=True, help="Skip confirmation prompt.")
def prune(history_db: Path, older_than: str, yes: bool) -> None:
    """Delete completed and abandoned sessions older than the given duration."""
    cutoff = datetime.now(UTC) - _parse_duration(older_than)
    cutoff_iso = cutoff.isoformat(timespec="seconds")
    conn = _open_db(history_db)
    try:
        completed_ids = queries.completed_sessions_before(conn, cutoff_iso=cutoff_iso)
        abandoned_ids = queries.abandoned_sessions_before(conn, cutoff_iso=cutoff_iso)
        ids = sorted({*completed_ids, *abandoned_ids})
        if not ids:
            click.echo("Nothing to prune.")
            return
        if not yes and not click.confirm(
            f"Delete {len(ids)} sessions older than {older_than} "
            f"({len(abandoned_ids)} unfinished)?"
        ):
            click.echo("Aborted.")
            return
        conn.execute("BEGIN IMMEDIATE")
        try:
            completed_ids = queries.completed_sessions_before(
                conn,
                cutoff_iso=cutoff_iso,
            )
            abandoned_ids = queries.abandoned_sessions_before(
                conn,
                cutoff_iso=cutoff_iso,
            )
            locked_ids = sorted({*completed_ids, *abandoned_ids})
            queries.delete_sessions(conn, locked_ids)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        click.echo(f"Pruned {len(locked_ids)} sessions.")
    finally:
        conn.close()


@main.group()
def skill() -> None:
    """Manage the examen generator skill (Claude Code, Codex, Grok Build)."""


@skill.command("install")
@click.option(
    "--target",
    "target_spec",
    default="all",
    help=(
        "Where to install: all (default), or comma-separated "
        "claude,codex,grok."
    ),
)
@click.option(
    "--dest",
    default=None,
    type=click.Path(path_type=Path),
    help=(
        "Legacy: install only under this skills parent "
        "(e.g. ~/.claude/skills). Ignores --target."
    ),
)
@click.option(
    "--yes",
    is_flag=True,
    help="Overwrite existing installs without prompting.",
)
def skill_install(target_spec: str, dest: Path | None, yes: bool) -> None:
    """Install the generator skill for coding agents.

    Default installs to Claude Code, Codex, and Grok Build user skill dirs so
    the same quiz skill works across agents. Graph access is via
    code-review-graph (MCP or CLI).
    """
    from examen.skill_install import (
        install_skill_bundle,
        resolve_targets,
        skill_source,
    )

    src = skill_source()
    if src is None or not src.exists():
        click.echo(
            "Skill bundle not found. Reinstall examen, or set "
            "EXAMEN_SKILL_SOURCE to the skill/examen directory.",
            err=True,
        )
        raise SystemExit(2)

    if dest is not None:
        # Legacy single-dest path (tests + power users).
        target = dest / "examen"
        if target.exists():
            if not yes and not click.confirm(f"{target} already exists. Overwrite?"):
                click.echo("Aborted.")
                return
            shutil.rmtree(target)
        dest.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, target)
        click.echo(f"Installed examen skill to {target}")
        return

    try:
        targets = resolve_targets(target_spec)
    except ValueError as exc:
        click.echo(str(exc), err=True)
        raise SystemExit(2) from None

    def _confirm(path: Path) -> bool:
        if yes:
            return True
        return bool(click.confirm(f"{path} already exists. Overwrite?"))

    results = install_skill_bundle(
        targets=targets,
        source=src,
        force=yes,
        confirm_overwrite=None if yes else _confirm,
    )
    if any(r.status == "missing_source" for r in results):
        click.echo("Skill bundle not found.", err=True)
        raise SystemExit(2)

    for result in results:
        if result.status == "skipped":
            click.echo(f"Skipped {result.target}: {result.path}")
        else:
            click.echo(f"{result.status.capitalize()} ({result.target}): {result.path}")

    click.echo(
        "\nNext: examen doctor\n"
        "In Claude Code / Codex / Grok Build: generate an examen quiz "
        "(e.g. /examen:generate-diff), then: examen serve"
    )


if __name__ == "__main__":
    main()
