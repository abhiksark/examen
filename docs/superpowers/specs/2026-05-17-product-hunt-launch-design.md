<!-- docs/superpowers/specs/2026-05-17-product-hunt-launch-design.md -->

# Examen — Product Hunt Launch Spec

**Tagline (locked):** *It's like an exam. For your own code. You will get a D.*

**Goal:** GitHub stars + AI-tooling credibility for a cold-start indie tool.

**Approach:** Studio Launch — ~3-4 weeks prep, asset-as-megaphone, simultaneous PH + Show HN, self-hunt, polished gallery + 60s video + hosted demo.

**Status of underlying product:** v0.2.0 shipped (polished UI, light + dark themes, confidence chips, code context, heatmap, keyboard nav). Not yet on PyPI. No hosted demo. No landing page. README solid but in pre-launch voice.

---

## §1 — Positioning & voice

### The line

> It's like an exam. For your own code. You will get a D.

Every asset in this plan obeys this line. It's the PH tagline, the HN headline, the README hero, the video closer, and the first line of every cold DM.

### Voice rules (DO)

- **lowercase headers** in tweets, DM subjects, video onscreen text
- **self-roast** before you roast anyone else: "I built this because I kept failing my own code reviews"
- **school vocabulary** as the dominant metaphor: quiz, grade, locked answer, see me, REVISE, marginal red ink, paper, pencil, #2, "show your work"
- **confessions** over claims: "you'll get a D" > "improve your comprehension"
- **receipts** over promises: show the heatmap, don't describe it
- **vulnerable specifics**: "you are confidently wrong about billing" > "users may discover knowledge gaps"
- **short sentences**. **One idea per line**. **Make people stop scrolling**.

### Voice rules (DON'T)

These three anti-examples exist so I (and any future implementer) don't drift. If a draft sounds like any of these, rewrite it.

- ❌ "Empower developers to ship with confidence" — corporate slop
- ❌ "10x your code review velocity with AI-powered comprehension" — bro-tech metric porn
- ❌ "Revolutionize your engineering workflow" — buzzword salad
- ❌ Any sentence containing "leverage", "unlock", "synergize", "transform", or "empower"
- ❌ ALL CAPS marketing exclamations. The ONLY ALL CAPS allowed is the joke ("YOU WILL GET A D", "REVISE", "SEE ME") — and only in the school-pamphlet voice, never as hype

### One-line shape for any asset

`<self-roast hook>. <one concrete mechanic>. <punchline that bites>.`

Example: *"I built this because I kept failing my own code reviews. You rate your confidence before you answer, then you see the code. Now you know which 'pretty sure' was a lie."*

---

## §2 — Audience & where they live

**Bullseye (a few thousand devs, very specific):** AI-tooling-curious engineers who follow the LLM-codegen conversation on Twitter/X and HN. They already worry about "am I losing comprehension to Claude?" — Examen is a *physical answer* to that worry, not a sales pitch about it.

**Adjacent rings (warm but secondary):**

- Senior/staff engineers who already use spaced repetition (Anki, RemNote) and would intuit the calibrated-confidence framing
- Indie devs adopting Claude Code / Cursor / Cline who actively read tooling blogs
- Eng managers nervous about junior-dev onboarding to LLM-heavy codebases

**Anti-audience** (do not optimize for):

- Enterprise procurement
- Beginners learning to code
- The "AI will replace all developers" Twitter discourse

### Named accounts & outlets — outreach list (~25)

Numbers are coarse "reach" rank, not strict. **Send order: T-10 (newsletters first), T-3 (Twitter/X), T-1 (final reminders).**

**Twitter/X accounts — leaders in the AI-tooling conversation (DM where possible, else @ on the launch tweet):**

| # | Account | Why them |
|---|---|---|
| 1 | @simonw (Simon Willison) | Gold-standard LLM blog + weekly digest. Examen fits his "tools I'm trying" beat exactly. |
| 2 | @HamelHusain | AI evals; his audience overlaps perfectly with the "calibrated confidence" angle. |
| 3 | @GeoffreyHuntley | Writes about autonomous coding ("ralph wiggum"); the LLM-comprehension-debt angle is in his lane. |
| 4 | @eugeneyan | ML eng, "Building blocks for LLM systems"; respects craft and small tools. |
| 5 | @vboykis | ML eng, "Embedded Vector"; cares about local-first, no-telemetry positioning. |
| 6 | @swyx (Shawn Wang) | Latent Space podcast + newsletter; covers exactly this kind of dev-AI tool. |
| 7 | @mitchellh (Mitchell Hashimoto) | Beloved cred; recently posts about AI tooling. A single quote-tweet from him is worth ~200 stars. |
| 8 | @willmcgugan | Rich/Textual maintainer; engaged with Python dev-tool launches. |
| 9 | @bbnam (Birgitta Boeckeler) | ThoughtWorks AI coding research; thoughtful, not hype-y. |
| 10 | @LatentSpacePod | Account for the podcast — relevant for post-launch follow-up too. |
| 11 | @swyxio side accounts (AI Tinkerers) | Community of ~10k AI-curious devs, active Slack. |
| 12 | @hwchase17 (Harrison Chase) | LangChain founder; reposts tools that fit the dev-AI niche. |
| 13 | @sh_reya | "Vibe coding" researcher at Berkeley; cares about LLM evals and comprehension. |
| 14 | @anthropicAI (official Anthropic) | If we frame as a Claude-Code-companion, possible boost. |
| 15 | @karpathy (Andrej Karpathy) | Long shot — if the demo video resonates with his "everyone should learn to code" thread, jackpot. |

**Newsletters / publications (cold-email at T-10, lead time matters):**

| # | Outlet | Pitch hook |
|---|---|---|
| 16 | Simon Willison Weekly | "A 5-question quiz on the code Claude just wrote you. Forced confidence rating." |
| 17 | Pragmatic Engineer (Gergely Orosz) | "Comprehension debt from AI codegen — and a tool that measures it." |
| 18 | TLDR Dev | "New: Examen — Anki for the codebase you keep saying you understand." |
| 19 | Bytes (Adam Rackis) | Same as TLDR with JS-flavored framing if needed. |
| 20 | Latent Space (swyx + Alessio) | Post-launch — write a guest essay on what we learned about LLM-codegen comprehension. |
| 21 | Import AI (Jack Clark) | "Calibrated confidence as a primitive for evaluating LLM-generated code." |
| 22 | Ben's Bites | "AI tool that tests whether you actually understand the code your AI wrote." |
| 23 | The Pragmatic Engineer (free issue) | Tools-of-the-week section. |
| 24 | Console (devtools newsletter) | Built for tools-of-the-week placement. |
| 25 | AI Tinkerers (community) | Post in the #show-and-tell channel. |

**Reddit / forums (T-0, launch day):**

- **HN** — Show HN at 6:30am PT (the only one that really matters)
- **r/programming** — link to the launch with a Show-HN-style title; expect skepticism, lean into the founder confession
- **r/LocalLLaMA** — frames well as a local-only, no-telemetry tool
- **Lobsters** — invite-only audience, snobby in a good way, respects craft

**Podcasts (T+7 to T+30, post-launch follow-up):**

- Latent Space
- Practical AI
- ChangeLog

---

## §3 — Hard prerequisites

These ship **before** the launch date. Each is a gate; missing any of them is a launch blocker.

### 3.1 PyPI publish

**Why:** "pip install examen" must work. PH visitors who can't try it in one command will not come back later.

**Steps:**
1. Verify the `examen` name is available on PyPI: `pip index versions examen` (expect: "no matching distribution found")
2. Bump `pyproject.toml` from `version = "0.1.0"` to `version = "0.2.0"` (CHANGELOG already documents 0.2.0)
3. `pip install build twine` in a clean venv
4. `python -m build` — produces `dist/examen-0.2.0-py3-none-any.whl` and `dist/examen-0.2.0.tar.gz`
5. Test-install in a fresh venv from the wheel: `pip install dist/examen-0.2.0-py3-none-any.whl && examen --version`
6. `twine upload dist/*` (use API token, not password)
7. Verify: `pip install examen` in a fresh venv on a different machine

**Effort:** 2-3 hours including name dispute resolution if needed.

**Verification:** `pip install examen && examen serve --help` works on a machine that has never seen the repo.

### 3.2 Hosted demo

**Why:** PH gallery visitors will not install anything. They need a "try it" button that opens a working quiz in <3 seconds.

**Architecture:**
- Single Fly.io app (`examen-demo.fly.dev` or similar)
- Runs `examen serve skill/examen/examples/example_quiz.json --host 0.0.0.0 --port 8080`
- Rate limit: 100 sessions per IP per hour (basic, in front of the existing app — Caddy or fly-replay)
- Auto-scale to zero when idle to keep cost trivial
- Health check at `/healthz` (we may need to add a tiny route — small serve.py addition)
- The quiz **resets per session** (no persistent SQLite across visitors — use `:memory:` SQLite or per-session tmpdir)

**Steps:**
1. Add a `--ephemeral` flag to `examen serve` that uses an in-memory SQLite db (~30 LOC change to `serve.py` + db initialization)
2. Write `Dockerfile` (Python 3.11-slim base, copy repo, install, expose 8080, run `examen serve ... --ephemeral`)
3. `fly launch` from repo root, accept defaults, set region close to PH audience (sea or sjc)
4. `fly secrets set EXAMEN_DEMO_MODE=1` so the UI can show a "this is a hosted demo of the canned fixture" banner
5. Add a small banner to `start.html` when `EXAMEN_DEMO_MODE=1`: "This is a hosted demo of the bundled fixture quiz. To quiz your own code, `pip install examen`."
6. `fly deploy`, verify by visiting URL from incognito

**Fallback / outage plan:** If demo dies under PH load, swap the "Try the demo" button on the landing page to a `pip install examen` block + a 15s GIF that loops the experience.

**Effort:** 4-6 hours including learning Fly.io if new.

**Verification:** Open the URL in incognito on mobile and desktop — quiz starts in under 3s, plays through, ends at heatmap.

### 3.3 Landing page

**Why:** PH and HN visitors who click out of curiosity need a *page*, not a GitHub README. The page does three things and stops: (a) makes them laugh, (b) shows them the demo, (c) gives them `pip install`.

**Spec:** Single HTML file, served by the same Fly.io app from §3.2 at `/` (root path), with the demo at `/demo`. One deployment, one cost ceiling, one URL surface. School-pamphlet styled. ~6KB total including inline CSS.

Full HTML in §4.4 below.

**Effort:** Already drafted (see §4.4). Cost is just deploying.

**Verification:** Lighthouse score 100/100/100/100. Loads under 1s on 3G. Page fits in one HTTP response (no external requests).

### 3.4 README hero rewrite

**Why:** When devs click the GitHub link from PH/HN, the README is the second impression. It must speak the same voice.

Full new hero text in §4.1 below.

**Effort:** 30 minutes.

### 3.5 Version bump + CHANGELOG entry for launch

- `pyproject.toml`: `0.1.0` → `0.2.0` (already done implicitly by the v0.2.0 git tag; pyproject was missed in the original UI redesign)
- `CHANGELOG.md`: append a short "Launched on Product Hunt YYYY-MM-DD" line at top once date is set

**Effort:** 5 minutes.

### 3.6 Fix the v0.2.0 session_id UNIQUE bug

**Why:** Hosted-demo visitors will absolutely click "take quiz" twice. The bug at `serve.py:397` (`session_id = artifact["quiz_id"]`) causes a 500 on the second session because `session.session_id` is UNIQUE. A demo that 500s on retry is worse than no demo.

**Steps:**
1. Open `src/examen/serve.py`, find line 397
2. Replace `session_id = artifact["quiz_id"]` with `session_id = f"{artifact['quiz_id']}-{uuid.uuid4().hex[:8]}"`
3. Add `import uuid` at top if missing
4. Add a regression test in `tests/smoke/test_repeat_session.py`: POST `/session/start` twice against the same artifact, both must 200
5. Run `pytest -k repeat_session`, commit

**Effort:** ~1 hour including test.

**Verification:** Open hosted demo in incognito, complete a quiz, click "take another" — the second session loads, not 500s.

---

## §4 — Asset production (drafted in-spec)

These are the actual produced assets. Implementation = copy these out and ship them.

### 4.1 README hero (replace current intro)

```markdown
# Examen

> It's like an exam. For your own code. You will get a D.

I built this because I kept failing my own code reviews. I'd merge something
Claude wrote, walk into standup the next day, get asked "why did you handle
the edge case that way?" and freeze. Examen runs a 5-question quiz on your
own repo, forces a 1–5 confidence rating before you answer, then shows you
the code. The chip is locked. No walking it back.

The results screen plots a heatmap: knowledge × calibration. Top-right is
good. Top-left is dangerous — confident and wrong.

```bash
pip install examen
examen serve quiz.json
```

Local-only. No telemetry. No SaaS. Quiz artifacts generated by the
[`examen` Claude skill](skill/examen/SKILL.md), or hand-rolled (see the
included fixture).

[Try the hosted demo →](https://examen-demo.fly.dev)
```

### 4.2 PH tagline + tagline variants

**Primary tagline (PH "tagline" field, 60-char limit):**
> It's like an exam. For your code. You will get a D.

(Trimmed from "for your own code" to fit if needed; both versions are approved.)

**PH "description" field (260-char limit):**
> Examen runs a 5-question quiz on your own repo. Rate your confidence first — then see the code. The chip is locked. The results screen plots knowledge × calibration. Top-left is "confidently wrong." Local-only, no telemetry, MIT.

**PH topics:** Developer Tools (primary), Artificial Intelligence (secondary), Open Source (tertiary).

### 4.3 PH gallery — 5 images (specs for production)

All five images: 1270×760px (PH's preferred aspect), off-white paper background (`#fdfaf3`), serif heading font (Source Serif Pro or system serif), monospace for code (JetBrains Mono or system mono), **red "marginal grading ink"** in handwritten-feeling font (Caveat Brush / Permanent Marker / handwritten SVG).

#### Image 1 — Cover

```
+----------------------------------------------------------+
|  [paper texture, slightly off-white]                     |
|                                                          |
|                                                          |
|        It's like an exam.                                |
|        For your own code.                                |
|        You will get a D.                                 |
|                                                          |
|                                                          |
|        ─────────────────────                             |
|        Examen v0.2.0                                     |
|        self-administered code comprehension quiz         |
|        local-only · no telemetry · MIT                   |
|                                                          |
|                                              [red ink]   |
|                                              "see me ↗"  |
+----------------------------------------------------------+
```

#### Image 2 — Chip widget (stage 1)

Screenshot of stage 1 with confidence chips visible ("pretty sure" highlighted). Marginal red ink in top right:
> ← students must commit to an answer BEFORE peeking.
> NO ERASING.

#### Image 3 — Code reveal (stage 2)

Screenshot of stage 2 with syntax-highlighted Python code + the locked confidence chip in the corner. Marginal red ink:
> Now you see the code.
> Your chip is locked at: "pretty sure"
> Live with your choice.

#### Image 4 — Heatmap (results)

Screenshot of the 3×5 heatmap from the results screen with several cells filled. Marginal red ink + red arrow pointing to the top-left quadrant:
> ↖ top-left = confidently wrong.
> you have 4 cells here.
> SEE ME AFTER CLASS.

#### Image 5 — Topic verdict (results)

Screenshot of a topic card showing a low score with the "REVISE" verdict. Marginal red ink:
> "auth": 0.41
> Claude wrote that file last Tuesday.
> REVISE.

### 4.4 Landing page (single HTML file)

Drop-in file. ~5.5KB. Inline CSS, no external requests, no JS except the one button onClick.

```html
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Examen — it's like an exam. For your own code. You will get a D.</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="Examen runs a 5-question quiz on your own repo. Forced confidence rating. Heatmap of your lies. Local-only, no telemetry, MIT.">
<meta property="og:title" content="Examen — you will get a D.">
<meta property="og:description" content="Self-administered code comprehension quiz for the AI era.">
<style>
  :root { --paper:#fdfaf3; --ink:#1c1a16; --red:#b2342b; --muted:#6a6660; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--paper); color:var(--ink);
         font-family: "Source Serif Pro", Georgia, serif;
         line-height:1.55; }
  main { max-width:640px; margin:8vh auto 12vh; padding:0 24px; }
  h1 { font-size:48px; line-height:1.05; margin:0 0 12px; letter-spacing:-0.02em; }
  h1 .sub { display:block; color:var(--red); font-style:italic; font-size:32px;
            font-family: "Caveat", "Bradley Hand", cursive; margin-top:8px; }
  p.lede { font-size:18px; color:var(--ink); margin:24px 0 32px; }
  .red-ink { color:var(--red); font-family:"Caveat","Bradley Hand",cursive;
             font-size:20px; }
  code, pre { font-family: ui-monospace, "JetBrains Mono", monospace; }
  pre { background:#f1ebd9; padding:14px 18px; border-radius:4px;
        font-size:15px; overflow-x:auto; }
  .cta { display:inline-block; padding:14px 22px; background:var(--ink);
         color:var(--paper); text-decoration:none; border-radius:4px;
         font-family:ui-sans-serif,system-ui,sans-serif; font-size:16px;
         margin:8px 12px 8px 0; }
  .cta.secondary { background:transparent; color:var(--ink);
                   border:1px solid var(--ink); }
  hr { border:none; border-top:1px dashed var(--muted); margin:48px 0; }
  footer { color:var(--muted); font-size:14px;
           font-family:ui-sans-serif,system-ui,sans-serif; }
  footer a { color:var(--muted); }
  .mark { background:linear-gradient(transparent 60%, #f4d35e 60%); }
</style>
</head>
<body>
<main>

<h1>Examen<span class="sub">it's like an exam. for your own code. you will get a D.</span></h1>

<p class="lede">
I built this because I kept failing my own code reviews. I'd merge something
Claude wrote, walk into standup the next day, get asked "why did you handle
the edge case that way?" and <span class="mark">freeze</span>.
</p>

<p class="lede">
Examen runs a 5-question quiz on your own repo. You rate your confidence
1–5 <em>before</em> you see the code. Then the chip locks. No walking it back.
The results screen plots a heatmap of knowledge × calibration. Top-right is
good. <span class="red-ink">Top-left is dangerous — confident and wrong.</span>
</p>

<p>
<a class="cta" href="https://examen-demo.fly.dev">Take a demo quiz →</a>
<a class="cta secondary" href="https://github.com/abhiksark/examen">github / source</a>
</p>

<pre><code>pip install examen
examen serve quiz.json</code></pre>

<hr>

<footer>
<p>v0.2.0 · MIT · local-only · no telemetry · no SaaS · runs on localhost,
that's the whole product.</p>
<p>Quiz artifacts are generated by the
<a href="https://github.com/abhiksark/examen/tree/main/skill/examen">examen
Claude skill</a>, or hand-rolled (see the bundled fixture).</p>
<p>Built solo, <a href="https://twitter.com/abhiksark">@abhiksark</a>.</p>
</footer>

</main>
</body>
</html>
```

### 4.5 Demo video — 60s scripted

**Format:** 1920×1080, MP4, H.264, 60fps for the cursor/UI footage. Voiceover plain (no music underneath, voice is the personality). Onscreen text in school-handwriting font, in red. Background: screen recording with a thin off-white paper border around the browser window so it reads as "an exam paper" framing.

| t | Visual | Voiceover | Onscreen text |
|---|---|---|---|
| 0:00–0:04 | Empty desk, single sheet of paper, #2 pencil. Slow zoom. | *(silence)* | "POP QUIZ" (red, top right, slow fade-in) |
| 0:04–0:09 | Cut to terminal: `git log --oneline -5` shows recent commits, several tagged `[claude]` | "Quick question. Do you actually know what your code does?" | — |
| 0:09–0:15 | Cut to a Claude Code session, scrolling fast through generated code | "You merged it. Claude wrote half of it. You're going to be in a code review about it in 23 minutes." | — |
| 0:15–0:20 | Cut to terminal: `pip install examen` (1s), then `examen serve quiz.json` (1s), browser opens to Examen start screen | "Examen runs a 5-question quiz on your own repo." | `$ pip install examen` |
| 0:20–0:28 | Stage 1 of question — confidence chips. Cursor selects "pretty sure". Chip locks with the satisfying micro-animation. | "First you say how sure you are. There's no peeking." | "no erasing" (red, side margin) |
| 0:28–0:38 | Stage 2 reveal — code appears with syntax highlighting. Cursor picks an answer. Border flash. | "Then you see the code. Locked in." | "your chip: pretty sure" (red, side) |
| 0:38–0:46 | Fast cut: 3 more questions at 2.5s each (chip → reveal → answer × 3). Bead row fills. | "Five questions. Two stages each. Three minutes." | — |
| 0:46–0:55 | Results page loads. Heatmap fills in cell by cell. Camera pushes in on the top-left quadrant where 2 red "confidently wrong" cells pulse. | "Top-left is the bad one. That's where you were confident… and wrong." | "↖ confidently wrong" (red arrow) |
| 0:55–0:60 | Logo: "Examen" in serif. Tagline below. Terminal prompt: `pip install examen` blinking. | "Examen. Pip install examen. You will get a D." | "you will get a D" (red, full screen) |

**15s GIF (for HN / Twitter / DMs):**

Condensed version of the above, just three moments:
- 0:00–0:04 → chip selection + lock animation
- 0:04–0:10 → code reveal with locked chip in corner
- 0:10–0:15 → heatmap fill-in with top-left "confidently wrong" cell pulse

Loop. No voiceover (GIF is silent anyway). Onscreen text overlays just: "rate confidence → see code → live with it".

### 4.6 PH first comment (the make-or-break)

Posted by founder at T+5min on the PH thread. **The most important single piece of copy in the launch.**

```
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
```

### 4.7 Show HN post (posted T+0 at 6:30am PT)

**Title:** `Show HN: Examen – a quiz tool for your own codebase (you will get a D)`

**Body:**

```
This is Examen, a self-administered quiz that tests whether you actually
understand the code in your repo — particularly the parts an LLM wrote.

The hook: before each question you rate your confidence 1–5. The chip
locks. Then the code is revealed. Then you answer. You can't walk back
your confidence after seeing the code.

The results screen plots a 3×5 heatmap: confidence band × correctness.
The top-left quadrant is "confidently wrong" — that's the cell that
costs you in code review.

Built because I kept getting asked questions in standup about code I
had merged and not actually read. Local-only, no telemetry, MIT.

Hosted demo: https://examen-demo.fly.dev
Source: https://github.com/abhiksark/examen
Design doc (long): https://github.com/abhiksark/examen/blob/main/docs/superpowers/specs/2026-05-17-examen-design.md

Quiz artifacts are generated by a Claude skill, but the JSON schema is
open and you can hand-roll quizzes (the repo ships with a fixture).

Happy to talk about why confidence rating before reveal, why a heatmap
not a single score, and why no AI grading.
```

### 4.8 Twitter/X teaser sequence (T-7, T-3, T-1)

#### T-7 (Tuesday before launch Tuesday)

> i built a thing.
>
> it's a quiz. on your own code. it forces you to rate your confidence
> before you see the code. then it grades you on both.
>
> launching on PH next Tuesday. tagline: "you will get a D."
>
> [15s GIF]

#### T-3 (Saturday)

> three days out.
>
> the headline insight: it's not how much code you don't understand
> that hurts you. it's how much you *think* you understand and don't.
>
> the heatmap on the way out is the part that's going to keep you up.
>
> [screenshot: heatmap with red top-left cells]

#### T-1 (Monday evening)

> tomorrow on @ProductHunt.
>
> Examen. 5 questions on your own repo. confidence rating, locked.
> heatmap of your lies on the way out. local-only, no telemetry,
> `pip install examen`.
>
> if you've ever frozen in a code review about code you wrote: you'll
> get the joke.
>
> [link to PH "coming soon" page if eligible, else just video]

### 4.9 Launch-day Twitter (T+0, 8:00am PT)

> live on Product Hunt → [PH link]
>
> live on HN → [Show HN link]
>
> it's a quiz tool for your own codebase. you rate confidence first,
> then see the code, then answer. heatmap of your lies on the way out.
>
> built it because I kept failing my own code reviews.
>
> [60s video, native upload]

### 4.10 Cold outreach DM templates (6 variants)

#### Variant A — Newsletter editor (T-10)

> Subject: a tool for your "what I'm trying" section
>
> Hi [Name],
>
> I'm launching a small dev tool called Examen on Product Hunt on [Tuesday Date].
> Tagline: "it's like an exam. for your own code. you will get a D."
>
> The mechanic: 5 questions on your own repo, forced 1–5 confidence rating
> before each answer (the chip locks before you see the code), heatmap of
> knowledge × calibration on the results screen. Top-left is "confidently
> wrong" — the dangerous quadrant.
>
> I built it because I kept failing my own code reviews on Claude-generated
> code. It might fit your "tools I'm trying" beat.
>
> Hosted demo (no install): https://examen-demo.fly.dev
> Source: https://github.com/abhiksark/examen
>
> If it's not a fit, no worries at all — and thanks for the newsletter,
> [genuine specific compliment about a recent issue].
>
> — [Name]

#### Variant B — Dev/AI Twitter account (T-3, DM)

> hey [Name] — small thing you might enjoy. launching on PH Tuesday.
>
> it's a quiz tool for your own codebase. forced confidence rating before
> the code is revealed, heatmap on the way out. tagline: "you will get a D."
>
> demo (no install needed): https://examen-demo.fly.dev
>
> if it makes you laugh / annoys you in an interesting way / is just bad:
> happy for any reaction. no need to share, the demo's the ask.

#### Variant C — Podcast pitch (T+7, post-launch)

> Subject: post-mortem from a Show HN launch about LLM comprehension debt
>
> Hi [Name],
>
> I launched Examen on PH/HN last week — it's a tool that tests whether
> developers actually understand the code their AI assistants wrote.
>
> Some of what I found surprised me: [one specific finding from the launch
> — install ratio, comment patterns, a specific objection that came up].
>
> If you're up for a 30-min recording on "comprehension debt from AI codegen,"
> I'd love to come on. Topics I can speak to: the design choice of forcing
> confidence rating before reveal, why a heatmap and not a single score,
> what users said about their own self-assessment errors.
>
> Reference (the tool): https://examen-demo.fly.dev
>
> No worries if not a fit.
>
> — [Name]

#### Variant D — Mitchell Hashimoto / mid-tier dev cred (T-1)

> [Name],
>
> launching a small Python dev tool on PH tomorrow.
>
> the design constraint that made it interesting: you rate your confidence
> *before* you see the code. the chip locks. you can't walk it back. the
> results screen splits performance by calibration, not just correctness.
>
> not asking for a share — just a 90-second look at the demo:
> https://examen-demo.fly.dev
>
> if it's craft-worthy you'll know in 30 seconds.

#### Variant E — Friend / personal network (T-3)

> hey,
>
> launching Examen on PH next Tuesday. it's the comprehension-quiz thing
> I've been building.
>
> tagline: "you will get a D."
>
> on launch morning, if you've got 30 seconds: upvote + a real one-line
> comment about what you found surprising would help a lot. cold start
> means every early comment matters.
>
> PH link goes live at 12:01am PT — I'll send you the URL.

#### Variant F — Re-engagement, post-launch wrap (T+7)

> hey [Name] — thanks for the boost on launch day.
>
> we hit #[N] on PH and [X] stars on GH in the first 24 hours. a few of the
> objections in the thread are sharp enough to be useful — writing them up
> as a "what I learned" post next week.
>
> appreciate you. owe you a coffee.

---

## §5 — Pre-launch warming (T-14 → T-1)

| Day | Action | Channel | Owner |
|---|---|---|---|
| T-14 | Confirm `examen` PyPI name available; reserve if at risk | PyPI | self |
| T-14 | Decide actual launch Tuesday based on prereq readiness | calendar | self |
| T-12 | Ship PyPI v0.2.0 (§3.1) | PyPI | self |
| T-10 | Send newsletter outreach (Variant A × 10) | email | self |
| T-10 | Ship hosted demo (§3.2) | Fly.io | self |
| T-9 | Ship landing page (§3.3) | Fly.io | self |
| T-8 | README hero rewrite (§3.4) | git push | self |
| T-7 | Record 60s demo video; export 15s GIF (§4.5) | local | self |
| T-7 | Post T-7 teaser tweet (§4.8) | Twitter/X | self |
| T-6 | Produce 5 PH gallery images (§4.3) | Figma / Affinity | self |
| T-5 | Submit PH "coming soon" page (lets you collect notify-on-launch signups) | producthunt.com | self |
| T-3 | Post T-3 teaser tweet (§4.8) | Twitter/X | self |
| T-3 | Send Twitter DMs (Variant B + Variant D × 15) | Twitter/X DM | self |
| T-3 | Lobsters: post the demo link to invite a beta-look (low-key) | lobste.rs | self |
| T-1 | Post T-1 teaser tweet (§4.8) | Twitter/X | self |
| T-1 | Send "friends" DMs (Variant E × ~10) | Signal/iMessage | self |
| T-1 | Final smoke test of hosted demo (incognito, mobile, desktop) | manual | self |
| T-1 | Pre-write the PH first comment in a text file; do not improvise on the day | local | self |
| T-1 | Pre-write the Show HN body (§4.7) in a text file | local | self |
| T-1 | Sleep before 11pm (launch starts 12:01am PT) | bed | self |

---

## §6 — Launch day choreography

All times **PT (the timezone PH operates in).**

| Time | Action | Notes |
|---|---|---|
| 12:00am | Be at the keyboard. Coffee. PH dashboard open. | |
| 12:01am | Publish PH post (use prepared draft) | URL goes live immediately |
| 12:06am | Post PH first comment (§4.6) | This is the make-or-break copy |
| 12:10am | Tweet "we're live" from personal account | DO NOT auto-thread; native upload of 60s video |
| 12:15am | Send launch URL to friends DM list (Variant E recipients) | Signal/iMessage, casual |
| 12:30am–2am | Reply to every PH comment within 20 minutes | Stay on the dashboard |
| 2am | Sleep allowed if PH ranking is stable in top 10 | Comments lull naturally |
| 6:30am | Post Show HN (§4.7) | Peak HN traffic starts here |
| 6:35am | First comment on Show HN (almost identical to PH first comment) | Establishes founder presence |
| 8:00am | Launch tweet (§4.9) with video | Native upload, NOT a link |
| 8:30am | Reply tweet thread with one "the design decision behind X" each | Slow drip, every 30min |
| 9:00am–12pm | Reply cadence: every comment on PH and HN within 30 min | Show up |
| 12pm | Lunch + 30min screen break | Mental health |
| 12:30pm | Post in r/programming and r/LocalLLaMA | Submit only ONE per subreddit (don't spam) |
| 1pm–6pm | Comment cadence relaxes to every hour | But still respond |
| 6pm | Post "thank you" tweet with current PH rank | Screenshots of best comments |
| 8pm | Email any newsletter editors who replied with their slot dates | Don't drop the ball on follow-up |
| 10pm | Drop dead. Sleep. | The launch is what it is at this point. |

**Pivot plays** (use if PH rank stalls at hours 4/8/12):

- **Hour 4 (4am PT)** if not top 10: it's still nighttime US, this is normal. Don't pivot, sleep.
- **Hour 8 (8am PT)** if not top 10: post a second-angle tweet — "the design constraint that made it interesting: [thing]" — non-launch-flavored
- **Hour 12 (12pm PT)** if not top 20: this is the test of cold-start hypothesis. Don't panic-post. Quietly DM ~5 power accounts the demo link with no ask: "you might enjoy"

**Bad-faith comment handling:** Pre-prepared replies for the predictable objections:
- "Just another AI tool" → "Fair! The mechanic is older than LLMs — forced confidence rating is from forecasting / Tetlock. The only thing 'AI' about it is that LLM-generated code is what most exposed the comprehension debt. The skill that generates the quiz is Claude-based, but the runner is just Python + JSON."
- "Why not just read the code more carefully?" → "Same reason flashcards beat 'just re-read your notes.' Active recall + confidence calibration > passive review."
- "This will be obsolete in 6 months when [Cursor/Copilot/Claude] ships this natively" → "Possible. In the meantime: pip install examen, runs locally, no telemetry, MIT. Use it or don't."

---

## §7 — Post-launch (T+1 → T+14)

| Day | Action |
|---|---|
| T+1 morning | Post "thank you" tweet with final PH rank and a real screenshot of the leaderboard |
| T+1 PM | Draft the "what I learned" blog post (target: 1200 words, published T+3) |
| T+2 | Reply to any newsletter editors who haven't responded yet (one polite nudge, no more) |
| T+3 | Publish "what I learned" post to personal blog; cross-post Twitter thread version; submit to HN as second Show HN if response was thin |
| T+5 | Send podcast pitch (Variant C) to Latent Space, Practical AI, ChangeLog |
| T+7 | Post 7-day numbers update: PyPI installs, GitHub stars, hosted-demo session count. Public, on Twitter and on the GitHub README |
| T+14 | Private post-mortem: what worked, what didn't, single biggest surprise. Saved to `docs/superpowers/retros/2026-MM-DD-ph-launch-retro.md` |

**The "what I learned" blog post outline** (drafted now so it's not a fresh write under deadline):

1. **Hook**: "I launched a quiz tool on Product Hunt last week. The most surprising part wasn't how I did — it was what users said about themselves."
2. **The mechanic**: 2 paragraphs on forced confidence rating before reveal. Cite Tetlock briefly.
3. **What users said about themselves**: 3-4 specific quotes from PH/HN comments about "I tried this and was uncomfortable with how often I clicked 'pretty sure' wrong."
4. **What I learned about LLM comprehension debt**: pivot to the bigger point — when AI ships code at your typing speed, your understanding lags behind your output by some measurable amount, and the heatmap is the first place I've seen that gap visualized concretely.
5. **What's next**: spaced repetition (revisit the cells you got wrong), team mode (anonymized team-level heatmaps for codebase tribal knowledge), API for CI integration.
6. **Plug**: try the demo, install, GitHub link.

---

## §8 — Success metrics & decision tree

### What counts as success for the "stars + AI-tooling credibility" goal

| Metric | Floor | Target | Exceeds |
|---|---|---|---|
| PH rank end-of-day-1 | top 20 | top 10 | top 5 |
| GitHub stars (launch week) | 200 | 500 | 1,500 |
| PyPI unique downloads (launch week) | 50 | 200 | 800 |
| Hosted demo sessions (launch week) | 300 | 1,500 | 5,000 |
| HN points (Show HN) | 50 | 200 | 500 |
| Named-account boosts (Mitchell/Simon/Hamel/swyx) | 0 | 1 | 3+ |

**"Floor" = honest failure; revisit positioning assumption. "Target" = goal met. "Exceeds" = run with momentum, ship a follow-up within 2 weeks.**

### Decision tree (T+7, sober assessment)

- **All targets met or better** → Ship a follow-up feature (spaced-rep revisit mode is the obvious one) within 2 weeks while attention is warm. Pitch podcast appearances.
- **Mixed: stars and demo sessions hit, installs miss** → The asset converts to visit-and-look, not visit-and-install. The friction is `pip install` or it's the "must have your own quiz" gap. Ship a fix (one-command demo install? bundled fixture in PyPI?) within 2 weeks.
- **Mixed: installs hit, stars miss** → The asset doesn't generate "share with friends" energy. Positioning may be too narrow / too inside-baseball. Revisit voice for the README and landing page within 3 weeks.
- **All floors missed** → The cold-start hypothesis is wrong. Don't relaunch on PH. Instead, focus on slow-build via blog/HN essays and word-of-mouth from the small group of actual users. Revisit a launch in 6 months if there's real organic traction.

---

## §9 — Risk register

| # | Risk | Probability | Impact | Mitigation |
|---|---|---|---|---|
| R1 | `examen` is taken on PyPI | low | high | Check at T-14. Fallbacks: `examen-quiz`, `code-examen`. README and landing page can swap the install command in one place. |
| R2 | Hosted demo dies under PH load | medium | high | Fly.io auto-scale + 100-req/IP/hr rate limit + a `/healthz`-monitored fallback page that says "the demo is taking a quiz of its own — refresh in 30 seconds." Also: pre-warm Fly.io to 2 instances on launch morning. |
| R3 | HN gets cranky ("another AI tool") | medium | medium | Lead with founder confession, not the AI angle. Pre-prepared bad-faith reply (§6) for the most likely objections. |
| R4 | PH categorizes us wrong | low | medium | Pre-select Developer Tools + AI + Open Source. Verify category before publishing. |
| R5 | Cold launch never warms up; rank stays >50 | medium | high | The pivot plays in §6. If hour 12 is bad, accept it, don't panic-post, focus on Show HN as the second wind. |
| R6 | A bug in the v0.2.0 demo (session_id UNIQUE bug from v0.2.0 retro) blocks repeat sessions on hosted demo | high | high | Fix the bug BEFORE launch (out-of-spec but blocking). Add it as a §3 prerequisite addendum. Repeat-session must work because PH visitors will absolutely try multiple times. |
| R7 | Twitter algo throttles the launch tweet | medium | low | Native video upload (not link). Post organically, no boosting (PH crowd notices). |
| R8 | Founder burnout from being-on-the-keyboard-all-day | medium | medium | 30-min midday break is mandatory. Drop-dead at 10pm. Pre-written copy reduces decision fatigue. |
| R9 | Newsletter editors don't reply / never include | high | low | Default assumption: they won't. Newsletter inclusion is a bonus, not a load-bearing channel. |
| R10 | The "you will get a D" joke lands wrong with someone influential | low | low | Voice is locked. If a serious objection lands, reply briefly without defending the joke. Don't change voice mid-launch. |

---

## §10 — Out of scope (named explicitly so we don't add it under launch pressure)

- A SaaS version
- Team / org features
- AI-graded answers
- Mobile app
- Login / auth / accounts
- A pricing page
- A Twitter "wall of love" embed
- Any paid features
- A landing page with a video background, animated gradient, or floating screenshot carousel
- A Slack integration
- An "enterprise" tier mention
- A Discord server (defer to T+30 if there's real demand)

If during launch prep you find yourself reaching for any of the above, this section is the answer: not for v1.

---

## §11 — Open questions to resolve during plan-writing

These are operational details I've flagged but not pinned, so the implementation plan can decide:

1. **Domain:** Will we register `examen.dev` / `examen.tools` / etc., or run the landing page on the Fly.io subdomain? (Plan decision; either works.)
2. **GitHub repo public/private status:** Confirm the repo will be public at launch. The README and landing page link assume so.
3. **Hosted demo cost ceiling:** Set a Fly.io spend cap so a viral launch can't accidentally cost $400. Suggested: $20/month cap.
4. **Twitter handle:** Confirm `@abhiksark` is the launch account or set up a project-specific handle. Plan assumes personal account (better for cold-start credibility).
5. **PyPI maintainer email:** Use a separate launch email or personal? Plan assumes personal.

---

*End of spec. Next: implementation plan via `superpowers:writing-plans`.*
