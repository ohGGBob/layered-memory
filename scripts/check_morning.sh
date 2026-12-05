#!/usr/bin/env bash
# Morning consistency checks from ACCEPTANCE-DRAFT / REVIEW-INDEX.
# Exit 0 only if all gates pass.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
SNAP="${MORNING_SNAPSHOT:-/workspace/layered-memory-morning-snapshot}"
UPSTREAM_SHA="9be6b577160eea93c81e575ce1316dbec7a9be92204cb9890b40a9eb8ac306bb"
# service.py after 2026-12-05 morning footgun fixes (permission / observed / confirm-expired)
SERVICE_SHA="bb1306a9c29a333ef9719a9de2963ac8df760a09e91a469b6cd4256b6989a4af"

echo "== upstream baseline intact =="
test -f upstream/layered_memory.py
got_up="$(sha256sum upstream/layered_memory.py | awk '{print $1}')"
test "$got_up" = "$UPSTREAM_SHA"

echo "== service.py expected divergence from upstream =="
if cmp -s upstream/layered_memory.py src/layered_memory/service.py; then
  echo "ERROR: service.py unexpectedly identical to upstream; morning fixes missing?" >&2
  exit 1
fi
got_svc="$(sha256sum src/layered_memory/service.py | awk '{print $1}')"
test "$got_svc" = "$SERVICE_SHA"
echo "upstream=$got_up"
echo "service=$got_svc (diverged; expected)"

echo "== unit tests =="
if [[ -x .venv/bin/python ]]; then
  .venv/bin/python -m unittest discover -s tests -q
else
  PYTHONPATH=src python3 -m unittest discover -s tests -q
fi

echo "== examples =="
bash examples/run_all.sh >/tmp/lm-morning-examples.out
tail -1 /tmp/lm-morning-examples.out | grep -q 'ALL EXAMPLES OK'

if [[ -d "$SNAP" ]]; then
  echo "== snapshot hygiene ($SNAP) =="
  test ! -e "$SNAP/.venv"
  # snapshot must match live tree service + keep upstream baseline
  cmp -s upstream/layered_memory.py "$SNAP/upstream/layered_memory.py"
  cmp -s src/layered_memory/service.py "$SNAP/src/layered_memory/service.py"
  if command -v rg >/dev/null 2>&1; then
    if rg -n 'BEGIN (RSA |OPENSSH )?PRIVATE KEY|AKIA[0-9A-Z]{16}' "$SNAP" --glob '!.venv/**' >/tmp/lm-morning-secrets.out 2>/dev/null; then
      echo "secret-like matches in snapshot:" >&2
      cat /tmp/lm-morning-secrets.out >&2
      exit 1
    fi
  fi
else
  echo "== snapshot missing at $SNAP (skip hygiene) =="
fi

echo "== packaging (local wheel, throwaway venv; no publish) =="
bash scripts/check_packaging.sh

echo "MORNING CHECKS OK"
