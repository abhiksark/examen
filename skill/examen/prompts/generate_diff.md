# /examen:generate-diff

Generate a quiz scoped to recent changes.

## Inputs

- `--base BRANCH` (default `main`): the diff base.
- `--questions N` (default 10): question budget.

## Steps

1. Run `git diff --name-only <base>...HEAD` to get changed files.
2. If the changed-file set is empty, exit with:
   `Nothing to quiz on — diff against <base> is empty.`
3. For each changed file, call codegraph MCP tools:
   - `get_caller_tree` to learn upstream callers.
   - `get_impact_radius_tool` to compute blast radius for the changed symbols.
4. Call codegraph's community detection (Leiden) to get topic clusters that
   include the changed files. Pick the top 3–5 communities by overlap with the
   changed set. These become the artifact's `topics`.
5. For each topic, author:
   - 2–3 baseline questions (mix MC and blast_radius)
   - 2 drill questions at difficulty 1–2 with `weight: 0.5`
6. Validate the artifact against `artifact-schema.json`. If validation fails,
   fix and retry. Never write an invalid artifact.
7. Write to `.examen/quizzes/quiz-<uuid>.json` (use a fresh UUIDv7-style id).
8. Print: `Ready. Run: examen serve .examen/quizzes/quiz-<uuid>.json`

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
