<!-- docs/superpowers/retros/template-ph-launch-retro.md -->

# Examen PH launch — post-mortem (TEMPLATE)

> Fill this in at T+14. Rename file to `YYYY-MM-DD-ph-launch-retro.md`
> using the actual launch date. Commit when done.
> Reference: launch plan Phase 6, Task 6.7.

**Launch date:** `<YYYY-MM-DD>`
**Approach taken:** Studio Launch (cold start, asset-as-megaphone)
**Voice:** school-pamphlet self-roast — *"you will get a D"*

---

## Final metrics (T+7)

| Metric                        | Floor      | Target     | Result | Verdict          |
|-------------------------------|------------|------------|--------|------------------|
| PH rank end-of-day-1          | top 20     | top 10     | #`<N>` | hit / miss / exceed |
| GitHub stars (week)           | 200        | 500        | `<X>`  |                  |
| PyPI installs (week)          | 50         | 200        | `<Y>`  |                  |
| Hosted demo sessions (week)   | 300        | 1,500      | `<Z>`  |                  |
| HN points (Show HN)           | 50         | 200        | `<P>`  |                  |
| Named-account boosts          | 0          | 1          | `<list>`|                 |

---

## What worked

(3-5 specific things, with evidence. Examples below — replace with the real ones.)

- ☐ The school-pamphlet voice differentiated us in the PH feed (count of comments referencing the tagline / D-grade joke)
- ☐ The forced-confidence mechanic was the most-discussed angle in PH comments (count occurrences of "confidence rating" / "calibration")
- ☐ The 15s GIF on the T-7 teaser got `<N>` impressions vs. `<M>` on a typical tweet — proof that "visual + joke" works for cold-start
- ☐ The hosted demo (`fly.io`) handled launch-day load with zero downtime — `<X>` sessions, `<Y>` peak concurrent, no rate-limit triggers
- ☐ `pip install examen` clean ratio was `<N>%` (no install bug reports)

## What didn't

(3-5 specific things, with evidence.)

- ☐
- ☐
- ☐

## Single biggest surprise

(One paragraph. The thing you'd tell a friend if they asked "how was the launch?")

`<your text here>`

## What I'd do differently

(Specific, actionable. Not "be more prepared" — concrete.)

- ☐
- ☐
- ☐

## Comments from the thread worth saving

(Direct quotes from PH/HN/Twitter that surprised you, with attribution where allowed.)

- > `<quote>` — `<source / handle>`
- > `<quote>` — `<source / handle>`

## What I won't pivot on

(Things people asked for that are explicitly NOT next, per spec §10's
out-of-scope list. Re-affirming protects against post-launch scope creep.)

- ☐ SaaS version
- ☐ AI-graded answers
- ☐ Team/org features at this stage
- ☐ Mobile app
- ☐ Discord server (defer to T+30+ if real demand)

## Next move

(Based on decision tree in spec §8. Pick exactly ONE.)

- ☐ **All / most targets hit:** Ship spaced-rep follow-up within 2 weeks while attention is warm. Pitch podcasts.
- ☐ **Stars hit, installs miss:** Ship a friction fix (one-command demo install, or bundled fixture in PyPI). 2-week window.
- ☐ **Installs hit, stars miss:** Voice/positioning is too narrow. Rewrite README + landing hero, lighter weight, in 3 weeks.
- ☐ **All floors missed:** Don't relaunch on PH. Slow-build via blog/HN essays. Revisit launch attempt in 6 months only if real organic traction.

**Selected:** `<one of the above>`

**Specific action items from that selection:**

1. ☐ `<...>`
2. ☐ `<...>`
3. ☐ `<...>`
