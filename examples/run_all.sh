#!/usr/bin/env bash
# Run every operator example against temp DBs. Exit non-zero on first failure.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
for script in operator_walkthrough.sh batch_roundtrip.sh correct_summary_footgun.sh optin_042.sh; do
  echo "===== examples/${script} ====="
  bash "examples/${script}"
done
echo "===== examples/api_optin_042.py ====="
if [[ -x .venv/bin/python ]]; then PY=.venv/bin/python; else PY=python3; export PYTHONPATH="${ROOT}/src${PYTHONPATH:+:$PYTHONPATH}"; fi
"$PY" examples/api_optin_042.py
echo "ALL EXAMPLES OK"
