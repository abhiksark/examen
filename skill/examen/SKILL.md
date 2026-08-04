---
name: examen
description: Generate a quiz artifact that tests the developer's comprehension of the most important code in a repo (or a diff/path). Use when the user asks /examen:generate-diff, /examen:generate-path <path>, or /examen:generate-repo. The artifact is consumed by the examen Python runner (`examen serve <quiz.json>`).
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

## When to invoke

- `/examen:generate-diff [--questions N] [--base BRANCH]`
- `/examen:generate-path <path> [--questions N]`
- `/examen:generate-repo [--questions N]`

`--questions` controls the runner's total question budget. The generated
baseline pool has that many questions; pre-baked drills can replace remaining
baseline slots after a miss, but do not extend the budget. The default is 10
for `generate-diff` and `generate-path`, and 15 for `generate-repo`.

## The graph tools (code-review-graph v2.3.x, MCP)

These are the real tool names. Do not invent others.

| You need | Call |
|---|---|
| Is the graph built & fresh? | `list_graph_stats_tool` (read `last_updated`); CLI `code-review-graph status` |
| Most-important targets | `list_flows_tool(sort_by="criticality")`, `get_hub_nodes_tool`, `get_knowledge_gaps_tool` |
| Topics (clusters) | `list_communities_tool`, `get_community_tool`, `get_architecture_overview_tool` |
| Blast-radius answer key | `get_impact_radius_tool(changed_files=[<file>], max_depth=2)` — **file-based, not symbol-based** |
| Symbol relationships | `query_graph_tool(pattern=…, target=…)` — patterns: `callers_of`, `callees_of`, `imports_of`, `importers_of`, `children_of`, `tests_for`, `inheritors_of`, `file_summary` |
| Diff orientation | `detect_changes_tool`, `get_affected_flows_tool` |

Two gotchas:
- Tools disagree on the path field: `get_hub_nodes_tool` returns `file`,
  `query_graph_tool` returns `file_path`. Read whichever is present.
- `get_impact_radius_tool` takes **`changed_files` (a list of paths)**. There is
  no `symbol` argument.

## Hard rules

1. **Graph must be built and fresh — check, don't blind-rebuild.** Look for
   `.code-review-graph/graph.db` (NOT `codegraph.db`, which is a 0-byte
   placeholder). Call `list_graph_stats_tool` for `last_updated`. If the graph is
   missing, ask the user before running `code-review-graph build`. If it exists
   but is stale relative to the working tree, run `code-review-graph update`
   (incremental) — never a full `build` when an update will do.
2. **Quiz the most important code (importance-first).** Build the target set from
   the intersection of three graph signals, **filtered to source** (drop any path
   under `tests/`, basename `test_*`, or ending `.sql`):
   - on a **critical flow** — `list_flows_tool(sort_by="criticality")`
   - high **blast radius** — `get_impact_radius_tool` / `get_hub_nodes_tool`
   - **under-tested** — `get_knowledge_gaps_tool` (untested_hotspots)
   A symbol that scores on two or three of these is a prime target. Raw degree
   alone is a trap (a logging util can be high-degree but trivial) — confirm the
   centrality reflects real conceptual importance before authoring.
3. **Blast-radius answer keys come from the graph, not from you.** A
   `blast_radius` question's `correct_set` MUST be derived from a
   `get_impact_radius_tool(changed_files=[…])` call, and the exact call recorded
   in `verification.queries` with `source: "codegraph"`. If you author an answer
   the graph cannot ground, set `verification.source: "llm_projected"` — do not
   claim codegraph provenance you do not have.
4. **Weight by importance.** Set each question's `weight` proportional to how
   important its target is: `1.0` for ordinary baseline questions, up to `2.5`
   for top-importance targets (hub + critical-flow + untested), `0.5` for drills.
   The runner uses `weight` when aggregating raw accuracy, calibration quality,
   and confidence bias, so this makes the result measure comprehension of what
   actually matters without changing normalized per-answer values.
5. **Don't re-quiz what they already know.** Run
   `examen revise --repo <repo-root> --limit 99` to get every scored topic
   worst-first from the user's history. Prefer targets that are never-quizzed or
   weak; skip topics with already-high accuracy. (Best-effort — topic renames break
   continuity.)
6. **Topics come from communities.** Use `list_communities_tool`; take each
   community's source files as `topics[].files` (drop test-dominated
   communities). Relabel each with a 1–3 word human label from the dominant
   module; record the community id in `leiden_community_id`.
7. **Do NOT emit `predict_output` questions.** The schema rejects them because
   the runner cannot grade them safely without a sandbox.
8. **Use Jaccard blast-radius scoring by default.** The runner also supports
   `exact`, but use it only for an intentionally all-or-nothing question. The
   shared authoring rubric defaults generated questions to `jaccard` so a
   partially correct set receives partial credit.
9. **Validate against `artifact-schema.json`** before writing. Never write an
   invalid artifact.

## Mode-specific prompts

- `generate-diff` → load `prompts/generate_diff.md`
- `generate-path` → load `prompts/generate_path.md`
- `generate-repo` → load `prompts/generate_repo.md`

All three share `prompts/question_authoring.md` for the per-question rubric.

## Output

Write the artifact to `.examen/quizzes/quiz-<uuid>.json` in the repo root.
Print:

```
Ready. Run: examen serve .examen/quizzes/quiz-<uuid>.json
```

## Versioning

- `generator.model` = the model you are running on (e.g. `claude-opus-4-8`)
- `generator.codegraph_version` = what `code-review-graph --version` returns
- `generator.skill_version` = `0.3.1` (this bundled skill version)
- `schema_version` = `1` (integer)
