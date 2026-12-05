# Contributing

## Source of truth

- Do **not** delete or rewrite `upstream/layered_memory.py` (baseline SHA is gated in `scripts/ci.sh` / `scripts/check_morning.sh`).
- Live code is `src/layered_memory/service.py` (intentionally diverged since 0.4.1). Semantic changes need characterization tests first.
- Reserved defaults (do not flip casually): retention from `started`; default non-WAL; L1 `Hit.summary is None`; default `forget` leaves point text; default `run_decay` is owner-global.

## Local checks

If `make` is available: `make test` / `make ci` / `make morning`.

```bash
python3 -m venv .venv
.venv/bin/pip install -e . --no-deps
./run_tests.sh
./scripts/ci.sh
RUN_EXAMPLES=1 RUN_PACKAGING=1 ./scripts/ci.sh
```

Authoring-box morning gate (optional snapshot path): `bash scripts/check_morning.sh`.

## Public CI

GitHub Actions runs `.github/workflows/ci.yml` → `scripts/ci.sh` on Python 3.10–3.13, plus examples/packaging on 3.12. It does **not** require `/workspace/layered-memory-morning-snapshot`.

## Docs map

`docs/PRINCIPLES.md` · `DESIGN.md` · `PERMISSIONS.md` · `CHANGELOG.md` · `REVIEW-INDEX.md` · `SECURITY.md`
