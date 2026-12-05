#!/usr/bin/env bash
# Smoke the 0.4.2 opt-in APIs without changing defaults:
#   - forget --erase-text (default forget still leaves point text)
#   - export --all-owner via get_memory (no matching --query required)
#   - decay --only-project / --only-session (default remains owner-global;
#     filters exclude user scope, so this demo uses --scope session)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="${ROOT}/src${PYTHONPATH:+:$PYTHONPATH}"
PY="${ROOT}/.venv/bin/python"
if [[ -x "${ROOT}/.venv/bin/layered-memory" ]]; then
  LM=("${ROOT}/.venv/bin/layered-memory")
else
  LM=("$PY" -m layered_memory)
fi
DB="$(mktemp /tmp/lm-optin042.XXXXXX.db)"
REC="$(mktemp /tmp/lm-optin042.XXXXXX.json)"
OUT="$(mktemp /tmp/lm-optin042.XXXXXX.jsonl)"
TMPDIR_OPT="$(mktemp -d /tmp/lm-optin042.XXXXXX)"
NOW=8640000
DAY=86400
cleanup() { rm -rf "$DB" "$REC" "$OUT" "$TMPDIR_OPT"; }
trap cleanup EXIT

echo "== export --all-owner without --query (get_memory path) =="
"${LM[@]}" --db "$DB" --owner u --session s --project p --now "$NOW" \
  record --question meal --answer '猪脚饭' --source-key meal-export \
  --summary '猪脚饭' --field address=新港西路 | tee "$REC"
MID_EXPORT=$("$PY" -c "import json,sys; print(json.load(open(sys.argv[1]))['admission']['memory_id'])" "$REC")

"${LM[@]}" --db "$DB" --owner u --session s --project p --now "$NOW" \
  export --all-owner -o "$OUT"
"$PY" - << PY
import json
rows = [json.loads(line) for line in open("$OUT") if line.strip()]
assert rows, "expected at least one export row"
by_id = {r["memory_id"]: r for r in rows}
assert "$MID_EXPORT" in by_id, by_id.keys()
row = by_id["$MID_EXPORT"]
assert "error" not in row, row
assert row.get("summary") == "猪脚饭", row
assert row.get("level") in ("ID", "L3", "L2", "L1"), row
print("export by-id OK", row.get("level"), "summary=", row.get("summary"))
PY

echo "== decay --only-session (session-scoped memories only) =="
"${LM[@]}" --db "$DB" --owner u --session s --project p --now "$NOW" \
  record --question lunch --answer '猪脚饭' --source-key meal-s \
  --summary 'session-s-meal' --scope session --field address=新港西路 \
  | tee "$TMPDIR_OPT/rec-s.json"
MID_S=$("$PY" -c "import json; print(json.load(open('$TMPDIR_OPT/rec-s.json'))['admission']['memory_id'])")

"${LM[@]}" --db "$DB" --owner u --session other --project p --now "$NOW" \
  record --question snack --answer '肠粉' --source-key meal-other \
  --summary 'session-other-snack' --scope session --field stall=西门 \
  | tee "$TMPDIR_OPT/rec-o.json"
MID_O=$("$PY" -c "import json; print(json.load(open('$TMPDIR_OPT/rec-o.json'))['admission']['memory_id'])")

LATER=$((NOW + 31 * DAY))
"${LM[@]}" --db "$DB" --owner u --session s --project p --now "$LATER" \
  decay --only-project p --only-session s

"$PY" - << PY
from layered_memory import MemoryService
svc = MemoryService("$DB")
with svc._transaction() as db:
    # Filtered decay should touch session-s; leave session-other's field live.
    s_fields = list(db.execute(
        "SELECT key, deleted FROM fields WHERE memory_id=?", ("$MID_S",)
    ))
    o_fields = list(db.execute(
        "SELECT key, deleted FROM fields WHERE memory_id=?", ("$MID_O",)
    ))
    assert any(r[0] == "address" and r[1] is not None for r in s_fields), s_fields
    assert any(r[0] == "stall" and r[1] is None for r in o_fields), o_fields
    jobs_o = db.execute(
        "SELECT stage FROM retention_jobs WHERE memory_id=?", ("$MID_O",)
    ).fetchall()
    assert not jobs_o, jobs_o
    jobs_s = db.execute(
        "SELECT stage FROM retention_jobs WHERE memory_id=?", ("$MID_S",)
    ).fetchall()
    assert jobs_s, jobs_s
    print("only-session filter OK; other session untouched")
PY

echo "== default forget leaves point text; --erase-text clears it =="
"${LM[@]}" --db "$DB" --owner u --session s --project p --now "$NOW" \
  record --question drink --answer '柠檬茶' --source-key drink \
  --summary '柠檬茶' | tee "$TMPDIR_OPT/drink.json"
MID3=$("$PY" -c "import json; print(json.load(open('$TMPDIR_OPT/drink.json'))['admission']['memory_id'])")
PID3=$("$PY" - << PY
from layered_memory import MemoryService
svc = MemoryService("$DB")
with svc._transaction() as db:
    print(db.execute(
        "SELECT point_id FROM membership WHERE memory_id=?", ("$MID3",)
    ).fetchone()[0])
PY
)
"${LM[@]}" --db "$DB" --owner u --session s --project p --now "$NOW" forget "$MID3"
"$PY" - << PY
from layered_memory import MemoryService
svc = MemoryService("$DB")
with svc._transaction() as db:
    q, a, hidden = db.execute(
        "SELECT question, answer, hidden FROM points WHERE id=?", ("$PID3",)
    ).fetchone()
    assert hidden == 1
    assert q == "drink" and a == "柠檬茶", (q, a)
    print("default forget left point text OK")
PY

"${LM[@]}" --db "$DB" --owner u --session s --project p --now "$NOW" \
  record --question dessert --answer '双皮奶' --source-key dessert \
  --summary '双皮奶' | tee "$TMPDIR_OPT/dessert.json"
MID4=$("$PY" -c "import json; print(json.load(open('$TMPDIR_OPT/dessert.json'))['admission']['memory_id'])")
PID4=$("$PY" - << PY
from layered_memory import MemoryService
svc = MemoryService("$DB")
with svc._transaction() as db:
    print(db.execute(
        "SELECT point_id FROM membership WHERE memory_id=?", ("$MID4",)
    ).fetchone()[0])
PY
)
"${LM[@]}" --db "$DB" --owner u --session s --project p --now "$NOW" \
  forget "$MID4" --erase-text
"$PY" - << PY
from layered_memory import MemoryService
svc = MemoryService("$DB")
with svc._transaction() as db:
    q, a, hidden = db.execute(
        "SELECT question, answer, hidden FROM points WHERE id=?", ("$PID4",)
    ).fetchone()
    assert hidden == 1
    assert q == "" and a == "", (q, a)
    print("forget --erase-text cleared point text OK")
PY

echo "optin_042 OK"
