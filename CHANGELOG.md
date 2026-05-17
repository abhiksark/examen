# Changelog

## Launched on Product Hunt

- Examen launched publicly on Product Hunt on YYYY-MM-DD.
  See `docs/superpowers/specs/2026-05-17-product-hunt-launch-design.md`
  for the launch plan and `docs/superpowers/retros/<date>-ph-launch-retro.md`
  for the post-mortem (once filled in).

## [0.2.0] — 2026-05-17

### Changed
- Runner UI rewritten: light + dark themes, labeled confidence chips,
  stacked code-then-confidence layout, fade-through stage transitions,
  bead-row progress, two-channel heatmap on results.
- Code context is now actually loaded from the repo and rendered with
  light syntax highlighting (Python only).
- Keyboard shortcuts: 1-5 selects confidence chip, Enter advances.

### Added
- `_load_code_context`, `_highlight_python`, `_topic_verdict`,
  `_heatmap_grid` helpers in `serve.py`.
- `theme-bootstrap.js` (no-FOUC theme hydration), `keyboard.js`.
- Component partials: `_chip.html`, `_bead_row.html`, `_code_block.html`,
  `_heatmap.html`, `_topic_card.html`, `_theme_toggle.html`.

### Internal
- 41 new test functions across `tests/unit/` (code context, syntax,
  verdict, heatmap binning) and `tests/smoke/` (per-screen HTML
  contracts).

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
