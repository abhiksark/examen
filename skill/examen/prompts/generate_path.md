# /examen:generate-path

Generate a quiz scoped to a directory or file path the user picks.

## Inputs

- `<path>` (required, positional): directory or file inside the repo.
- `--questions N` (default 10).

## Steps

1. Resolve `<path>` and enumerate files under it via `codegraph_files`.
2. If the resolved file set is empty, exit with:
   `No files found under <path>.`
3. For symbols in the resolved set, gather `get_caller_tree` and
   `get_impact_radius_tool` results.
4. Run Leiden community detection on the call graph restricted to the resolved
   files. Take the resulting communities as topics.
5. Author baseline + drill questions per the shared rubric.
6. Validate against `artifact-schema.json` and write to
   `.examen/quizzes/quiz-<uuid>.json`.
7. Print the `examen serve` command.

## Artifact fields specific to this mode

```json
"mode": {
  "kind": "path",
  "params": { "path": "<path>" }
}
```
