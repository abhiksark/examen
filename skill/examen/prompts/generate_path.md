# /examen:generate-path

Generate a quiz scoped to a directory or file path the user picks, biased toward
the most important code under that path.

## Inputs

- `<path>` (required, positional): directory or file inside the repo.
- `--questions N` (default 10).

## Steps

1. **Freshness** (Hard rule 1): `list_graph_stats_tool`; build/update as needed,
   don't blind-rebuild.
2. **Enumerate the path's source files** with `git ls-files <path>` (or
   `query_graph_tool(pattern="file_summary", target="<file>")` per file). Drop
   tests and `.sql`. If the resolved set is empty, exit with:
   `No files found under <path>.`
3. **Rank importance within the path** (Hard rule 2): restrict the importance
   signals to files in the resolved set —
   `list_flows_tool(sort_by="criticality")` (keep flows that touch the path),
   `get_hub_nodes_tool`, `get_knowledge_gaps_tool`. For blast-radius keys use
   `get_impact_radius_tool(changed_files=[<file>])`; for relationships use
   `query_graph_tool(pattern="callers_of"|"callees_of"|…, target=…)`.
4. **Topics**: `list_communities_tool`, keep communities overlapping the path,
   relabel, set `leiden_community_id`.
5. **Author** baseline + drill questions per `prompts/question_authoring.md`,
   weighting by importance.
6. **Validate** against `artifact-schema.json` and write to
   `.examen/quizzes/quiz-<uuid>.json`.
7. Print: `Ready. Run: examen serve` (full path form optional for older CLIs).

## Artifact fields specific to this mode

```json
"mode": {
  "kind": "path",
  "params": { "path": "<path>" }
}
```
