#!/usr/bin/env bash
# Optional static typing gate. Does not modify sources.
# Installs mypy into the project venv if missing (dev-only).
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT"

if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -U pip setuptools wheel -q
  .venv/bin/pip install -e . --no-deps -q
fi

if [[ ! -x .venv/bin/mypy ]]; then
  echo "installing mypy into .venv (dev)..."
  .venv/bin/pip install -q 'mypy>=1.8'
fi

echo "== mypy (src/layered_memory) =="
.venv/bin/mypy src/layered_memory
echo "TYPES OK"
