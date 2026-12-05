#!/usr/bin/env bash
# Optional shellcheck gate for scripts/ and examples/.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

if ! command -v shellcheck >/dev/null 2>&1; then
  echo "shellcheck not installed; skip (install shellcheck to enable)" >&2
  exit 0
fi

echo "== shellcheck =="
# -x follows sourced files when the source directive is present
shellcheck -x scripts/*.sh examples/*.sh run_tests.sh
echo "SHELLCHECK OK"
