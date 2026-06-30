# Examen — retention review on the results screen

## Context

Examen is a self-administered comprehension quiz. Its scoring is already a
metacognition instrument: confidence-locked Brier scoring, and a heatmap whose
top-left "confident + wrong" cell is the Dunning-Kruger blind spot made visible.

But the tool currently stops at *diagnosis*. After you commit each answer the
quiz advances; you don't learn what you got wrong until an aggregate results
screen, and even there the feedback is a heatmap and per-topic verdict, not a
per-question correction. The single richest learning moment — discovering you
were **confidently wrong** — passes unused.

This design turns the results screen into a **retention instrument** without
changing the calm, uninterrupted exam flow.

## Goal

Help the learner remember what they got wrong — especially what they were *sure*
about — and set up the spaced re-test that actually cements it.

## Decisions (from brainstorming)

- **Lens:** learning & retention (not emotional design, engagement, or pure
  calibration).
- **Feedback timing:** end-of-quiz, not per-question. The exam stays
  uninterrupted; teaching happens at the end.
- **Reach:** a rich review *now* plus a **spaced re-quiz hook** (days later) —
  the spacing effect is where long-term retention is actually won.
- **Shape:** an inline review section on the existing results screen (no new
  route), built from expandable cards.

## Design

### The review is the heatmap, made actionable, one item at a time

Each answered question maps to a heatmap quadrant; the review walks them in order
of how malleable the memory is:

1. **Confident-wrong** (sure, but wrong) — first and richest. The
   **hypercorrection effect**: high-confidence errors, once corrected, are
   retained *better* than low-confidence errors. This is the product's whole
   thesis and its best teaching moment, the same pixel.
2. **Unsure-wrong** — wrong, low confidence.
3. **Got lucky** — correct but low confidence (you didn't really know it).
4. **Confident-correct** — *omitted*. You know it; reviewing it wastes attention
   (segmenting / cognitive-load).

### Psychology → mechanics

| Principle | Mechanic |
|---|---|
| Hypercorrection | Confident-wrong cards first, with the fullest treatment. |
| Generation effect | Cards collapse via native `<details>`: question + "you were sure — and wrong" is visible; a beat to recall before tapping **show why** reveals the fix. A micro-retrieval, not a spoon-feed. |
| Worked feedback | Each card shows code context (file/lines) + correct answer + explanation, not just a letter. |
| Peak-end rule | The page now ends on the forward plan, not the grade. Grade stays at top; the last thing felt is the next move. |
| Spacing effect + implementation intention | Closing block: "In ~3 days, re-test the N things you were sure about but wrong: `examen revise --repo <path>`." A concrete when+what, powered by existing `revise`. |

### Data flow

Built server-side at results time by joining the persisted `answer` rows
(confidence, correctness) with the artifact's questions (correct answer,
explanation, `context.files`/lines). Quadrant classification **reuses the
existing heatmap bucketing in `viewmodel.py`** so the review and heatmap tell the
same story.

Blast-radius items have no `explanation` field; their feedback is the correct-set
vs. candidate diff plus the jaccard score.

### Components

- `viewmodel.py` — `review_items(...)`: classify quadrant, order, and assemble
  card view-models. Keeps logic out of the route, matching the codebase pattern.
- `serve.py` results route — pass `review_items` to the template context.
- `templates/results.html` — review section (native `<details>/<summary>`, no JS)
  + the re-quiz plan block, placed after the heatmap so the page ends forward.
- `static/examen.css` — review-card and quadrant-tag styles (reuse `--warn`,
  `--muted`, `--radius`, spacing tokens).
- Reuse `examen revise` unchanged for the hook.

## Scope boundaries (non-goals)

- **No schema migration.** The `answer` table records correctness + confidence
  but not the *chosen* wrong option. "You picked B" is best-effort from the
  still-live session; after expiry it degrades to "you were wrong (and sure)."
- **No scheduling / notifications.** Examen is local-only, no daemon — the spaced
  hook is an implementation-intention prompt, not an alarm.
- **No new route.** Inline on results.
- **No pagination.** Quizzes are 5–15 questions; show all non-known misses.
- `revise` targets weakest *topics* (a proxy for confident-wrong topics, which
  drag score down) — not confident-wrong *items* specifically. Acceptable; a
  `--confident-wrong` filter is a possible future refinement, not in scope.

## Testing

- Unit: `review_items` classifies the four quadrants correctly (reuse heatmap
  bucket fixtures), orders confident-wrong first, and omits confident-correct.
- Unit: blast-radius review item produces the correct-set diff.
- Smoke: complete the small fixture quiz; assert the results page renders the
  review section, a confident-wrong card appears first, `<details>` reveals the
  explanation, and the re-quiz plan block shows the `examen revise` command.
- Degradation: results for an expired session still render the review from the DB
  (without the specific wrong pick).

## Tunable

- Re-quiz interval: fixed ~3 days (matches spacing research; tunable).
- Confidence thresholds for quadrant boundaries: inherited from the existing
  heatmap bucketing.
