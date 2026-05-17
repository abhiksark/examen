<!-- docs/superpowers/plans/2026-05-17-product-hunt-launch-implementation.md -->

# Examen Product Hunt Launch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship the Examen Product Hunt launch from cold-start to post-launch retro, treating the launch like a software release — prerequisites with verification commands, asset production with concrete deliverables, warming/launch-day/post-launch as timed runbook tasks.

**Architecture:** Six phases. Phase 0 resolves operational unknowns. Phases 1–2 ship code and infrastructure prerequisites (PyPI, Fly.io hosted demo + landing page, session-id bug fix). Phase 3 produces all visual and copy assets, extracting drafted content from the spec into files. Phases 4–6 are timed runbooks (pre-launch warming, launch-day choreography, post-launch follow-up) where each task has a clock anchor and a "sent / posted / verified" deliverable.

**Tech Stack:** Python 3.11, FastAPI, Jinja2, htmx, SQLite, hatchling (build), twine (publish), Fly.io (hosting), Docker (image), pytest (tests). Asset production uses any image editor (Figma / Affinity / Photopea) and any screen recorder (OBS / QuickTime).

**Reference spec:** `docs/superpowers/specs/2026-05-17-product-hunt-launch-design.md`

**Reading conventions in this plan:**
- "spec §X.Y" — section number in the reference spec
- "T-N" — N days before launch Tuesday
- "T+0" — launch Tuesday
- Time-stamps in Phase 5 are PT (the timezone Product Hunt operates in)

---

## Phase 0 — Operational decisions (T-15)

Pin the open questions in spec §11 so every later task has unambiguous inputs. No code changes in this phase.

### Task 0.1: Confirm PyPI name availability and reserve fallback

**Files:**
- Create: `assets/launch/decisions.md`

- [ ] **Step 1: Check PyPI for `examen`**

Run:
```bash
pip index versions examen
```

Expected output: `WARNING: ... No matching distribution found for examen` (means name is free).

If a package already exists at that name, fall back to `examen-quiz`. Verify availability:
```bash
pip index versions examen-quiz
```

- [ ] **Step 2: Record decision**

Create `assets/launch/decisions.md` (or append if it exists):

```markdown
<!-- assets/launch/decisions.md -->

# Launch operational decisions

## PyPI package name
- Decided: `examen` (or `examen-quiz` if conflict)
- Verified available on: <date>
- Install command users will see: `pip install <name>`
```

- [ ] **Step 3: Commit**

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): pin PyPI package name decision"
```

### Task 0.2: Confirm GitHub repo is public

- [ ] **Step 1: Open repo settings**

Open https://github.com/abhiksark/examen/settings in browser. Confirm "Danger Zone → Repository visibility" reads "Public".

If private, click "Change visibility" → "Make public" and confirm.

- [ ] **Step 2: Verify from an incognito window**

Open https://github.com/abhiksark/examen in incognito. Page must load without login prompt.

- [ ] **Step 3: Record in decisions.md**

Append to `assets/launch/decisions.md`:

```markdown
## GitHub visibility
- Verified public on: <date>
- Canonical URL: https://github.com/abhiksark/examen
```

- [ ] **Step 4: Commit**

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): confirm GitHub repo public"
```

### Task 0.3: Set up Fly.io account with $20/month spend cap

- [ ] **Step 1: Install Fly.io CLI if missing**

Run:
```bash
which fly || curl -L https://fly.io/install.sh | sh
```

Expected: prints a path to `fly` binary, OR installs it.

- [ ] **Step 2: Sign in / sign up**

Run:
```bash
fly auth signup   # if no account
fly auth login    # if existing
```

Follow the browser prompt.

- [ ] **Step 3: Set spend cap**

Open https://fly.io/dashboard/personal/billing in browser. Set "Hard spend limit" to $20/month. Save.

- [ ] **Step 4: Record in decisions.md**

Append:

```markdown
## Fly.io
- Account verified: <date>
- Hard spend cap: $20/month
- App name (planned): `examen-demo`
- Region: `sea` (Seattle) — closest to North-America PH peak
```

- [ ] **Step 5: Commit**

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): pin Fly.io account + spend cap"
```

### Task 0.4: Confirm Twitter handle and PyPI maintainer email

- [ ] **Step 1: Verify Twitter handle access**

Open https://twitter.com/abhiksark in browser. Confirm logged in as the account owner. Verify DMs are open (Settings → Privacy → Direct Messages → "Allow message requests from everyone" ON).

- [ ] **Step 2: Confirm PyPI account exists or create it**

Open https://pypi.org/account/login/. If no account, create one at https://pypi.org/account/register/ using `abhiksark@gmail.com`. Enable 2FA (required for upload).

- [ ] **Step 3: Generate a PyPI API token (scoped to all projects for now; we'll narrow after first upload)**

Open https://pypi.org/manage/account/token/. Create token named `examen-launch`. Scope: "Entire account". Copy the `pypi-...` token string.

- [ ] **Step 4: Store token in local keychain**

Run (macOS / Linux with `keyring` package):
```bash
pip install keyring
python -c "import keyring; keyring.set_password('https://upload.pypi.org/legacy/', '__token__', input('paste token: '))"
```

OR write to `~/.pypirc` (less secure; only if keyring not available):

```ini
[pypi]
username = __token__
password = pypi-<the-token>
```

Then: `chmod 600 ~/.pypirc`.

- [ ] **Step 5: Record in decisions.md**

```markdown
## Identity
- Launch Twitter: @abhiksark
- PyPI maintainer email: abhiksark@gmail.com
- PyPI API token stored in: keychain (or ~/.pypirc)
```

- [ ] **Step 6: Commit**

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): confirm Twitter handle + PyPI account"
```

### Task 0.5: Domain decision

Spec defaults to `examen-demo.fly.dev`. Per spec §11, custom domain is optional. Decision: defer custom domain to post-launch. All assets in this plan link to `https://examen-demo.fly.dev`.

- [ ] **Step 1: Record in decisions.md**

```markdown
## Domain
- Landing page URL (launch): https://examen-demo.fly.dev/
- Demo URL (launch):          https://examen-demo.fly.dev/demo
- Custom domain: DEFERRED to post-launch
```

- [ ] **Step 2: Commit**

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): pin launch URLs; defer custom domain"
```

### Task 0.6: Pin launch Tuesday

- [ ] **Step 1: Estimate prereq completion**

Sum of Phase 1 + Phase 2 + Phase 3 effort estimates (see each task header in those phases): ≈ 18–24 hours of focused work. With a part-time pace of 2-3 hours/day, that's 8-12 working days.

Pick the **second Tuesday** after today that gives at least 12 days of runway. Avoid major holidays and avoid days when known industry events are happening (Apple WWDC, OpenAI DevDay, etc).

- [ ] **Step 2: Record in decisions.md**

```markdown
## Launch date
- Launch Tuesday (T+0): YYYY-MM-DD
- T-10 (newsletter outreach send): YYYY-MM-DD
- T-7 (first teaser tweet):        YYYY-MM-DD
- T-3 (DM sweep):                  YYYY-MM-DD
- T-1 (final smoke + sleep):       YYYY-MM-DD
```

- [ ] **Step 3: Commit**

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): pin launch Tuesday and warming dates"
```

---

## Phase 1 — Code prerequisites (T-12 → T-8)

Ship the code changes that gate the hosted demo, the demo banner, the PyPI package, and the new README hero. Each is TDD where applicable.

### Task 1.1: Fix session_id UNIQUE bug

Spec §3.6 / §9 R6. Demo visitors will absolutely click "take quiz" twice; the bug at `serve.py:397` 500s on the second attempt.

**Files:**
- Modify: `src/examen/serve.py:397` (and `import uuid` near other imports)
- Create: `tests/smoke/test_repeat_session.py`

- [ ] **Step 1: Write the failing test**

Create `tests/smoke/test_repeat_session.py`:

```python
# tests/smoke/test_repeat_session.py
"""Two sequential /session/start posts against the same artifact must both 200."""
from pathlib import Path

from fastapi.testclient import TestClient

from examen.serve import create_app


FIXTURE = Path("skill/examen/examples/example_quiz.json")


def test_repeat_session_against_same_artifact_returns_200():
    app = create_app(artifact_path=FIXTURE)
    client = TestClient(app)

    first = client.post("/session/start")
    assert first.status_code == 200, first.text

    second = client.post("/session/start")
    assert second.status_code == 200, second.text
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
pytest tests/smoke/test_repeat_session.py -v
```

Expected: `FAILED` with `sqlite3.IntegrityError: UNIQUE constraint failed: session.session_id` on the second POST.

- [ ] **Step 3: Add the import**

Open `src/examen/serve.py`. Near the top with the other `import` lines, ensure:

```python
import uuid
```

- [ ] **Step 4: Replace line 397**

Find:
```python
session_id = artifact["quiz_id"]
```

Replace with:
```python
session_id = f"{artifact['quiz_id']}-{uuid.uuid4().hex[:8]}"
```

- [ ] **Step 5: Run test to verify it passes**

Run:
```bash
pytest tests/smoke/test_repeat_session.py -v
```

Expected: `PASSED`.

- [ ] **Step 6: Run the full test suite to confirm no regressions**

Run:
```bash
pytest -q
```

Expected: all previously-passing tests still pass.

- [ ] **Step 7: Commit**

```bash
git add src/examen/serve.py tests/smoke/test_repeat_session.py
git commit -m "fix(serve): unique session_id per attempt — drop quiz_id UNIQUE collision"
```

### Task 1.2: Add `--ephemeral` flag for in-memory SQLite

Spec §3.2. Hosted-demo sessions must not persist across visitors. `--ephemeral` opts the SQLite db into `:memory:` mode.

**Files:**
- Modify: `src/examen/serve.py` (`create_app` signature + db init)
- Modify: `src/examen/cli.py` (wire flag)
- Create: `tests/smoke/test_ephemeral_mode.py`

- [ ] **Step 1: Write the failing test**

Create `tests/smoke/test_ephemeral_mode.py`:

```python
# tests/smoke/test_ephemeral_mode.py
"""--ephemeral mode uses an in-memory SQLite db that does not persist to disk."""
from pathlib import Path

from fastapi.testclient import TestClient

from examen.serve import create_app


FIXTURE = Path("skill/examen/examples/example_quiz.json")


def test_ephemeral_app_uses_in_memory_db_and_serves_quiz():
    app = create_app(artifact_path=FIXTURE, ephemeral=True)
    client = TestClient(app)

    start = client.post("/session/start")
    assert start.status_code == 200, start.text

    # The db url stored on app.state should be :memory:
    assert "memory" in app.state.db_url.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run:
```bash
pytest tests/smoke/test_ephemeral_mode.py -v
```

Expected: `TypeError: create_app() got an unexpected keyword argument 'ephemeral'`.

- [ ] **Step 3: Update `create_app` signature in `src/examen/serve.py`**

Find the existing `def create_app(artifact_path: Path, ...) -> FastAPI:` signature. Add `ephemeral: bool = False` parameter. Update the body to choose the db URL based on the flag:

```python
def create_app(
    artifact_path: Path,
    *,
    ephemeral: bool = False,
) -> FastAPI:
    if ephemeral:
        db_url = "sqlite:///:memory:"
    else:
        db_url = f"sqlite:///{_default_db_path(artifact_path)}"

    app = FastAPI()
    app.state.db_url = db_url
    # ... rest of existing setup uses app.state.db_url instead of recomputing
```

Replace any places in the function that previously called `_default_db_path(...)` directly with reads from `app.state.db_url`. (If the existing code constructs the SQLAlchemy engine inline, it should now use `db_url` from above.)

- [ ] **Step 4: Run test to verify it passes**

Run:
```bash
pytest tests/smoke/test_ephemeral_mode.py -v
```

Expected: `PASSED`.

- [ ] **Step 5: Add `--ephemeral` flag to CLI**

Open `src/examen/cli.py`. Find the `serve` command (the Click command that calls `create_app`). Add a flag:

```python
@click.option(
    "--ephemeral",
    is_flag=True,
    default=False,
    help="Use an in-memory SQLite db; do not persist across restarts. "
         "Intended for hosted demos.",
)
```

And pass it through to `create_app(..., ephemeral=ephemeral)`.

- [ ] **Step 6: Manual smoke**

Run:
```bash
examen serve skill/examen/examples/example_quiz.json --ephemeral --port 9999 &
sleep 2
curl -s http://localhost:9999/ | grep -q "Begin"
echo "exit: $?"
pkill -f "examen serve" || true
```

Expected: `exit: 0` (the homepage rendered with the Begin button).

- [ ] **Step 7: Run full suite**

```bash
pytest -q
```

Expected: all green.

- [ ] **Step 8: Commit**

```bash
git add src/examen/serve.py src/examen/cli.py tests/smoke/test_ephemeral_mode.py
git commit -m "feat(serve): --ephemeral flag for in-memory SQLite (hosted-demo mode)"
```

### Task 1.3: Add `/healthz` route

Spec §3.2. Fly.io's auto-scale-to-zero needs a cheap health endpoint.

**Files:**
- Modify: `src/examen/serve.py` (add route)
- Create: `tests/smoke/test_healthz.py`

- [ ] **Step 1: Write the failing test**

Create `tests/smoke/test_healthz.py`:

```python
# tests/smoke/test_healthz.py
"""/healthz returns 200 OK with body 'ok' — used by Fly.io health checks."""
from pathlib import Path

from fastapi.testclient import TestClient

from examen.serve import create_app


FIXTURE = Path("skill/examen/examples/example_quiz.json")


def test_healthz_returns_ok():
    app = create_app(artifact_path=FIXTURE)
    client = TestClient(app)
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.text == "ok"
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/smoke/test_healthz.py -v
```

Expected: `assert 404 == 200`.

- [ ] **Step 3: Add the route in `src/examen/serve.py`**

Inside `create_app`, after other route registrations, add:

```python
@app.get("/healthz", response_class=PlainTextResponse)
def healthz() -> str:
    return "ok"
```

(Import `PlainTextResponse` from `fastapi.responses` if not already imported.)

- [ ] **Step 4: Run test to verify it passes**

```bash
pytest tests/smoke/test_healthz.py -v
```

Expected: `PASSED`.

- [ ] **Step 5: Commit**

```bash
git add src/examen/serve.py tests/smoke/test_healthz.py
git commit -m "feat(serve): /healthz endpoint for hosted-demo health checks"
```

### Task 1.4: Add demo banner + conditional routing

Spec §3.2 / §3.3. When `EXAMEN_DEMO_MODE=1`:
- `GET /` serves the landing page
- `GET /demo` serves the existing quiz start screen
- A small banner is appended to the quiz start saying "This is a hosted demo of the bundled fixture quiz."

When the env var is not set, behavior is unchanged: `GET /` serves the quiz start, no banner, no `/demo` route.

**Files:**
- Create: `src/examen/templates/landing.html` (full content in Task 2.5)
- Modify: `src/examen/serve.py` (conditional routing + env-var read)
- Modify: `src/examen/templates/start.html` (conditional banner block)
- Create: `tests/smoke/test_demo_mode_routing.py`

- [ ] **Step 1: Write the failing test**

Create `tests/smoke/test_demo_mode_routing.py`:

```python
# tests/smoke/test_demo_mode_routing.py
"""When EXAMEN_DEMO_MODE=1: / serves landing, /demo serves quiz start.
   When unset: / serves quiz start, /demo 404s."""
import os
from pathlib import Path

from fastapi.testclient import TestClient

from examen.serve import create_app


FIXTURE = Path("skill/examen/examples/example_quiz.json")


def test_default_mode_root_serves_quiz_start(monkeypatch):
    monkeypatch.delenv("EXAMEN_DEMO_MODE", raising=False)
    app = create_app(artifact_path=FIXTURE)
    client = TestClient(app)

    root = client.get("/")
    assert root.status_code == 200
    assert "Begin" in root.text

    demo = client.get("/demo")
    assert demo.status_code == 404


def test_demo_mode_root_serves_landing_and_demo_serves_quiz(monkeypatch):
    monkeypatch.setenv("EXAMEN_DEMO_MODE", "1")
    app = create_app(artifact_path=FIXTURE)
    client = TestClient(app)

    root = client.get("/")
    assert root.status_code == 200
    assert "you will get a D" in root.text.lower()

    demo = client.get("/demo")
    assert demo.status_code == 200
    assert "Begin" in demo.text
    assert "hosted demo" in demo.text.lower()
```

- [ ] **Step 2: Run test to verify it fails**

```bash
pytest tests/smoke/test_demo_mode_routing.py -v
```

Expected: third assertion fails (`assert 200 == 404` for `/demo` in default mode), and the demo-mode test fails because no landing template exists yet.

- [ ] **Step 3: Create a minimal landing.html stub**

Create `src/examen/templates/landing.html` with just enough to make the test pass (the full file is replaced in Task 2.5):

```html
{# src/examen/templates/landing.html — stub; full version landed in Task 2.5 #}
<!doctype html>
<html><body>
<h1>Examen — it's like an exam. For your own code. You will get a D.</h1>
</body></html>
```

- [ ] **Step 4: Modify routing in `src/examen/serve.py`**

Find the existing root route handler (the one currently registered at `@app.get("/")`). Refactor:

```python
import os
# ... (other imports)

def create_app(artifact_path: Path, *, ephemeral: bool = False) -> FastAPI:
    # ... (existing setup, ephemeral handling from Task 1.2, healthz from Task 1.3) ...
    demo_mode = os.environ.get("EXAMEN_DEMO_MODE") == "1"
    app.state.demo_mode = demo_mode

    if demo_mode:
        @app.get("/", response_class=HTMLResponse)
        def landing(request: Request) -> HTMLResponse:
            return templates.TemplateResponse("landing.html", {"request": request})

        quiz_start_path = "/demo"
    else:
        quiz_start_path = "/"

    @app.get(quiz_start_path, response_class=HTMLResponse)
    def quiz_start(request: Request) -> HTMLResponse:
        # ... (move the existing root-route body here unchanged,
        #      adding `demo_mode=demo_mode` to the template context) ...
        return templates.TemplateResponse(
            "start.html",
            {"request": request, "demo_mode": demo_mode, ...},
        )
```

- [ ] **Step 5: Add demo banner to `src/examen/templates/start.html`**

Open `src/examen/templates/start.html`. Find the existing main content block. Just inside the `<main>` element (top), add:

```html
{% if demo_mode %}
<div class="demo-banner" role="note">
  This is a hosted demo of the bundled fixture quiz.
  To quiz your own code: <code>pip install examen</code>.
</div>
{% endif %}
```

- [ ] **Step 6: Add demo banner CSS to `src/examen/static/examen.css`**

Append to the end of `src/examen/static/examen.css`:

```css
/* Hosted-demo banner (rendered only when EXAMEN_DEMO_MODE=1) */
.demo-banner {
  background: var(--paper, #fdfaf3);
  border: 1px dashed var(--muted, #6a6660);
  border-radius: 4px;
  padding: var(--space-3, 12px) var(--space-4, 16px);
  margin-bottom: var(--space-6, 24px);
  font-size: 0.9rem;
  color: var(--ink, #1c1a16);
}
.demo-banner code {
  background: rgba(0, 0, 0, 0.06);
  padding: 1px 6px;
  border-radius: 3px;
}
```

- [ ] **Step 7: Run test to verify it passes**

```bash
pytest tests/smoke/test_demo_mode_routing.py -v
```

Expected: both tests pass.

- [ ] **Step 8: Run full suite**

```bash
pytest -q
```

Expected: all green, including pre-existing smoke tests for the start page.

- [ ] **Step 9: Commit**

```bash
git add src/examen/serve.py src/examen/templates/landing.html \
        src/examen/templates/start.html src/examen/static/examen.css \
        tests/smoke/test_demo_mode_routing.py
git commit -m "feat(serve): demo-mode routing — / serves landing, /demo serves quiz"
```

### Task 1.5: Version bump pyproject 0.1.0 → 0.2.0

Spec §3.5. v0.2.0 shipped but the bump never landed in `pyproject.toml`.

**Files:**
- Modify: `pyproject.toml` (one line)

- [ ] **Step 1: Edit version**

Open `pyproject.toml`. Find:

```toml
version = "0.1.0"
```

Replace with:

```toml
version = "0.2.0"
```

- [ ] **Step 2: Verify**

```bash
grep '^version' pyproject.toml
```

Expected output: `version = "0.2.0"`.

- [ ] **Step 3: Commit**

```bash
git add pyproject.toml
git commit -m "chore: bump version to 0.2.0 to match shipped UI redesign"
```

### Task 1.6: README hero rewrite

Spec §4.1. Replace the existing README intro (top of file through the first `---`) with the launch-voice version.

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Open spec §4.1 and copy the new hero block**

The exact replacement content is the fenced markdown block under "§4.1 README hero (replace current intro)" in the spec. Copy from `# Examen` through `[Try the hosted demo →](https://examen-demo.fly.dev)` inclusive.

- [ ] **Step 2: Replace the README intro**

Open `README.md`. Find the existing content from line 1 through the first `---` separator (currently ends around line 12 with "install from source."). Replace that range with the content from Step 1.

After the replacement, the README should begin with the new "It's like an exam." hero and continue with the existing Table of contents and below.

- [ ] **Step 3: Render-check**

```bash
head -25 README.md
```

Expected: first line is `# Examen`, second line is the blockquote `> It's like an exam. For your own code. You will get a D.`, the founder confession paragraph follows, then the `pip install examen` block, then the demo link, then `---`.

- [ ] **Step 4: Commit**

```bash
git add README.md
git commit -m "docs(readme): rewrite hero in launch voice"
```

### Task 1.7: CHANGELOG entry for launch

Spec §3.5. Pin the launch in CHANGELOG.md.

**Files:**
- Modify: `CHANGELOG.md`

- [ ] **Step 1: Open and prepend an entry**

Open `CHANGELOG.md`. Above the existing top section, insert:

```markdown
## Launched on Product Hunt

- Examen launched publicly on Product Hunt on YYYY-MM-DD.
  See `docs/superpowers/specs/2026-05-17-product-hunt-launch-design.md`
  for the launch plan and `docs/superpowers/retros/<date>-ph-launch-retro.md`
  for the post-mortem.
```

(Replace `YYYY-MM-DD` with the date pinned in Task 0.6.)

- [ ] **Step 2: Commit**

```bash
git add CHANGELOG.md
git commit -m "docs(changelog): launch entry"
```

### Task 1.8: PyPI publish

Spec §3.1. Must succeed before Phase 2 (Dockerfile installs from PyPI).

**Files:**
- Create: nothing in repo (artifacts in `dist/`, ignored)

- [ ] **Step 1: Clean any prior build artifacts**

```bash
rm -rf dist/ build/ src/examen.egg-info/
```

- [ ] **Step 2: Install build tooling in a fresh virtualenv**

```bash
python3.11 -m venv .venv-build
.venv-build/bin/pip install --upgrade pip build twine
```

- [ ] **Step 3: Build the wheel and sdist**

```bash
.venv-build/bin/python -m build
```

Expected: `dist/examen-0.2.0-py3-none-any.whl` and `dist/examen-0.2.0.tar.gz` exist.

```bash
ls dist/
```

- [ ] **Step 4: Test-install the wheel in a throwaway venv**

```bash
python3.11 -m venv /tmp/examen-test
/tmp/examen-test/bin/pip install dist/examen-0.2.0-py3-none-any.whl
/tmp/examen-test/bin/examen --help | head -5
```

Expected: the CLI prints help text without errors. If it fails, `pip install -e .[dev]` may have included dev-only files that aren't shipped — fix manifest before continuing.

- [ ] **Step 5: Validate distribution metadata**

```bash
.venv-build/bin/twine check dist/*
```

Expected: `PASSED` for both files.

- [ ] **Step 6: Upload to PyPI**

```bash
.venv-build/bin/twine upload dist/*
```

Authentication: `__token__` as username, the PyPI API token from Task 0.4 as password (or via `keyring`).

- [ ] **Step 7: Verify on a completely different machine or fresh venv**

```bash
python3.11 -m venv /tmp/examen-pypi-check
/tmp/examen-pypi-check/bin/pip install examen
/tmp/examen-pypi-check/bin/examen --version
```

Expected: prints `0.2.0` (or compatible version string).

- [ ] **Step 8: Clean throwaway venvs**

```bash
rm -rf /tmp/examen-test /tmp/examen-pypi-check .venv-build dist build
```

- [ ] **Step 9: Tag in git**

```bash
git tag -a v0.2.0-pypi -m "Examen 0.2.0 published to PyPI"
git push origin v0.2.0-pypi
```

- [ ] **Step 10: Record in decisions.md**

Append:

```markdown
## PyPI publish
- Published on: <date>
- Verified install on: <date>
- PyPI URL: https://pypi.org/project/examen/0.2.0/
```

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): record PyPI publish"
```

---

## Phase 2 — Infrastructure prerequisites (T-10 → T-9)

Ship the hosted demo on Fly.io and deploy the landing page from the same app. This phase depends on Phase 1 (PyPI publish so the Dockerfile can `pip install examen`).

### Task 2.1: Write Dockerfile

Spec §3.2.

**Files:**
- Create: `Dockerfile`

- [ ] **Step 1: Write the Dockerfile**

Create `Dockerfile` in repo root:

```dockerfile
# Dockerfile — hosted demo image for Fly.io
FROM python:3.11-slim

WORKDIR /app

# Install examen from PyPI (uses the version published in Task 1.8)
RUN pip install --no-cache-dir examen==0.2.0

# Copy the canned fixture quiz the hosted demo will serve
COPY skill/examen/examples/example_quiz.json /app/quiz.json

EXPOSE 8080

ENV EXAMEN_DEMO_MODE=1

CMD ["examen", "serve", "/app/quiz.json", \
     "--host", "0.0.0.0", "--port", "8080", "--ephemeral"]
```

- [ ] **Step 2: Build locally to confirm it works**

```bash
docker build -t examen-demo:local .
```

Expected: image builds without errors. Final layer reports image id.

- [ ] **Step 3: Run locally and curl it**

```bash
docker run -d --rm --name examen-test -p 18080:8080 examen-demo:local
sleep 3
curl -s http://localhost:18080/ | grep -q "you will get a D"
echo "landing exit: $?"
curl -s http://localhost:18080/demo | grep -q "Begin"
echo "demo exit: $?"
curl -s http://localhost:18080/healthz
echo
docker stop examen-test
```

Expected:
```
landing exit: 0
demo exit: 0
ok
```

- [ ] **Step 4: Commit**

```bash
git add Dockerfile
git commit -m "feat(infra): Dockerfile for hosted-demo image"
```

### Task 2.2: Write fly.toml

Spec §3.2.

**Files:**
- Create: `fly.toml`

- [ ] **Step 1: Write fly.toml**

Create `fly.toml` in repo root:

```toml
# fly.toml — examen hosted demo
app = "examen-demo"
primary_region = "sea"

[build]
  dockerfile = "Dockerfile"

[http_service]
  internal_port = 8080
  force_https = true
  auto_stop_machines = true
  auto_start_machines = true
  min_machines_running = 0
  processes = ["app"]

  [http_service.concurrency]
    type = "requests"
    soft_limit = 50
    hard_limit = 100

  [[http_service.checks]]
    grace_period = "10s"
    interval = "30s"
    method = "GET"
    timeout = "5s"
    path = "/healthz"

[[vm]]
  size = "shared-cpu-1x"
  memory = "256mb"
```

- [ ] **Step 2: Commit**

```bash
git add fly.toml
git commit -m "feat(infra): fly.toml for examen-demo app"
```

### Task 2.3: Provision Fly.io app and deploy

**Files:**
- Modify: `fly.toml` (Fly may rewrite during `fly launch`)

- [ ] **Step 1: Launch the app**

```bash
fly launch --no-deploy --copy-config --name examen-demo --region sea
```

Answer "yes" when asked to use existing `fly.toml`. If prompted to create a Postgres or Redis, decline both.

- [ ] **Step 2: Deploy**

```bash
fly deploy
```

Wait for: `Deployment status: successful`.

- [ ] **Step 3: Verify health**

```bash
curl -s https://examen-demo.fly.dev/healthz
```

Expected: `ok`.

- [ ] **Step 4: Pre-warm to 2 machines for launch day** (spec §9 R2)

```bash
fly scale count 2
```

Expected: `Scaled to 2 machines`.

- [ ] **Step 5: Commit any fly-rewritten config**

```bash
git add fly.toml
git diff --staged --quiet || git commit -m "chore(infra): fly.toml updates from fly launch"
```

### Task 2.4: Smoke-test hosted demo from incognito mobile + desktop

- [ ] **Step 1: Desktop smoke**

Open an incognito Chrome / Firefox window. Visit `https://examen-demo.fly.dev/`. Verify:
- Landing page loads in < 3s
- "you will get a D" headline visible
- "Take a demo quiz →" button present
- Clicking the button navigates to `/demo`
- Quiz start page loads, demo banner present at top
- Click "Begin" → first question loads
- Pick a confidence chip → it locks → code reveals
- Pick an answer → next question loads
- Complete all 5 questions → results screen with heatmap renders
- Navigate back to `/demo` → quiz can be retaken (no 500 from session_id bug)

- [ ] **Step 2: Mobile smoke**

Open Safari (iOS) or Chrome (Android) in incognito / private mode on a phone. Repeat the same checklist. Verify:
- Layout is mobile-responsive (no horizontal scroll)
- Confidence chips are tappable (large enough touch targets)
- Code blocks scroll horizontally rather than overflowing

- [ ] **Step 3: Record any defects in decisions.md**

If any check fails, add a "BLOCKER" entry to decisions.md and STOP — do not proceed to Phase 3 until fixed. Fix is either a re-deploy with a code change (loop back to Phase 1 task) or a config tweak.

If all checks pass:

```markdown
## Hosted demo smoke
- Desktop incognito: PASS (<date>)
- Mobile incognito:  PASS (<date>)
```

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): hosted-demo smoke PASS"
```

### Task 2.5: Replace landing.html stub with full content

Spec §4.4.

**Files:**
- Modify: `src/examen/templates/landing.html` (replace stub from Task 1.4 with full content)

- [ ] **Step 1: Replace file content**

Open `src/examen/templates/landing.html`. Replace its entire contents with the HTML block from spec §4.4 ("Spec: Single HTML file..."). Copy the full `<!doctype html>` ... `</html>` block.

After replacement, the file should be the full ~5.5KB landing page from the spec — paper-color background, serif heading, red ink accents, two CTAs (demo and GitHub), the `pip install examen` block, the footer.

- [ ] **Step 2: Render-check locally**

```bash
EXAMEN_DEMO_MODE=1 examen serve skill/examen/examples/example_quiz.json --ephemeral --port 9999 &
sleep 2
curl -s http://localhost:9999/ | head -40
pkill -f "examen serve" || true
```

Expected: full landing page HTML rendered, including `<style>` block with the school-pamphlet CSS.

- [ ] **Step 3: Lighthouse-check (optional but recommended)**

If Chrome's Lighthouse CLI is available:

```bash
EXAMEN_DEMO_MODE=1 examen serve skill/examen/examples/example_quiz.json \
   --ephemeral --port 9999 &
sleep 2
npx lighthouse http://localhost:9999/ --only-categories=performance,accessibility,best-practices,seo \
   --quiet --chrome-flags="--headless" --output=json --output-path=/tmp/lh.json
jq '.categories | to_entries | map({(.key): .value.score}) | add' /tmp/lh.json
pkill -f "examen serve" || true
```

Expected: each score ≥ 0.95.

- [ ] **Step 4: Commit**

```bash
git add src/examen/templates/landing.html
git commit -m "feat(landing): full school-pamphlet landing page content"
```

### Task 2.6: Redeploy with full landing page and re-smoke

- [ ] **Step 1: Redeploy**

```bash
fly deploy
```

- [ ] **Step 2: Verify**

```bash
curl -s https://examen-demo.fly.dev/ | grep -o "you will get a D" | head -1
curl -s https://examen-demo.fly.dev/ | grep -o "Take a demo quiz" | head -1
```

Expected: both grep matches print their string.

- [ ] **Step 3: Visual incognito check**

Same as Task 2.4 — load `https://examen-demo.fly.dev/` in incognito; the full school-pamphlet landing now appears (not the stub).

---

## Phase 3 — Asset production (T-7 → T-5)

Produce visual and copy assets. Extract drafted content from the spec into files in `assets/launch/`; produce gallery images and demo video to spec.

### Task 3.1: Extract pre-written copy to files

All copy is already drafted in the spec. This task copies each block into its own file under `assets/launch/copy/` so it's a single-action paste on launch day, not a "find the right section of the spec" search.

**Files:**
- Create: `assets/launch/copy/ph-tagline.md`
- Create: `assets/launch/copy/ph-first-comment.md`
- Create: `assets/launch/copy/show-hn-post.md`
- Create: `assets/launch/copy/teaser-tweets.md`
- Create: `assets/launch/copy/launch-day-tweet.md`
- Create: `assets/launch/outreach/dm-templates.md`
- Create: `assets/launch/outreach/recipients.md`

- [ ] **Step 1: Create `assets/launch/copy/ph-tagline.md`**

```markdown
<!-- assets/launch/copy/ph-tagline.md -->
# Product Hunt form copy

## Tagline (60 chars)
It's like an exam. For your code. You will get a D.

## Description (260 chars)
Examen runs a 5-question quiz on your own repo. Rate your confidence first — then see the code. The chip is locked. The results screen plots knowledge × calibration. Top-left is "confidently wrong." Local-only, no telemetry, MIT.

## Topics (in order of priority)
1. Developer Tools
2. Artificial Intelligence
3. Open Source

## Links
- Website: https://examen-demo.fly.dev/
- GitHub:  https://github.com/abhiksark/examen
```

- [ ] **Step 2: Create `assets/launch/copy/ph-first-comment.md`**

Copy the full text from spec §4.6 (the entire fenced block under "§4.6 PH first comment"). Save as-is — this is what gets pasted into the PH comment box at T+5min.

- [ ] **Step 3: Create `assets/launch/copy/show-hn-post.md`**

```markdown
<!-- assets/launch/copy/show-hn-post.md -->
# Show HN

## Title
Show HN: Examen – a quiz tool for your own codebase (you will get a D)

## Body
(Paste the full body from spec §4.7.)
```

Replace the parenthetical with the actual body text from spec §4.7.

- [ ] **Step 4: Create `assets/launch/copy/teaser-tweets.md`**

Copy all three teaser tweet bodies from spec §4.8 (T-7, T-3, T-1) into a single file with clear headers per tweet.

- [ ] **Step 5: Create `assets/launch/copy/launch-day-tweet.md`**

Copy the launch-day tweet body from spec §4.9 into a file.

- [ ] **Step 6: Create `assets/launch/outreach/dm-templates.md`**

Copy all 6 DM template variants from spec §4.10 (A through F) into a single file with clear headers per variant.

- [ ] **Step 7: Create `assets/launch/outreach/recipients.md`**

Take the 25-name list from spec §2 and convert it into a tracking table:

```markdown
<!-- assets/launch/outreach/recipients.md -->
# Outreach recipients & status

## Twitter/X accounts (DM at T-3)

| # | Handle | Variant | Sent at | Replied? | Result |
|---|---|---|---|---|---|
| 1 | @simonw | B | | | |
| 2 | @HamelHusain | B | | | |
| 3 | @GeoffreyHuntley | B | | | |
| 4 | @eugeneyan | B | | | |
| 5 | @vboykis | B | | | |
| 6 | @swyx | D | | | |
| 7 | @mitchellh | D | | | |
| 8 | @willmcgugan | B | | | |
| 9 | @bbnam | B | | | |
| 10 | @LatentSpacePod | B | | | |
| 11 | AI Tinkerers Slack | (post in #show-and-tell) | | | |
| 12 | @hwchase17 | D | | | |
| 13 | @sh_reya | B | | | |
| 14 | @anthropicAI | (mention, don't DM) | | | |
| 15 | @karpathy | (mention only) | | | |

## Newsletters (cold-email at T-10)

| # | Outlet | Contact | Variant | Sent at | Replied? | Result |
|---|---|---|---|---|---|---|
| 16 | Simon Willison Weekly | (via Twitter DM or web form) | A | | | |
| 17 | Pragmatic Engineer (Gergely Orosz) | gergely@pragmaticengineer.com | A | | | |
| 18 | TLDR Dev | (web submission form) | A | | | |
| 19 | Bytes | adam@bytes.dev | A | | | |
| 20 | Latent Space (swyx + Alessio) | swyx@latent.space | A (modified, post-launch) | | | |
| 21 | Import AI (Jack Clark) | jack@anthropic.com (Twitter @jackclarkSF) | A | | | |
| 22 | Ben's Bites | (web form at bensbites.beehiiv.com) | A | | | |
| 23 | The Pragmatic Engineer (free) | (same as 17) | A | | | |
| 24 | Console | (web form at console.dev) | A | | | |
| 25 | AI Tinkerers community | (Slack #show-and-tell) | (post) | | | |

## Friends (DM at T-1, casual)

| # | Name | Channel | Sent at | Showed up day-of? |
|---|---|---|---|---|
| 1 | (fill in) | Signal | | |
| 2 | | iMessage | | |
| 3 | | | | |

(Add ~10 entries — your own list.)
```

- [ ] **Step 8: Commit all copy files**

```bash
git add assets/launch/copy/ assets/launch/outreach/
git commit -m "docs(launch): extract pre-written copy + outreach tracking"
```

### Task 3.2: Design 5 PH gallery images

Spec §4.3 has the exact specs for all 5 images: background, fonts, layout, text, and marginal red-ink annotations.

**Files:**
- Create: `assets/launch/visuals/gallery-1-cover.png`
- Create: `assets/launch/visuals/gallery-2-chip.png`
- Create: `assets/launch/visuals/gallery-3-code.png`
- Create: `assets/launch/visuals/gallery-4-heatmap.png`
- Create: `assets/launch/visuals/gallery-5-verdict.png`

All at 1270 × 760 px (Product Hunt's preferred aspect).

- [ ] **Step 1: Choose tool**

Any of: Figma (free tier), Affinity Designer, Photopea (free, browser-based). Open the tool and create a new 1270×760 document.

- [ ] **Step 2: Set up shared style**

In your tool, define:
- Background fill: `#fdfaf3` (off-white paper)
- Heading font: Source Serif Pro 56pt OR system serif fallback
- Body font: ui-sans-serif 18pt
- Code/mono: JetBrains Mono 16pt OR system monospace
- "Red ink" font: Caveat 28pt (free on Google Fonts) — handwriting feel
- Ink color: `#b2342b` (matches landing page red)

Apply a slight paper grain texture as an overlay (free PNG textures from textures.com or Subtle Patterns) at ~5% opacity.

- [ ] **Step 3: Produce gallery-1-cover.png**

Layout per spec §4.3 Image 1:
- Centered, large serif: "It's like an exam. For your own code. You will get a D."
- Below, smaller sans subhead: "Examen v0.2.0 · self-administered code comprehension quiz · local-only · no telemetry · MIT"
- Top-right, red ink, hand-drawn arrow: "see me ↗"

Export as PNG. Save to `assets/launch/visuals/gallery-1-cover.png`.

- [ ] **Step 4: Produce gallery-2-chip.png**

1. Open `https://examen-demo.fly.dev/demo` in browser at exactly 1280×800 viewport
2. Navigate to question 1 stage 1 (confidence chips visible)
3. Select "pretty sure" so it's highlighted
4. Screenshot the full viewport (Cmd+Shift+4 on macOS, Win+Shift+S on Windows)
5. Open screenshot in image tool
6. Crop to 1270×760 with the chip widget visually centered
7. Add red-ink marginal annotation in top-right: "← students must commit to an answer BEFORE peeking. NO ERASING."

Export as PNG. Save to `assets/launch/visuals/gallery-2-chip.png`.

- [ ] **Step 5: Produce gallery-3-code.png**

1. Same setup: progress to stage 2 (code reveal)
2. Confidence chip should be visibly locked at "pretty sure" in the corner
3. Screenshot, crop to 1270×760
4. Red-ink annotation: "Now you see the code. Your chip is locked at: 'pretty sure'. Live with your choice."

Export. Save to `assets/launch/visuals/gallery-3-code.png`.

- [ ] **Step 6: Produce gallery-4-heatmap.png**

1. Complete a full 5-question quiz so the results page renders
2. Screenshot the heatmap section (the 3×5 grid)
3. Crop to 1270×760, heatmap visually centered
4. Red-ink annotation pointing to top-left: "↖ top-left = confidently wrong. you have 4 cells here. SEE ME AFTER CLASS."

Export. Save to `assets/launch/visuals/gallery-4-heatmap.png`.

- [ ] **Step 7: Produce gallery-5-verdict.png**

1. Same completed-quiz results page
2. Screenshot a topic card showing a low score and "REVISE" verdict
3. Crop to 1270×760 with the topic card centered
4. Red-ink annotation: "'auth': 0.41. Claude wrote that file last Tuesday. REVISE."

Export. Save to `assets/launch/visuals/gallery-5-verdict.png`.

- [ ] **Step 8: Verify all 5 are present and correctly sized**

```bash
ls -la assets/launch/visuals/gallery-*.png
file assets/launch/visuals/gallery-*.png
```

Expected: all 5 files exist, each reported as `PNG image data, 1270 x 760`.

- [ ] **Step 9: Commit**

```bash
git add assets/launch/visuals/gallery-*.png
git commit -m "feat(launch): PH gallery — 5 images in school-pamphlet style"
```

### Task 3.3: Record 60s demo video

Spec §4.5. Exact shot list, voiceover, and onscreen text are in the spec table.

**Files:**
- Create: `assets/launch/visuals/demo-60s.mp4`

- [ ] **Step 1: Prepare recording environment**

- Close all tabs except `https://examen-demo.fly.dev/demo`
- Set browser to exactly 1920×1080 viewport (use a window-resize plugin or developer tools device mode)
- Hide bookmarks bar
- Use light theme (per the school-pamphlet voice — dark theme can be a follow-up GIF)
- Test microphone — record 5 seconds and play back, confirm clear audio with no hum

- [ ] **Step 2: Prepare script file as a teleprompter**

Create a temporary `script.txt` next to your recording app:

```
0:00 (silence) — wide shot of empty desk
0:04 "Quick question. Do you actually know what your code does?"
0:09 "You merged it. Claude wrote half of it. You're going to be in a code review about it in 23 minutes."
0:15 "Examen runs a 5-question quiz on your own repo."
0:20 "First you say how sure you are. There's no peeking."
0:28 "Then you see the code. Locked in."
0:38 "Five questions. Two stages each. Three minutes."
0:46 "Top-left is the bad one. That's where you were confident… and wrong."
0:55 "Examen. Pip install examen. You will get a D."
```

- [ ] **Step 3: Record the screen sequences**

Use OBS Studio (cross-platform, free) or QuickTime (macOS) or ShareX (Windows).

Record each shot per the spec §4.5 table. Don't try to nail timing perfectly — record extra-long takes and trim in editing.

Sequences to record:
- 4s: empty desk + paper + pencil shot (find any short stock clip OR film with phone; "POP QUIZ" overlay added in edit)
- 5s: `git log --oneline -5` in terminal, with several commits tagged `[claude]`
- 6s: Claude Code session scrolling fast through generated code (real or mock)
- 5s: terminal showing `pip install examen` then `examen serve quiz.json`, browser opens
- 8s: confidence chip selection + lock animation
- 10s: code reveal in stage 2 + answer pick + border flash
- 8s: fast cut of 3 questions (chip → reveal → answer × 3)
- 9s: heatmap fill-in with top-left cell pulse
- 5s: logo + tagline + blinking terminal prompt

- [ ] **Step 4: Record voiceover**

Record voiceover separately (better than mid-screen-capture). Use Audacity (free) or QuickTime / Voice Memo. Read the script from Step 2 in a deadpan, conversational voice. Don't sound like an advertisement.

Save as `voiceover.wav`.

- [ ] **Step 5: Edit**

In OpenShot (free, cross-platform) or DaVinci Resolve (free) or iMovie (macOS) or Shotcut (free):

1. Drop voiceover on the audio track
2. Drop screen recordings on video track
3. Align cuts to voiceover beats (most cuts on word stresses)
4. Add onscreen text per spec §4.5 table ("POP QUIZ", "$ pip install examen", "no erasing", "your chip: pretty sure", "↖ confidently wrong", "you will get a D")
5. Use Caveat font for all "red ink" overlays, Source Serif for "POP QUIZ" / "you will get a D"
6. Add a thin off-white paper border around the browser window (5px frame) on screen-recording clips
7. Export as MP4 (H.264), 1920×1080, 60fps. Target file size: < 25MB for Twitter native upload limit.

Save to `assets/launch/visuals/demo-60s.mp4`.

- [ ] **Step 6: Verify**

```bash
file assets/launch/visuals/demo-60s.mp4
ffprobe -v error -show_entries format=duration,size,bit_rate \
   -show_entries stream=width,height,r_frame_rate \
   assets/launch/visuals/demo-60s.mp4
```

Expected: duration 58–62s, width 1920, height 1080, file size under 25MB.

- [ ] **Step 7: Commit**

```bash
git add assets/launch/visuals/demo-60s.mp4
git commit -m "feat(launch): 60s scripted demo video"
```

### Task 3.4: Export 15s GIF from demo video

Spec §4.5 last block.

**Files:**
- Create: `assets/launch/visuals/demo-15s.gif`

- [ ] **Step 1: Identify the three moments**

Per spec §4.5: chip selection + lock, code reveal with locked chip, heatmap fill with top-left pulse. From the 60s video these correspond roughly to:
- 0:20 – 0:24 (chip lock)
- 0:30 – 0:35 (code reveal)
- 0:48 – 0:55 (heatmap pulse)

- [ ] **Step 2: Extract the segments**

```bash
ffmpeg -i assets/launch/visuals/demo-60s.mp4 -ss 00:00:20 -t 4 -c copy /tmp/seg1.mp4
ffmpeg -i assets/launch/visuals/demo-60s.mp4 -ss 00:00:30 -t 5 -c copy /tmp/seg2.mp4
ffmpeg -i assets/launch/visuals/demo-60s.mp4 -ss 00:00:48 -t 7 -c copy /tmp/seg3.mp4
```

- [ ] **Step 3: Concatenate**

Create `/tmp/concat.txt`:

```
file '/tmp/seg1.mp4'
file '/tmp/seg2.mp4'
file '/tmp/seg3.mp4'
```

```bash
ffmpeg -f concat -safe 0 -i /tmp/concat.txt -c copy /tmp/concat.mp4
```

- [ ] **Step 4: Convert to GIF (high-quality palette method)**

```bash
ffmpeg -i /tmp/concat.mp4 -vf "fps=15,scale=900:-1:flags=lanczos,palettegen" /tmp/palette.png
ffmpeg -i /tmp/concat.mp4 -i /tmp/palette.png \
   -filter_complex "fps=15,scale=900:-1:flags=lanczos[x];[x][1:v]paletteuse" \
   assets/launch/visuals/demo-15s.gif
```

- [ ] **Step 5: Verify size**

```bash
ls -lh assets/launch/visuals/demo-15s.gif
```

Expected: under 8 MB (Twitter GIF auto-converts above this; keep it small for HN-friendly embeds).

If over 8 MB, re-run Step 4 with `scale=720:-1` and/or `fps=12`.

- [ ] **Step 6: Clean tmp files**

```bash
rm /tmp/seg*.mp4 /tmp/concat.mp4 /tmp/palette.png /tmp/concat.txt
```

- [ ] **Step 7: Commit**

```bash
git add assets/launch/visuals/demo-15s.gif
git commit -m "feat(launch): 15s GIF — chip / reveal / heatmap"
```

### Task 3.5: Submit Product Hunt "coming soon" page

PH allows submitting a "coming soon" page weeks in advance, which collects notify-on-launch signups. Free reach.

- [ ] **Step 1: Open the PH submission form**

Open https://www.producthunt.com/products/new in browser. Sign in if needed.

- [ ] **Step 2: Fill in the form**

Use:
- Name: `Examen`
- Tagline: from `assets/launch/copy/ph-tagline.md`
- Topics: Developer Tools, Artificial Intelligence, Open Source
- Website: `https://examen-demo.fly.dev/`
- Description: from `assets/launch/copy/ph-tagline.md`
- Gallery: upload all 5 PNGs from `assets/launch/visuals/gallery-*.png` in numerical order
- Maker: yourself
- Coming soon page: ENABLE

Save as draft, mark as "Coming soon".

- [ ] **Step 3: Verify the public page renders**

After save, PH gives you a URL like `https://www.producthunt.com/products/examen/coming-soon`. Open it in incognito. Confirm: tagline visible, gallery images load, "Notify me" button present.

- [ ] **Step 4: Record in decisions.md**

```markdown
## Product Hunt coming-soon page
- Submitted on: <date>
- URL: <coming-soon URL from PH>
- Notify signups as of T-1: <fill in at T-1>
```

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): PH coming-soon page submitted"
```

---

## Phase 4 — Pre-launch warming (T-10 → T-1)

Calendar-driven runbook. Each task is a single timed action with a deliverable. Per spec §5.

### Task 4.1: T-10 — Send newsletter outreach

- [ ] **Step 1: Open the recipient list and DM-template files**

Files: `assets/launch/outreach/recipients.md`, `assets/launch/outreach/dm-templates.md`.

- [ ] **Step 2: For each newsletter recipient (rows 16–25), send Variant A**

For each row in the "Newsletters" section of the recipients table:

1. Open the template from `dm-templates.md` Variant A.
2. Customize the `[Name]` placeholder to the actual editor's first name.
3. Customize `[Tuesday Date]` to the launch date pinned in Task 0.6.
4. Customize the "genuine specific compliment about a recent issue" — read the latest issue of that newsletter and reference something specific. Generic compliments are visible from a mile away.
5. Send via the contact channel listed in the table (email address, web form, or Twitter DM).
6. Mark "Sent at" in the table with the timestamp.

- [ ] **Step 3: Commit recipient tracking after each send**

After sending all 10:

```bash
git add assets/launch/outreach/recipients.md
git commit -m "docs(launch): T-10 newsletter outreach sent"
```

### Task 4.2: T-7 — Post T-7 teaser tweet

- [ ] **Step 1: Open the teaser file**

File: `assets/launch/copy/teaser-tweets.md`. Use the T-7 block.

- [ ] **Step 2: Post the tweet**

Compose a new tweet on `https://twitter.com/compose/tweet`. Paste the T-7 body. Attach `assets/launch/visuals/demo-15s.gif` (drag-and-drop into the compose box).

Post.

- [ ] **Step 3: Record the URL**

Copy the tweet URL. Append to `assets/launch/decisions.md`:

```markdown
## Teaser tweets
- T-7: <URL> — posted <date>
```

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): T-7 teaser tweet posted"
```

### Task 4.3: T-3 — Post T-3 teaser tweet

- [ ] **Step 1: Open the teaser file**

Use the T-3 block from `assets/launch/copy/teaser-tweets.md`.

- [ ] **Step 2: Capture the heatmap screenshot referenced in the tweet**

If not already saved, take a screenshot of the results-screen heatmap with red top-left cells. Save to `assets/launch/visuals/heatmap-teaser.png`.

- [ ] **Step 3: Post**

Paste the T-3 body. Attach `assets/launch/visuals/heatmap-teaser.png`. Post.

- [ ] **Step 4: Record the URL**

Append to `assets/launch/decisions.md`:

```markdown
- T-3: <URL> — posted <date>
```

```bash
git add assets/launch/decisions.md assets/launch/visuals/heatmap-teaser.png
git commit -m "docs(launch): T-3 teaser tweet posted"
```

### Task 4.4: T-3 — Send Twitter DMs to named accounts

- [ ] **Step 1: Open templates**

`assets/launch/outreach/dm-templates.md` Variants B and D.

- [ ] **Step 2: For each Twitter account (rows 1–15) per its assigned variant**

For each row in the "Twitter/X accounts" section of `recipients.md`:

1. Use the variant assigned in the table (B for most, D for Mitchell-tier cred accounts).
2. Personalize `[Name]` to the first name.
3. Open the recipient's Twitter profile.
4. Send DM. If DMs are closed: skip (those will be at-mentioned on launch day, not DM'd).
5. Mark "Sent at" in the table.

For rows marked "(mention only)" (e.g., @karpathy, @anthropicAI), don't DM — they'll be tagged on the launch-day tweet (Task 5.9).

For row 11 (AI Tinkerers Slack), post the launch announcement in the `#show-and-tell` channel of the AI Tinkerers Slack workspace, using a softer version of the Variant B copy.

- [ ] **Step 3: Commit recipient tracking**

```bash
git add assets/launch/outreach/recipients.md
git commit -m "docs(launch): T-3 Twitter DMs sent"
```

### Task 4.5: T-3 — Soft post on Lobsters

- [ ] **Step 1: Sign in to lobste.rs**

Lobsters is invite-only. If you don't have an invite, skip this task and mark in decisions.md.

- [ ] **Step 2: Post the hosted-demo link in the `show` tag**

Title: `Show Lobsters: Examen, a quiz tool for your own codebase`. URL: `https://examen-demo.fly.dev/`. Add `show` tag.

Skip the joke / pamphlet voice here — Lobsters is snobby in a craft-respecting way. Lead with the mechanic, not the tagline. Comment thread is where you can be a person.

- [ ] **Step 3: Record**

Append to `decisions.md`:

```markdown
## Lobsters
- Posted on: <date> | <URL> | <or> SKIPPED — no invite
```

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): T-3 Lobsters post"
```

### Task 4.6: T-1 — Post T-1 teaser tweet

- [ ] **Step 1: Post the T-1 tweet from `teaser-tweets.md`**

Attach the demo-60s.mp4 (native video upload, not a link).

If the PH "coming soon" page from Task 3.5 is still live, link it.

- [ ] **Step 2: Record URL**

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): T-1 teaser tweet posted"
```

### Task 4.7: T-1 — Send friend DMs

- [ ] **Step 1: Open Variant E template**

`assets/launch/outreach/dm-templates.md` Variant E.

- [ ] **Step 2: Send to each name in the "Friends" section of `recipients.md`**

Use Signal / iMessage / WhatsApp — whatever channel each friend prefers. Casual, no formality. Be specific: "on launch morning, if you've got 30 seconds, upvote and a one-line real comment helps a lot."

Mark "Sent at" in the table.

- [ ] **Step 3: Commit**

```bash
git add assets/launch/outreach/recipients.md
git commit -m "docs(launch): T-1 friend DMs sent"
```

### Task 4.8: T-1 — Final hosted-demo smoke

- [ ] **Step 1: Repeat the desktop + mobile incognito smoke from Task 2.4**

If anything fails: STOP and fix before launch. Even small visual glitches matter — PH visitors give you 5 seconds.

- [ ] **Step 2: Pre-warm Fly.io to 2 machines**

```bash
fly scale count 2
```

(Should already be at 2 from Task 2.3, but verify.)

- [ ] **Step 3: Verify health from 2+ geographic regions**

```bash
curl -s https://examen-demo.fly.dev/healthz   # local
# Ask a friend in a different region to also curl it.
```

Expected: `ok` returned in <500ms.

- [ ] **Step 4: Update decisions.md**

```markdown
## T-1 smoke
- Desktop: PASS
- Mobile:  PASS
- Health check from 2nd region: PASS
- Pre-warm to 2 machines: VERIFIED
```

```bash
git add assets/launch/decisions.md
git commit -m "docs(launch): T-1 final smoke PASS"
```

### Task 4.9: T-1 evening — sleep before 11pm

Not a code task. Set an alarm for 11:50pm PT. Launch starts at 12:01am PT. Do not stay up tweaking.

---

## Phase 5 — Launch day (T+0)

Timed runbook. All times **PT**. Each task is a single timed action with a verification step.

### Task 5.1: 12:00am PT — Setup

- [ ] At keyboard. Coffee made.
- [ ] Open tabs in this order:
  - PH dashboard (`https://www.producthunt.com/maker`)
  - Twitter compose
  - HN submit form (`https://news.ycombinator.com/submit`) — but don't post yet
  - The "coming soon" page (to flip it to "live")
  - The copy files in a text editor: ph-first-comment.md, show-hn-post.md, launch-day-tweet.md
  - `https://examen-demo.fly.dev/` in one tab and `https://examen-demo.fly.dev/healthz` in another (refresh every few minutes during launch)
- [ ] Phone on silent, on a separate desk if possible.

### Task 5.2: 12:01am PT — Publish PH post

- [ ] **Step 1:** On PH dashboard, locate the "Coming Soon" entry for Examen.
- [ ] **Step 2:** Click "Launch" / "Publish".
- [ ] **Step 3:** Confirm the post is live: visit the public URL in incognito. Verify gallery loads, tagline shows, "Visit" button works (loads demo).
- [ ] **Step 4:** Copy the public PH URL. Have it pasteable.

### Task 5.3: 12:06am PT — Post PH first comment

- [ ] **Step 1:** Open `assets/launch/copy/ph-first-comment.md`. Copy entire body.
- [ ] **Step 2:** Paste as the first comment on the PH post.
- [ ] **Step 3:** Verify it rendered correctly (formatting, links clickable).

### Task 5.4: 12:10am PT — Tweet "we're live"

- [ ] **Step 1:** Compose tweet:
  ```
  live on Product Hunt → <PH URL from Task 5.2>

  it's a quiz tool for your own codebase. you rate confidence first,
  then see the code, then answer. heatmap of your lies on the way out.

  built it because I kept failing my own code reviews.
  ```
- [ ] **Step 2:** Attach `assets/launch/visuals/demo-60s.mp4` (native upload — drag-drop, NOT a link).
- [ ] **Step 3:** Post.

### Task 5.5: 12:15am PT — Send launch URL to friends

- [ ] **Step 1:** Open the friend DMs from Task 4.7 (Signal / iMessage threads).
- [ ] **Step 2:** Send: "we're live — <PH URL>". Nothing else needed; they know what to do.

### Task 5.6: 12:30am – 2am PT — First-wave reply cadence

- [ ] **Stay on the PH dashboard refreshing every 60–90 seconds.**
- [ ] **Reply to every comment within 20 minutes.**
- [ ] **Substance over politeness.** If someone asks a real question, answer with a real specific answer. If they object, use the pre-prepared bad-faith reply pattern from spec §6.
- [ ] **Do NOT reply to your own first comment with a "thanks!" — that wastes the comment count.**
- [ ] **Around 2am**, if PH rank is stable in top 10, sleep. Comments will lull naturally between 2am–5am PT.

### Task 5.7: 6:30am PT — Post Show HN

- [ ] **Step 1:** Open `assets/launch/copy/show-hn-post.md`.
- [ ] **Step 2:** On https://news.ycombinator.com/submit:
  - Title: paste the Title line from the file
  - URL: leave blank (this is a Show HN with body, not just a link)
  - Text: paste the Body
- [ ] **Step 3:** Submit.

### Task 5.8: 6:35am PT — First comment on Show HN

- [ ] **Step 1:** Open the same `assets/launch/copy/ph-first-comment.md`.
- [ ] **Step 2:** Lightly adapt: replace "hi PH" with "hi HN", change "What I'd love your eyes on" to "Try the hosted demo (no install)" etc — same substance, HN voice.
- [ ] **Step 3:** Post as the first comment on the Show HN thread.

### Task 5.9: 8:00am PT — Launch-day tweet

- [ ] **Step 1:** Open `assets/launch/copy/launch-day-tweet.md`. Substitute `<PH URL>` and `<Show HN URL>` placeholders.
- [ ] **Step 2:** Attach `demo-60s.mp4` again (separate tweet from Task 5.4 — wider reach).
- [ ] **Step 3:** In the tweet body, at-mention the "mention only" accounts from recipients.md (rows 14, 15: @anthropicAI, @karpathy). Be tasteful — at-mention only those whose connection to the launch is obvious.
- [ ] **Step 4:** Post.

### Task 5.10: 8:30am – 6:00pm PT — Reply-thread drip

Approximately every 30 minutes, reply to your own launch tweet (Task 5.9) with one "the design decision behind X" angle. Pre-write these on launch morning, post on a timer.

Suggested angles (write your own version of each in plain voice):
- 8:30 — Why a forced confidence rating BEFORE seeing the code (Tetlock-style calibration, not just measurement)
- 9:00 — Why a 3×5 heatmap and not a single score (the top-left quadrant is the actionable insight)
- 9:30 — Why no AI grading (the runner stays deterministic; the AI-side is the skill that generates artifacts)
- 10:00 — Why local-only, no telemetry (the calibration data is private)
- 10:30 — How the v0.2.0 UI redesign got here (link to the design spec)
- 11:00 — Why the school-pamphlet voice (everyone has failed an exam; the metaphor is older than software)
- 11:30 — What I learned from one launch-morning user comment (specific real example, post on the fly)
- 12:00 — Lunch break, no tweet
- 12:30 — r/programming and r/LocalLLaMA submission times
- 1:00–6:00 — Reply to comments on PH and HN as they come; less proactive tweeting

### Task 5.11: 12:30pm PT — Reddit submissions

- [ ] **Step 1: r/programming**

Submit to https://www.reddit.com/r/programming/submit. Title: `Show: Examen – a quiz tool for your own codebase (you will get a D)`. URL: PH URL. Add `show` flair if available.

- [ ] **Step 2: r/LocalLLaMA**

Submit to https://www.reddit.com/r/LocalLLaMA/submit. Title: `Examen – local-only quiz tool that tests whether you understand the code your LLM wrote (open source, MIT)`. URL: GitHub URL (Reddit favors GitHub links over PH for this audience). 

Note: r/MachineLearning explicitly disallows tool launches without research framing — skip.

- [ ] **Step 3: Engage with comments for 30 minutes after each post**

Reddit comment threads die fast; first-hour engagement is everything.

### Task 5.12: 6:00pm PT — Thank-you tweet with current rank

- [ ] **Step 1:** Screenshot the current PH leaderboard showing Examen's position.
- [ ] **Step 2:** Compose:
  ```
  6pm PT update — Examen is #<N> on Product Hunt today.

  thank you to everyone who tried the demo, dropped a real comment,
  or just thought the heatmap was funny. cold-start launches feel
  impossible until they aren't.

  <screenshot>
  ```
- [ ] **Step 3:** Post.

### Task 5.13: 10:00pm PT — Drop dead

- [ ] **Step 1:** Stop refreshing dashboards.
- [ ] **Step 2:** The launch is what it is at this point. Sleep.
- [ ] **Step 3:** Set alarm for next morning.

### Task 5.14: Pivot plays (use as triggered)

These execute based on PH rank, not clock time.

- [ ] **Hour 4 (4am PT), rank > 10**: It's nighttime in the US. Do not pivot. Sleep.
- [ ] **Hour 8 (8am PT), rank > 10**: Post one "design constraint that made it interesting" tweet — a non-launch-flavored thread that draws attention back to the launch.
- [ ] **Hour 12 (12pm PT), rank > 20**: Quietly DM ~5 power accounts the demo link with NO ask: "you might enjoy this — no need to share." If they do, great. If they don't, no harm. Do not panic-post.

### Task 5.15: Bad-faith comment handling

Pre-prepared replies for the predictable objections. Have them ready as text snippets.

- [ ] **"Just another AI tool"** → Reply per spec §6: "Fair! The mechanic is older than LLMs — forced confidence rating is from forecasting / Tetlock. The only thing 'AI' about it is that LLM-generated code is what most exposed the comprehension debt. The skill that generates the quiz is Claude-based, but the runner is just Python + JSON."

- [ ] **"Why not just read the code more carefully?"** → "Same reason flashcards beat 're-read your notes'. Active recall + confidence calibration > passive review."

- [ ] **"This will be obsolete in 6 months when [Cursor/Copilot/Claude] ships this"** → "Possible. In the meantime: `pip install examen`, runs locally, no telemetry, MIT. Use it or don't."

---

## Phase 6 — Post-launch (T+1 → T+14)

### Task 6.1: T+1 morning — Post-launch thank-you tweet

- [ ] **Step 1:** Screenshot the final PH leaderboard (24-hour rank).
- [ ] **Step 2:** Compose:
  ```
  24-hour wrap from yesterday's launch.

  Examen ended at #<N> on Product Hunt.
  <X> stars on GitHub. <Y> hosted-demo sessions.
  <Z> people pip-installed it.

  the comment that hit hardest: "<quote one real comment>"

  thank you. more soon.
  ```
- [ ] **Step 3:** Post.

### Task 6.2: T+1 PM — Draft "what I learned" blog post

- [ ] **Step 1:** Open the outline from spec §7 ("The 'what I learned' blog post outline").
- [ ] **Step 2:** Write a ~1,200 word draft. Quote 3-4 specific real comments from PH/HN with permission asked or accounts anonymized.
- [ ] **Step 3:** Save draft to `docs/superpowers/blog/post-launch-what-i-learned.md`.
- [ ] **Step 4:** Commit:
  ```bash
  git add docs/superpowers/blog/post-launch-what-i-learned.md
  git commit -m "docs(blog): draft 'what I learned' post-launch post"
  ```

### Task 6.3: T+2 — Follow up with newsletter editors

- [ ] **Step 1:** Open `assets/launch/outreach/recipients.md`. Look at the Newsletters section.
- [ ] **Step 2:** For any editor who hasn't replied, send ONE polite nudge:
  ```
  Subject: re: examen — quick nudge
  Hi [Name], landed at #<N> on PH yesterday and just wanted to circle back
  in case the previous email got buried. Demo: <URL>. No worries if not
  a fit. Thanks again for [specific compliment].
  ```
- [ ] **Step 3:** Mark in the table. One nudge max. Do not chase further.

### Task 6.4: T+3 — Publish the "what I learned" post

- [ ] **Step 1:** Polish the Task 6.2 draft based on T+2 reflection.
- [ ] **Step 2:** Publish to personal blog or as a GitHub gist if no blog. Get a public URL.
- [ ] **Step 3:** Cross-post a thread version on Twitter (5–7 tweets, the most striking insights).
- [ ] **Step 4:** Optional second Show HN ONLY if first one underperformed (< 50 points). Title: "Show HN: What I learned from a cold-start launch of a quiz tool for AI-generated code". Submit the blog post URL.

### Task 6.5: T+5 — Send podcast pitches

- [ ] **Step 1:** Open `assets/launch/outreach/dm-templates.md` Variant C.
- [ ] **Step 2:** Send to 3 podcasts (per spec §7):
  - Latent Space — swyx@latent.space (or via @swyx DM)
  - Practical AI — via https://changelog.com/practicalai/contact
  - ChangeLog — via https://changelog.com/contact
- [ ] **Step 3:** Mark in recipients.md.

### Task 6.6: T+7 — Public numbers update

- [ ] **Step 1:** Run:
  ```bash
  pip download --no-deps --dest /tmp/pipdl examen 2>&1 | tail -3
  # Use https://pypistats.org/packages/examen for download counts
  ```
- [ ] **Step 2:** Pull GitHub stars count from `https://api.github.com/repos/abhiksark/examen`.
- [ ] **Step 3:** Pull hosted-demo session count from Fly.io logs (`fly logs --no-tail | grep "POST /session/start" | wc -l`).
- [ ] **Step 4:** Tweet:
  ```
  one week after launch:
  - <N> github stars
  - <M> pypi installs
  - <K> hosted-demo sessions

  the part that surprised me: <one specific observation>

  if you tried it and have feedback, my DMs are open.
  ```
- [ ] **Step 5:** Update README with a "Press" or "Numbers" section linking the launch tweet and post.

### Task 6.7: T+14 — Write post-mortem retro

**Files:**
- Create: `docs/superpowers/retros/<launch-date>-ph-launch-retro.md`

- [ ] **Step 1:** Create the retro file with this structure:

```markdown
<!-- docs/superpowers/retros/<launch-date>-ph-launch-retro.md -->

# Examen PH launch — post-mortem

**Launch date:** YYYY-MM-DD
**Approach taken:** Studio Launch (cold start, asset-as-megaphone)
**Voice:** school-pamphlet self-roast — "you will get a D"

## Final metrics (T+7)

| Metric | Floor | Target | Result | Verdict |
|---|---|---|---|---|
| PH rank end-of-day-1 | top 20 | top 10 | #<N> | <hit/miss/exceed> |
| GitHub stars (week) | 200 | 500 | <X> | |
| PyPI installs (week) | 50 | 200 | <Y> | |
| Hosted demo sessions (week) | 300 | 1,500 | <Z> | |
| HN points (Show HN) | 50 | 200 | <P> | |
| Named-account boosts | 0 | 1 | <list> | |

## What worked

- (3-5 specific things, with evidence)

## What didn't

- (3-5 specific things, with evidence)

## Single biggest surprise

(One paragraph. The thing you'd tell a friend if they asked "how was the launch?")

## What I'd do differently

- (Specific, actionable lessons)

## Next move

(Based on the decision tree in spec §8: ship a follow-up / address a specific friction / accept the cold-start hypothesis is wrong.)
```

- [ ] **Step 2:** Fill it in based on actual data.

- [ ] **Step 3:** Commit:
  ```bash
  git add docs/superpowers/retros/<launch-date>-ph-launch-retro.md
  git commit -m "docs(retro): PH launch post-mortem"
  ```

---

## Out-of-scope reminders (do not slip into these mid-execution)

Per spec §10, the following are explicitly OUT OF SCOPE for this launch. If you find yourself reaching for any of them mid-execution, the answer is no:

- SaaS version
- Team / org features
- AI-graded answers
- Mobile app, login, accounts
- Pricing page
- Twitter "wall of love" embed
- Paid features
- Animated-gradient landing page
- Slack integration
- "Enterprise" tier
- Discord server (defer to T+30 if real demand)

If a launch-day comment proposes one of these and it's tempting: write it down on a sticky note for the post-mortem (Task 6.7), and reply on the thread with a short "noted — not for v1, possibly later." Do not pivot.

---

*End of plan. Total: 6 phases, 40 tasks. Execute via `superpowers:subagent-driven-development`.*
