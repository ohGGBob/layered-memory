#!/usr/bin/env bash
# Run every operator example against temp DBs. Exit non-zero on first failure.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
for script in operator_walkthrough.sh batch_roundtrip.sh correct_summary_footgun.sh optin_042.sh; do
  echo "===== examples/${script} ====="
  bash "examples/${script}"
done
echo "ALL EXAMPLES OK"
