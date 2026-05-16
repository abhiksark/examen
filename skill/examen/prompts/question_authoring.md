# Question authoring rubric (shared)

A question must satisfy:

1. **Topic-tagged**: `topic_id` matches one of the artifact's `topics[].id`.
2. **Difficulty 1–5** (integer), accurately reflecting the cognitive load.
3. **Grounded in real code**: `context.files` must point at real file paths
   and line ranges that contain the code the question asks about.
4. **Self-contained**: a reader looking at `context.files` + `prompt` + `answer`
   must have enough information to answer without opening other files.
5. **Unambiguous**: there is exactly one defensible answer (MC) or one
   well-defined correct set (blast_radius).

## Multiple choice (`type: "mc"`)

- Exactly 4 options, ids `"a"`, `"b"`, `"c"`, `"d"`.
- One `correct` id.
- An `explanation` referencing a specific line in the source.
- Distractors must be **plausible to someone who skimmed the code**. Not
  trivially wrong; not subtly identical to the correct answer.

## Blast radius (`type: "blast_radius"`)

- Choose a symbol whose `get_impact_radius_tool` result is non-empty and < 10.
- `candidates` = the `correct_set` union with 1–3 plausible distractor files
  (files in the repo that import nearby symbols but are NOT affected).
- `correct_set` = the exact set returned by `get_impact_radius_tool`.
- `scoring` = `"jaccard"`.
- `verification.queries` MUST record the exact tool call:

```json
"verification": {
  "source": "codegraph",
  "queries": [
    { "tool": "get_impact_radius_tool",
      "args": { "symbol": "<symbol>", "max_depth": 3 } }
  ]
}
```

## Difficulty calibration

- **1**: definitional, names, types ("What does `User` represent?")
- **2**: single-function behavior, single-file relationships
- **3**: cross-file behavior, simple invariants
- **4**: multi-step reasoning, subtle edge cases, lifecycle
- **5**: invariants spanning the system, performance/security implications

## Drill questions

For each topic, generate **at least 2 drill questions at difficulty 1–2** in
addition to the baseline questions. Drill questions live in
`drill_questions[topic_id]`, have `is_drill: true`, and `weight: 0.5`.
