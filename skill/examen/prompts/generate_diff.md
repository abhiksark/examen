# /examen:generate-diff

Generate a quiz scoped to recent changes, biased toward the most important code
the diff touches.

## Inputs

- `--base BRANCH` (default `main`): the diff base.
- `--questions N` (default 10): question budget.

## Steps

1. **Freshness** (Hard rule 1): `list_graph_stats_tool`; build/update as needed,
   don't blind-rebuild.
2. `git diff --name-only <base>...HEAD` to get changed files. If empty, exit with:
   `Nothing to quiz on — diff against <base> is empty.`
3. **Orient on the change** with `detect_changes_tool(base="<base>")` (risk-scored,
   priority-ordered) and `get_affected_flows_tool(base="<base>")` (which critical
   paths the change touches). Drop tests and `.sql`.
4. **Rank importance among changed code** (Hard rule 2): combine the
   affected-flows criticality with `get_impact_radius_tool(changed_files=[…])`
   (blast radius of the changed files) and `get_knowledge_gaps_tool` (untested).
   For caller/callee context use
   `query_graph_tool(pattern="callers_of"|"callees_of", target=…)`.
5. **Topics**: `list_communities_tool`; pick the communities (source files,
   relabeled) with the largest overlap with the changed set; set
   `leiden_community_id`.
6. **Author** per `prompts/question_authoring.md`:
   - 2–3 baseline questions per topic (mix MC and blast_radius), weighted by
     importance.
   - 2 drill questions at difficulty 1–2 with `weight: 0.5`.
7. **Validate** against `artifact-schema.json`. Fix and retry on failure; never
   write an invalid artifact.
8. Write to `.examen/quizzes/quiz-<uuid>.json` (fresh UUIDv7-style id).
9. Print: `Ready. Run: examen serve` (and the full path form for older CLIs)

## Artifact fields specific to this mode

```json
"mode": {
  "kind": "diff",
  "params": { "base": "<base>", "since_commits": <count> }
}
```

## See also

- Shared rubric: `prompts/question_authoring.md`
- Schema: `artifact-schema.json`
- Worked example: `examples/example_quiz.json`
