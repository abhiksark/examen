<!-- assets/launch/copy/ph-first-comment.md -->
# Product Hunt first comment

Posted by founder at T+5min on the PH thread. The most important single piece of copy in the launch.

---

hi PH —

I built this because I kept failing my own code reviews.

I'd merge something Claude wrote, walk into standup the next day, get asked
"why did you handle the edge case that way?" and just... freeze. Not "I
forgot" freeze — "I never actually read the code" freeze.

So I built Examen. It runs a 5-question quiz on your own repo. The trick is
this: before you see the code, you have to rate your confidence 1–5. The
chip locks. Then you see the code. Then you answer.

The results screen plots a heatmap: knowledge (x) × calibration (y).
Top-right is good — you're right and you know it.
Top-left is the dangerous one — you were "pretty sure" and you were wrong.
That's the cell that costs you in code review.

What I'd love your eyes on:
  → Try the hosted demo (no install): https://examen-demo.fly.dev
  → Or `pip install examen` and quiz your own code: https://github.com/abhiksark/examen
  → Read the design doc if you want to know why it works this way:
    https://github.com/abhiksark/examen/blob/main/docs/superpowers/specs/2026-05-17-examen-design.md

Local-only. No telemetry. No SaaS. Runs on localhost, that's the whole
product. v0.2.0 today. MIT.

Quiz artifacts are produced by a Claude skill, but it's not a Claude
exclusive — bring your own JSON if you want, the schema is open.

Built solo over the last few weekends. Happy to answer anything — design
choices, why confidence chips and not a slider, why a heatmap, why no AI
grading. All fair game.
