<!-- assets/launch/decisions.md -->
# Launch operational decisions

Filled in by the user during Phase 0 of the implementation plan
(`docs/superpowers/plans/2026-05-17-product-hunt-launch-implementation.md`).

This file is the single source of truth for every variable downstream
tasks need (package name, URLs, dates, account identities).

---

## PyPI package name (Task 0.1)

- Verified available on: `<YYYY-MM-DD>`
- Decided name: `examen`  ← change to `examen-quiz` if `examen` is taken
- Install command users will see: `pip install examen`

## GitHub repo visibility (Task 0.2)

- Verified public on: `<YYYY-MM-DD>`
- Canonical URL: https://github.com/abhiksark/examen

## Fly.io (Task 0.3)

- Account verified on: `<YYYY-MM-DD>`
- Hard spend cap (Billing dashboard): $20/month
- App name: `examen-demo` (must match `fly.toml`)
- Region: `sea` (Seattle — closest to North America PH peak)

## Identity (Task 0.4)

- Launch Twitter handle: @abhiksark
- PyPI maintainer email: abhiksark@gmail.com
- PyPI API token storage: `<keychain | ~/.pypirc>`

## Domain (Task 0.5)

- Landing page URL (launch): https://examen-demo.fly.dev/
- Demo URL  (launch):         https://examen-demo.fly.dev/demo
- Custom domain: DEFERRED to post-launch

## Launch date (Task 0.6)

- Launch Tuesday (T+0): `<YYYY-MM-DD>`
- T-10 (newsletter outreach): `<YYYY-MM-DD>`
- T-7  (first teaser tweet):  `<YYYY-MM-DD>`
- T-3  (DM sweep):            `<YYYY-MM-DD>`
- T-1  (final smoke + sleep): `<YYYY-MM-DD>`

---

## PyPI publish (Task 1.8)

- Published on: `<YYYY-MM-DD>`
- Verified install on a clean venv: `<YYYY-MM-DD>`
- PyPI URL: https://pypi.org/project/examen/0.2.0/

## Hosted demo (Tasks 2.3 / 2.4 / 2.6)

- Provisioned on: `<YYYY-MM-DD>`
- Pre-warmed to 2 machines: `<YYYY-MM-DD>`
- Desktop incognito smoke (Task 2.4):  PASS / FAIL on `<YYYY-MM-DD>`
- Mobile  incognito smoke (Task 2.4):  PASS / FAIL on `<YYYY-MM-DD>`
- Redeploy with full landing (2.6):    PASS / FAIL on `<YYYY-MM-DD>`
- Health-check from 2nd region (T-1):  PASS / FAIL on `<YYYY-MM-DD>`

## Product Hunt coming-soon page (Task 3.5)

- Submitted on: `<YYYY-MM-DD>`
- URL: `<paste coming-soon page URL>`
- Notify signups as of T-1: `<count>`

## Teaser tweet URLs (Phase 4)

- T-7 tweet URL: `<paste>`
- T-3 tweet URL: `<paste>`
- T-1 tweet URL: `<paste>`

## Lobsters (Task 4.5)

- Posted on / SKIPPED (no invite): `<YYYY-MM-DD or note>`
- URL (if posted): `<paste>`

---

## Launch-day result tally (fill in T+1 morning, Task 6.1)

- PH rank end-of-day-1:        `<#N>`
- PH upvotes:                  `<count>`
- Show HN points:              `<count>`
- Show HN comments:            `<count>`
- GitHub stars added (24h):    `<count>`
- PyPI installs (24h):         `<count>`
- Hosted-demo sessions (24h):  `<count>`
- Named-account boosts:        `<list>`
