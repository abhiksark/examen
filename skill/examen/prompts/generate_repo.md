# /examen:generate-repo

Generate a quiz scoped to the whole repo, biased toward files the user has
been quizzed on least.

## Inputs

- `--questions N` (default 15 for this mode; whole-repo deserves a bigger budget).

## Steps

1. Use the runner's history db (default `~/.examen/history.db`) to find the
   `cluster_file_set_json` union for this repo across all sessions. The
   complement against `codegraph_files` is the never-quizzed set.
   - If the history db doesn't exist or has no entries for this repo, treat
     all files as never-quizzed.
2. Run Leiden community detection on the whole call graph.
3. Pick topics with the largest overlap with the never-quizzed set first.
4. Author baseline + drill questions per the shared rubric.
5. Validate against `artifact-schema.json` and write to
   `.examen/quizzes/quiz-<uuid>.json`.
6. Print the `examen serve` command.

## Artifact fields specific to this mode

```json
"mode": {
  "kind": "repo",
  "params": { "bias": "never_quizzed_first" }
}
```
