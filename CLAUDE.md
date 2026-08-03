# AGENTS.md

Examen is a local-first Python application that generates and runs comprehension quizzes
for AI-assisted code. Keep the runner deterministic and offline, preserve the artifact
contract between the bundled Claude Code skill and the Python package, and protect stored
quiz history.

## Non-negotiable rules

- Preserve unrelated modified and untracked files; inspect the worktree before editing.
- Keep the runner free of LLM calls, telemetry, and outbound network requests. It binds to
  `127.0.0.1` by default; exposing another host must remain explicit.
- Treat `src/examen/artifact/schema.json` as the source schema. Keep its skill copy and the
  bundled example synchronized when either contract changes.
- Preserve normalized per-answer scores in `0..1`; question weights affect aggregates, not
  stored answer scores.
- Preserve current-question enforcement, duplicate-submit idempotency, and graceful handling
  of missing sessions or questions.
- Start every new non-empty Python file with its repository-relative path comment. Target
  Python 3.11+, Google Python Style, and Ruff's 100-character limit.
- Add or update tests with behavior changes and run the complete repository checks before
  landing code.
- Use scoped Conventional Commit messages and never add Claude attribution to commits.

## Task-specific guides

Read the smallest relevant set. Code changes normally require Development, Verification,
and Git workflow; artifact or generator changes also require Artifact and skill contracts;
releases require Release workflow.

- [Development rules](docs/agent-guides/development.md): architecture, runtime boundaries,
  UI, persistence, and editing conventions.
- [Verification rules](docs/agent-guides/verification.md): targeted tests, full gates, and
  manual checks.
- [Git workflow](docs/agent-guides/git-workflow.md): branches, commits, and pull requests.
- [Artifact and skill contracts](docs/agent-guides/artifact-and-skill.md): schema, semantic
  validation, mirrors, scoring, and generator changes.
- [Release workflow](docs/agent-guides/releases.md): versioning, distributions, tags, PyPI,
  and hosted-demo deployment.
