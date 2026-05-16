# Changelog

## [0.1.0] — 2026-05-17

Initial release.

### Added
- Quiz artifact JSON Schema v1 (MC + blast-radius question types).
- Runner: FastAPI + htmx browser UI, confidence-locked Brier scoring,
  two-channel heatmap, longitudinal SQLite store with topic stability via
  Jaccard matching.
- CLI: `examen serve`, `history`, `trend`, `prune`, `skill install`.
- Claude Code skill: `generate-diff`, `generate-path`, `generate-repo`
  modes, grounded in `code-review-graph` MCP tools.
- Codegraph-backed answer key verification with drift detection.

### Not yet
- `predict_output` question type (requires sandbox; v2).
- Cross-repo dashboard UI.
- Team / multi-user mode.
- Real `code-review-graph` schema reconciliation (currently uses defensive
  fallback; see `docs/codegraph-schema-notes.md`).
