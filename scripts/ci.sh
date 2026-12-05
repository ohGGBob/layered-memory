#!/usr/bin/env bash
# Local / CI entrypoint. Does not publish anything.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -U pip setuptools wheel
  .venv/bin/pip install -e . --no-deps
fi
echo "== identity check =="
cmp upstream/layered_memory.py src/layered_memory/service.py
echo "== unittest =="
.venv/bin/python -m unittest discover -s tests -v
echo "== py_compile =="
.venv/bin/python -m py_compile src/layered_memory/*.py tests/*.py
if [[ "${RUN_COVERAGE:-}" == "1" ]]; then
  echo "== coverage =="
  .venv/bin/coverage run --source=layered_memory -m unittest discover -s tests -q
  .venv/bin/coverage report --include='*/layered_memory/service.py,*/layered_memory/batch.py,*/layered_memory/cli.py'
fi
if [[ "${RUN_EXAMPLES:-}" == "1" ]]; then
  echo "== examples =="
  bash examples/run_all.sh
fi

if [[ "${RUN_PACKAGING:-}" == "1" ]]; then
  echo "== packaging =="
  bash scripts/check_packaging.sh
fi

echo "CI OK"

