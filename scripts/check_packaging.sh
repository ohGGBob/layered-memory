#!/usr/bin/env bash
# Build a local wheel into a throwaway dir, install into a throwaway venv,
# and smoke the console script + python -m entry. Does not upload or publish.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -x .venv/bin/python ]]; then
  PY=.venv/bin/python
else
  PY=python3
fi

# Refuse to rm -rf a user-overridden path that is not a /tmp (or $TMPDIR)
# scratch directory whose basename starts with lm-wheel. Defaults stay
# /tmp/lm-wheel and /tmp/lm-wheel-venv.
# Prints the validated, realpath-resolved absolute path on stdout.
# Subsequent rm/mkdir/pip/venv must use that path, never the raw value
# (a trailing slash or symlink can otherwise diverge from the check).
_assert_safe_scratch() {
  local label="$1"
  local raw="$2"
  if [[ -z "$raw" ]]; then
    echo "error: $label is empty" >&2
    exit 1
  fi
  local abs tmp_abs root_abs base
  abs="$("$PY" -c 'import os,sys; print(os.path.realpath(os.path.abspath(os.path.expanduser(sys.argv[1]))))' "$raw")"
  tmp_abs="$("$PY" -c 'import os,sys; print(os.path.realpath(os.path.abspath(os.path.expanduser(sys.argv[1]))))' "${TMPDIR:-/tmp}")"
  root_abs="$("$PY" -c 'import os,sys; print(os.path.realpath(os.path.abspath(sys.argv[1])))' "$ROOT")"
  base="$(basename "$abs")"
  if [[ "$abs" == "$tmp_abs" ]]; then
    echo "error: $label resolves to the temp root ($abs); refusing to rm -rf" >&2
    exit 1
  fi
  case "$abs" in
    "$tmp_abs"/*) ;;
    *)
      echo "error: $label must be under $tmp_abs (got $abs); refusing to rm -rf" >&2
      exit 1
      ;;
  esac
  if [[ "$base" != lm-wheel && "$base" != lm-wheel-* ]]; then
    echo "error: $label basename must be lm-wheel or lm-wheel-* (got $base); refusing to rm -rf" >&2
    exit 1
  fi
  case "$root_abs" in
    "$abs"|"$abs"/*)
      echo "error: $label ($abs) is the project root or a parent; refusing to rm -rf" >&2
      exit 1
      ;;
  esac
  case "$abs" in
    "$root_abs"|"$root_abs"/*)
      echo "error: $label ($abs) is inside the project tree; refusing to rm -rf" >&2
      exit 1
      ;;
  esac
  printf '%s\n' "$abs"
}

WHEEL_DIR="$(_assert_safe_scratch WHEEL_DIR "${WHEEL_DIR:-/tmp/lm-wheel}")"
VENV_DIR="$(_assert_safe_scratch VENV_DIR "${VENV_DIR:-/tmp/lm-wheel-venv}")"
rm -rf "$WHEEL_DIR" "$VENV_DIR"
mkdir -p "$WHEEL_DIR"

echo "== wheel ($WHEEL_DIR) =="
"$PY" -m pip wheel "$ROOT" -w "$WHEEL_DIR" --no-deps -q

WHEEL="$(find "$WHEEL_DIR" -maxdepth 1 -name 'layered_memory-*.whl' | head -n 1)"
if [[ -z "$WHEEL" ]]; then
  echo "error: no layered_memory wheel built under $WHEEL_DIR" >&2
  ls -la "$WHEEL_DIR" >&2 || true
  exit 1
fi
echo "built: $WHEEL"

echo "== throwaway venv ($VENV_DIR) =="
# Use the same interpreter that built the wheel so requires-python is honored.
"$PY" -m venv "$VENV_DIR"
"$VENV_DIR/bin/pip" install -q --no-deps "$WHEEL"

# Pin checks to the installed package so a version bump does not require
# editing hardcoded 0.4.0 patterns in this script.
INSTALLED="$("$VENV_DIR/bin/python" -c "from layered_memory import __version__; print(__version__)")"
if [[ -z "$INSTALLED" ]]; then
  echo "error: installed package has empty __version__" >&2
  exit 1
fi
echo "installed __version__: $INSTALLED"

WHEEL_BASE="$(basename "$WHEEL")"
case "$WHEEL_BASE" in
  "layered_memory-${INSTALLED}-"*.whl) ;;
  *)
    echo "error: wheel filename '$WHEEL_BASE' does not start with layered_memory-${INSTALLED}-" >&2
    exit 1
    ;;
esac

# Smoke files live under the validated wheel dir (not predictable /tmp names).
HELP_OUT="$WHEEL_DIR/help.out"
VERHELP_OUT="$WHEEL_DIR/verhelp.out"
OOPS_OUT="$WHEEL_DIR/veroops.out"
OOPS_ERR="$WHEEL_DIR/veroops.err"
UNUSED_DB="$WHEEL_DIR/unused.db"

echo "== layered-memory version =="
VER="$("$VENV_DIR/bin/layered-memory" version)"
echo "$VER"
if [[ "$VER" != "layered-memory $INSTALLED" ]]; then
  echo "error: version output '$VER' != 'layered-memory $INSTALLED'" >&2
  exit 1
fi

echo "== python -m layered_memory --help =="
set +e
"$VENV_DIR/bin/python" -m layered_memory --help >"$HELP_OUT"
HELP_CODE=$?
set -e
if [[ "$HELP_CODE" -ne 0 ]]; then
  echo "error: python -m layered_memory --help exited $HELP_CODE" >&2
  cat "$HELP_OUT" >&2
  exit 1
fi
grep -q 'layered-memory' "$HELP_OUT"
grep -q 'version' "$HELP_OUT"

echo "== layered-memory version --help =="
set +e
"$VENV_DIR/bin/layered-memory" version --help >"$VERHELP_OUT"
VERHELP_CODE=$?
set -e
if [[ "$VERHELP_CODE" -ne 0 ]]; then
  echo "error: layered-memory version --help exited $VERHELP_CODE" >&2
  cat "$VERHELP_OUT" >&2
  exit 1
fi
grep -q 'usage:' "$VERHELP_OUT"
# Help must not take the version-print short-circuit.
if grep -Fqx "layered-memory $INSTALLED" "$VERHELP_OUT"; then
  echo "error: version --help printed the version string" >&2
  cat "$VERHELP_OUT" >&2
  exit 1
fi

echo "== version after unused --db =="
PARTIAL="$("$VENV_DIR/bin/layered-memory" --db "$UNUSED_DB" version)"
echo "$PARTIAL"
if [[ "$PARTIAL" != "layered-memory $INSTALLED" ]]; then
  echo "error: unused --db version output '$PARTIAL' != 'layered-memory $INSTALLED'" >&2
  exit 1
fi

echo "== version trailing tokens are rejected =="
set +e
"$VENV_DIR/bin/layered-memory" version --oops >"$OOPS_OUT" 2>"$OOPS_ERR"
OOPS_CODE=$?
set -e
if [[ "$OOPS_CODE" -eq 0 ]]; then
  echo "error: version --oops exited 0" >&2
  cat "$OOPS_OUT" "$OOPS_ERR" >&2
  exit 1
fi
if grep -Fqx "layered-memory $INSTALLED" "$OOPS_OUT" "$OOPS_ERR"; then
  echo "error: version --oops printed the version string" >&2
  cat "$OOPS_OUT" "$OOPS_ERR" >&2
  exit 1
fi

echo "PACKAGING CHECK OK"
