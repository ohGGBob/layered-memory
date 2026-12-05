#!/usr/bin/env bash
# Create/update the local editable install + optional dev tools. No publish.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
fi
.venv/bin/pip install -U pip setuptools wheel
.venv/bin/pip install -e . --no-deps
.venv/bin/pip install -e '.[dev]'

echo "Optional host tools (Debian/Ubuntu): sudo apt-get install -y make shellcheck"
echo "Then: make verify   # or: bash scripts/check_morning.sh"
echo "BOOTSTRAP OK"
