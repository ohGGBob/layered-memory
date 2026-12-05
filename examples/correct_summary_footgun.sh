#!/usr/bin/env bash
# Demonstrates correct-summary preserving observed when --observed-at is omitted,
# and denying rewrites without the summary permission.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export PYTHONPATH="${ROOT}/src${PYTHONPATH:+:$PYTHONPATH}"
PYTHON="${ROOT}/.venv/bin/python"
if [[ ! -x "$PYTHON" ]]; then
  PYTHON=python3
fi
DB="$(mktemp /tmp/lm-footgun.XXXXXX.db)"
NOW=8640000
trap 'rm -f "$DB"' EXIT
"$PYTHON" - << PY
from layered_memory import Access, Draft, MemoryService
svc = MemoryService("$DB")
access = Access("u", "s", "p", frozenset({
    "conversation:write", "memory:write", "memory:confirm", "memory:read_pinned",
    "memory:manage_fields", "conversation:read",
}))
now = $NOW
p = svc.record_point(access, "q", "a", source_key="k", now=now)
m = svc.consolidate(
    access, p,
    Draft("old", "k", permission="memory:confirm", observed_at=now-10),
    admission_score=1, now=now,
)
print(m.memory_id, m.version)
with svc._transaction() as db:
    print("observed_before", db.execute("SELECT observed FROM memories WHERE id=?", (m.memory_id,)).fetchone()[0])
PY
read -r MID VER < <("$PYTHON" - << PY
from layered_memory import MemoryService
svc = MemoryService("$DB")
with svc._transaction() as db:
    row = db.execute("SELECT id, version FROM memories").fetchone()
    print(row[0], row[1])
PY
)
# Denied without summary permission
set +e
"$ROOT/.venv/bin/layered-memory" --db "$DB" --owner u --session s --project p --now "$NOW" \
  --perm memory:write \
  correct-summary "$MID" --version "$VER" --summary 'should fail' >/tmp/lm-cs-deny.json
DENY_CODE=$?
set -e
test "$DENY_CODE" -eq 1
"$PYTHON" - << PY
import json
payload = json.load(open("/tmp/lm-cs-deny.json"))
assert payload["version"] is None
from layered_memory import MemoryService
svc = MemoryService("$DB")
with svc._transaction() as db:
    row = dict(db.execute("SELECT summary, observed FROM memories").fetchone())
assert row["summary"] == "old"
assert row["observed"] == $NOW - 10
print("permission deny confirmed")
PY
# Allowed with summary permission; omit observed_at => preserve
"$ROOT/.venv/bin/layered-memory" --db "$DB" --owner u --session s --project p --now "$NOW" \
  --perm memory:write --perm memory:confirm \
  correct-summary "$MID" --version "$VER" --summary 'preserved observed wording'
"$PYTHON" - << PY
from layered_memory import MemoryService
svc = MemoryService("$DB")
with svc._transaction() as db:
    row = dict(db.execute("SELECT summary, observed FROM memories").fetchone())
print(row)
assert row["summary"] == "preserved observed wording"
assert row["observed"] == $NOW - 10
print("observed preserve confirmed")
PY
echo "correct_summary_footgun OK"
