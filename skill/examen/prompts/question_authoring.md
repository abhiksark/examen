# Question authoring rubric (shared)

A question must satisfy:

1. **Topic-tagged**: `topic_id` matches one of the artifact's `topics[].id`.
2. **Difficulty 1–5** (integer), accurately reflecting the cognitive load.
3. **Weighted by importance** (see "Importance → weight" below).
4. **Grounded in real code**: `context.files` must point at real file paths and
   line ranges that contain the code the question asks about.
5. **About source, not scaffolding**: never author a question whose target is a
   test (`tests/`, `test_*`) or generated/DDL file (`.sql`). Those are graph
   nodes too, but they are not what the developer needs to understand.
6. **Self-contained**: a reader looking at `context.files` + `prompt` + `answer`
   must have enough information to answer without opening other files.
7. **Unambiguous**: there is exactly one defensible answer (MC) or one
   well-defined correct set (blast_radius).

## Multiple choice (`type: "mc"`)

- Exactly 4 options, ids `"a"`, `"b"`, `"c"`, `"d"`.
- One `correct` id.
- An `explanation` referencing a specific line in the source.
- Distractors must be **plausible to someone who skimmed the code**. Not
  trivially wrong; not subtly identical to the correct answer. Surprising
  cross-module coupling (`get_surprising_connections_tool`) is good distractor
  fuel — it is exactly what a skimmer gets wrong.

## Blast radius (`type: "blast_radius"`)

The answer key comes from the graph, file-based:

- Pick an **important source file** (a hub / critical-flow / under-tested file).
- Call `get_impact_radius_tool(changed_files=["<file>"], max_depth=2)`. Use the
  impacted files it returns as the ground-truth set (filter to source).
- `correct_set` = that impacted set.
- `candidates` = `correct_set` plus 1–3 plausible distractor files (files that
  import nearby symbols but are NOT in the impacted set).
- `scoring` = `"jaccard"` by default so partially correct sets receive partial
  credit. The schema and runner also support `"exact"`; use it only when the
  question intentionally requires an all-or-nothing whole-set match.
- `verification` MUST record the exact call and claim only the provenance you
  have:

```json
"verification": {
  "source": "codegraph",
  "queries": [
    { "tool": "get_impact_radius_tool",
      "args": { "changed_files": ["<file>"], "max_depth": 2 } }
  ]
}
```

If you could not ground the set with the graph, set
`"source": "llm_projected"` and omit or empty the `queries`.

(For a symbol-level "what calls this?" angle, use
`query_graph_tool(pattern="callers_of", target="<symbol>")` — but the
`blast_radius` answer key is file-based.)

## Importance → weight

The runner uses each question's `weight` when aggregating raw accuracy,
calibration quality, and confidence bias, so weight makes the result reflect
comprehension of what matters without changing normalized per-answer values.

- Score each target by how many importance signals it hits — on a critical flow
  (`list_flows_tool`), high blast radius (`get_impact_radius_tool` /
  `get_hub_nodes_tool`), under-tested (`get_knowledge_gaps_tool`).
- `weight`: `1.0` baseline; `~1.5` for a target hitting two signals; up to `2.5`
  for a target hitting all three (e.g. a high-degree function on a top critical
  flow with no tests). Keep `weight > 0`; do not exceed `2.5` or one question
  dominates the topic.
- Drill questions stay `weight: 0.5`.

## Difficulty calibration

- **1**: definitional, names, types ("What does `User` represent?")
- **2**: single-function behavior, single-file relationships
- **3**: cross-file behavior, simple invariants
- **4**: multi-step reasoning, subtle edge cases, lifecycle
- **5**: invariants spanning the system, performance/security implications

## Drill questions

For each topic, generate **at least 2 drill questions at difficulty 1–2** in
addition to the baseline questions. Drill questions live in
`drill_questions[topic_id]`, have `is_drill: true`, and `weight: 0.5`. They are
pre-baked alternatives: when shown after a miss they consume remaining slots
from the runner's total `--questions` budget.
