#!/usr/bin/env bash
# Smoke walkthrough for a morning reviewer. Uses a temp DB.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="${ROOT}/.venv/bin/layered-memory"
if [[ ! -x "$PY" ]]; then
  PY="${ROOT}/.venv/bin/python -m layered_memory"
fi
DB="$(mktemp /tmp/lm-example.XXXXXX.db)"
REC="$(mktemp /tmp/lm-example.XXXXXX.json)"
NOW=8640000
cleanup() { rm -f "$DB" "$REC"; }
trap cleanup EXIT

echo "== record =="
"$PY" --db "$DB" --owner u --session s --project p --now "$NOW" \
  record --question meal --answer '猪脚饭' --source-key meal \
  --summary '猪脚饭' --field address=新港西路 | tee "$REC"

MID=$("$ROOT/.venv/bin/python" -c "import json,sys; print(json.load(open(sys.argv[1]))['admission']['memory_id'])" "$REC")
VER=$("$ROOT/.venv/bin/python" -c "import json,sys; print(json.load(open(sys.argv[1]))['admission']['version'])" "$REC")

echo "== search / read-fields / classify / append / audit =="
# Note: weak/aged search hits may be L1 with summary=null; append fails at started+75d.
"$PY" --db "$DB" --owner u --session s --project p --now "$NOW" search 猪脚饭
"$PY" --db "$DB" --owner u --session s --project p --now "$NOW" \
  read-fields "$MID" --version "$VER" --field address --query 猪脚饭
"$PY" --db "$DB" --owner u --session s --project p --now "$NOW" \
  classify "$MID" --version "$VER" --field address=新港西路 --field phone=10086
"$PY" --db "$DB" --owner u --session s --project p --now "$NOW" \
  append "$MID" --version "$VER" --field phone=10086
"$PY" --db "$DB" --owner u --session s --project p --now "$NOW" \
  audit --memory-id "$MID"
echo "OK example DB was $DB (removed on exit)"
# For 0.4.2 opt-in APIs (erase-text / export-by-id / decay filters), see optin_042.sh
