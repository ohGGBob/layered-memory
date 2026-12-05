#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LM="${ROOT}/.venv/bin/layered-memory"
DB="$(mktemp /tmp/lm-batch.XXXXXX.db)"
NOW=8640000
BATCH="$(mktemp /tmp/lm-batch.XXXXXX.jsonl)"
OUT="$(mktemp /tmp/lm-export.XXXXXX.jsonl)"
trap 'rm -f "$DB" "$BATCH" "$OUT"' EXIT
cat > "$BATCH" << JSONL
{"op":"record","question":"meal","answer":"猪脚饭","source_key":"meal","summary":"猪脚饭","fields":{"address":"新港西路"},"alias":"m","now":${NOW}}
{"op":"confirm","memory_id":"\$m_memory_id","version":"\$m_version","fields_only":true,"field_keys":["address"],"now":${NOW}}
{"op":"append","memory_id":"\$m_memory_id","version":"\$last_version","fields":{"phone":"10086"},"now":${NOW}}
{"op":"search","query":"猪脚饭","now":${NOW}}
JSONL
echo "== import =="
"$LM" --db "$DB" --owner u --session s --project p --now "$NOW" import "$BATCH"
echo "== export =="
"$LM" --db "$DB" --owner u --session s --project p --now "$NOW" \
  export --all-owner --query 猪脚饭 --field phone -o "$OUT"
cat "$OUT"
echo "batch roundtrip OK"

# Note: --all-owner only discovers ids; without a matching --query or
# permanent fields, export rows may be error=not_visible_via_public_api
# (there is no public get-by-id).
