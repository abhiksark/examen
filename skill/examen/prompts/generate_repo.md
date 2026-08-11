# /examen:generate-repo

Generate a quiz scoped to the whole repo, biased toward the **most important
code the user has not already mastered**.

## Inputs

- `--questions N` (default 15 for this mode; whole-repo deserves a bigger budget).

## Steps

1. **Freshness** (Hard rule 1): `list_graph_stats_tool` → `last_updated`. Missing
   graph → ask before `code-review-graph build`. Stale → `code-review-graph
   update`. Fresh → proceed; do not rebuild.
2. **Rank importance** (Hard rule 2), source-filtered (drop `tests/`, `test_*`,
   `.sql`; read both `file` and `file_path`):
   - `list_flows_tool(sort_by="criticality")` — most critical execution paths.
   - `get_hub_nodes_tool` — highest blast-radius symbols.
   - `get_knowledge_gaps_tool` — untested hotspots.
   The targets hitting two or three signals are the spine of the quiz.
3. **Subtract mastered** (Hard rule 5): run
   `examen revise --repo <repo-root> --limit 99`. Drop targets in topics already
   scored high; prefer never-quizzed or weak ones.
4. **Topics**: `list_communities_tool`; take each community's source files as a
   topic, relabel, set `leiden_community_id`. Drop test-dominated communities.
   Pick topics with the most important not-yet-mastered targets first.
5. **Author** baseline + drill questions per `prompts/question_authoring.md`,
   weighting by importance.
6. **Validate** against `artifact-schema.json` and write to
   `.examen/quizzes/quiz-<uuid>.json`.
7. Print: `Ready. Run: examen serve` (full path form optional for older CLIs).

## Artifact fields specific to this mode

```json
"mode": {
  "kind": "repo",
  "params": { "bias": "important_unmastered_first" }
}
```
