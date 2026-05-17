#!/usr/bin/env bash
# scripts/smoke-hosted-demo.sh
#
# Automated smoke test for the hosted examen demo. Run after `make deploy`
# (or `fly deploy`) to verify the landing page, demo route, and healthz are
# all responsive before claiming the deploy is live.
#
# Usage:   ./scripts/smoke-hosted-demo.sh [URL]
# Default: https://examen-demo.fly.dev

set -euo pipefail

URL="${1:-https://examen-demo.fly.dev}"

pass=0
fail=0

check() {
  local label="$1"
  local cmd="$2"
  if eval "$cmd" >/dev/null 2>&1; then
    echo "  PASS  $label"
    pass=$((pass + 1))
  else
    echo "  FAIL  $label"
    fail=$((fail + 1))
  fi
}

echo "Smoke-testing $URL"
echo "---"

check "/healthz returns 'ok' in under 5s" \
  "[ \"\$(curl -sS --max-time 5 $URL/healthz)\" = ok ]"

check "/ returns 200 (landing page)" \
  "[ \"\$(curl -sS -o /dev/null -w '%{http_code}' --max-time 10 $URL/)\" = 200 ]"

check "/ body contains the tagline" \
  "curl -sS --max-time 10 $URL/ | grep -qi 'you will get a D'"

check "/ body contains the 'Take a demo quiz' CTA" \
  "curl -sS --max-time 10 $URL/ | grep -q 'Take a demo quiz'"

check "/demo returns 200 (redirect chain resolves)" \
  "[ \"\$(curl -sSL -o /dev/null -w '%{http_code}' --max-time 10 $URL/demo)\" = 200 ]"

check "/demo body contains the 'Begin' button" \
  "curl -sSL --max-time 10 $URL/demo | grep -q 'Begin'"

check "/demo body contains the hosted-demo banner" \
  "curl -sSL --max-time 10 $URL/demo | grep -qi 'hosted demo'"

check "/demo body contains pip install hint" \
  "curl -sSL --max-time 10 $URL/demo | grep -q 'pip install examen'"

check "static CSS loads (200)" \
  "[ \"\$(curl -sS -o /dev/null -w '%{http_code}' --max-time 10 $URL/static/examen.css)\" = 200 ]"

echo "---"
echo "$pass passed, $fail failed"
exit "$fail"
