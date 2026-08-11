---
name: examen
description: >
  Generate a quiz artifact that tests the developer's comprehension of the most
  important code in a repo (or a diff/path). Use when the user asks to generate
  an examen quiz, /examen, /examen:generate-diff, /examen:generate-path,
  /examen:generate-repo, "quiz me on this diff", "quiz this path", or
  "examen serve" needs a new artifact. Works in Claude Code, Codex, and Grok
  Build. The artifact is consumed by the offline examen runner
  (`examen serve` or `examen serve <quiz.json>`).
---

# Examen — quiz generator skill

This skill produces a **quiz artifact** (a single JSON file) that the examen
Python runner consumes. The artifact must validate against
`artifact-schema.json` (vendored next to this SKILL.md).

The job is not to ask random questions. It is to find the **most important code
in the repo** — the code with the largest blast radius, on the most critical
execution paths, and least covered by tests — and check whether the developer
actually understands *that*. The code graph is how you find it; you do not
re-read the whole repo to guess.

## Agent compatibility

This skill is **agent-agnostic**. Install once for each tool you use:

```bash
examen skill install              # claude + codex + grok (default)
examen skill install --target claude
examen skill install --target codex
examen skill install --target grok
examen doctor                     # verifies skill locations + graph
```

| Agent | User skill path |
|-------|-----------------|
| Claude Code | `~/.claude/skills/examen` |
| Codex | `~/.codex/skills/examen` |
| Grok Build | `~/.grok/skills/examen` (also reads Claude path via compat) |

Triggers the user may use (all equivalent intent):

- `/examen:generate-diff`, `/examen:generate-path <path>`, `/examen:generate-repo`
- `/examen` with a mode described in natural language
- “Generate an examen quiz on this diff/path/repo”
- “Quiz me on what I just merged”

## When to invoke

- **diff** — quiz on git changes vs a base branch (default `main`)
- **path** — quiz on a directory or file path
- **repo** — quiz on the whole repository

`--questions N` controls the runner's total question budget. The generated
baseline pool has that many questions; pre-baked drills can replace remaining
baseline slots after a miss, but do not extend the budget. The default is 10
for `generate-diff` and `generate-path`, and 15 for `generate-repo`.

## Graph access: MCP preferred, CLI fallback

Prefer **code-review-graph MCP tools** when connected. If MCP is unavailable,
use the **CLI** (same facts; do not invent graph data).

### MCP tools (code-review-graph v2.3.x)

| You need | Call |
|---|---|
| Is the graph built & fresh? | `list_graph_stats_tool` (read `last_updated`); CLI `code-review-graph status` |
| Most-important targets | `list_flows_tool(sort_by="criticality")`, `get_hub_nodes_tool`, `get_knowledge_gaps_tool` |
| Topics (clusters) | `list_communities_tool`, `get_community_tool`, `get_architecture_overview_tool` |
| Blast-radius answer key | `get_impact_radius_tool(changed_files=[<file>], max_depth=2)` — **file-based** |
| Symbol relationships | `query_graph_tool(pattern=…, target=…)` — `callers_of`, `callees_of`, `imports_of`, `importers_of`, `children_of`, `tests_for`, `inheritors_of`, `file_summary` |
| Diff orientation | `detect_changes_tool`, `get_affected_flows_tool` |

### CLI fallbacks (no MCP)

Run from the **repo root**:

| You need | Shell |
|---|---|
| Freshness | `code-review-graph status` |
| Build / update | `code-review-graph build` (first time) or `code-review-graph update` |
| Blast radius | `code-review-graph impact --files <path> [--depth 2]` |
| Communities | `code-review-graph communities` |
| Flows | `code-review-graph flows` |
| Diff impact | `code-review-graph detect-changes` / `impact` with changed files from `git diff` |

Gotchas:

- Tools disagree on path fields: `file` vs `file_path` — read whichever is present.
- `get_impact_radius_tool` / CLI impact take **files**, not symbols.
- Graph DB is `.code-review-graph/graph.db` (not the empty `codegraph.db` placeholder).

## Hard rules

1. **Graph must be built and fresh — check, don't blind-rebuild.** If missing,
   ask before `code-review-graph build`. If stale, prefer `update`.
2. **Quiz the most important code (importance-first).** Intersection of critical
   flow, high blast radius, under-tested — **filter out** `tests/`, `test_*`,
   `.sql`. Raw degree alone is a trap.
3. **Blast-radius answer keys come from the graph.** Record the exact tool/CLI
   call in `verification.queries` with `source: "codegraph"`. Otherwise
   `source: "llm_projected"`.
4. **Weight by importance:** `1.0` ordinary, up to `2.5` hub+critical+untested,
   `0.5` drills.
5. **Don't re-quiz what they already know.** Best-effort:
   `examen revise` (from repo root) or `examen revise --repo <root> --limit 99`.
6. **Topics from communities** (source files; human 1–3 word labels).
7. **Do NOT emit `predict_output`.** Schema rejects it.
8. **Default blast_radius scoring: `jaccard`.**
9. **Validate against `artifact-schema.json`** before writing. Prefer
   `examen validate <path>` after writing. Never leave an invalid artifact.

## Mode-specific prompts

- `generate-diff` → load `prompts/generate_diff.md`
- `generate-path` → load `prompts/generate_path.md`
- `generate-repo` → load `prompts/generate_repo.md`

All three share `prompts/question_authoring.md` for the per-question rubric.

## Output

Write the artifact to `.examen/quizzes/quiz-<uuid>.json` in the **repo root**.
Then print **exactly** (prefer path-free serve now that the CLI finds the latest):

```
Ready. Run: examen serve
```

If the user is on an older CLI, also print the full path form:

```
examen serve .examen/quizzes/quiz-<uuid>.json
```

Optionally run `examen validate .examen/quizzes/quiz-<uuid>.json` and fix until OK.

## Versioning

- `generator.model` = the model you are running on (e.g. `claude-opus-4`, `gpt-5`, `grok-4`)
- `generator.codegraph_version` = `code-review-graph --version`
- `generator.skill_version` = `0.3.1` (this bundled skill version)
- `schema_version` = `1` (integer)
