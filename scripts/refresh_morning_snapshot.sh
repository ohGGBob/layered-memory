#!/usr/bin/env bash
# Refresh the authoring-box morning snapshot mirror (no git, no publish).
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
SNAP="${MORNING_SNAPSHOT:-/workspace/layered-memory-morning-snapshot}"
cd "$ROOT"

mkdir -p "$SNAP"
tmp="$(mktemp -d "${TMPDIR:-/tmp}/lm-snap.XXXXXX")"
cleanup() { rm -rf "$tmp"; }
trap cleanup EXIT

tar -C "$ROOT" \
  --exclude='.git' --exclude='.venv' --exclude='build' --exclude='dist' \
  --exclude='__pycache__' --exclude='*.egg-info' --exclude='.mypy_cache' \
  --exclude='.pytest_cache' --exclude='coverage-report/html' --exclude='.coverage' \
  -cf - . | tar -C "$tmp" -xf -

find "$SNAP" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
# Move payload into SNAP
shopt -s dotglob nullglob
mv "$tmp"/* "$SNAP"/
shopt -u dotglob nullglob

test ! -e "$SNAP/.venv"
test -f "$SNAP/upstream/layered_memory.py"
test -f "$SNAP/src/layered_memory/service.py"
echo "Refreshed morning snapshot at $SNAP"
