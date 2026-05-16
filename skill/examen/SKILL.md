---
name: examen
description: Generate a quiz artifact that tests the developer's comprehension of recent or specified code. Use when the user asks /examen:generate-diff, /examen:generate-path <path>, or /examen:generate-repo. The artifact is consumed by the examen Python runner (`examen serve <quiz.json>`).
---

# Examen — quiz generator skill

This skill produces a **quiz artifact** (a single JSON file) that the examen
Python runner consumes. The artifact must validate against
`artifact-schema.json` (vendored next to this SKILL.md).

## When to invoke

You will be invoked as one of:
- `/examen:generate-diff [--questions N] [--base BRANCH]`
- `/examen:generate-path <path> [--questions N]`
- `/examen:generate-repo [--questions N]`

Default `--questions` is 10.

## Hard rules

1. **Verify the codegraph is built.** Check for `.code-review-graph/codegraph.db`
   in the repo. If absent, ask the user before running `code-review-graph build`.
2. **Blast-radius answer keys come from the graph, not from you.** When
   authoring a `blast_radius` question, the `correct_set` MUST be the result of
   a `get_impact_radius_tool` MCP call. Record the exact tool + args in
   `verification.queries` so the runner can re-verify.
3. **Do NOT emit `predict_output` questions in v1.** The schema allows them,
   but the runner cannot grade them safely without a sandbox.
4. **Topics come from Leiden communities.** Call code-review-graph's community
   detection. Use the file lists from each community as `topics[].files`. Label
   each community with a 1–3 word human label by inspecting the dominant module
   name or shared package.
5. **Validate the artifact against `artifact-schema.json`** before writing it.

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

- `generator.model` = the model you are running on (e.g. `claude-opus-4-7`)
- `generator.codegraph_version` = what `code-review-graph --version` returns
- `generator.skill_version` = `0.1.0` (this skill version)
- `schema_version` = `1` (integer)
