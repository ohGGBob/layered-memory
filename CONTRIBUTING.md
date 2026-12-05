# Contributing

## Source of truth

- Do **not** delete or rewrite `upstream/layered_memory.py` (baseline SHA is gated in `scripts/ci.sh` / `scripts/check_morning.sh`).
- Live code is `src/layered_memory/service.py` (intentionally diverged since 0.4.1). Semantic changes need characterization tests first.
- Reserved defaults (do not flip casually): retention from `started`; default non-WAL; L1 `Hit.summary is None`; default `forget` leaves point text; default `run_decay` is owner-global.

## Local checks

If GNU make is available (`apt install make` on Debian/Ubuntu): `make test` / `make ci` / `make morning` / `make types` / `make shellcheck` / `make verify`.

```bash
bash scripts/bootstrap_dev.sh
# or manually:
python3 -m venv .venv
.venv/bin/pip install -e . --no-deps
# optional: .venv/bin/pip install -e ".[dev]"  # mypy + build
./run_tests.sh
./scripts/ci.sh
RUN_EXAMPLES=1 RUN_PACKAGING=1 ./scripts/ci.sh
bash scripts/check_types.sh      # optional mypy
bash scripts/check_shell.sh      # optional shellcheck
```

Authoring-box morning gate (optional snapshot path): `bash scripts/check_morning.sh`.

## Public CI

GitHub Actions runs `.github/workflows/ci.yml` → `scripts/ci.sh` on Python 3.10–3.13, plus examples/packaging on 3.12. It does **not** require `/workspace/layered-memory-morning-snapshot`.

## Docs map

`docs/PRINCIPLES.md` · `DESIGN.md` · `PERMISSIONS.md` · `CHANGELOG.md` · `REVIEW-INDEX.md` · `SECURITY.md`

## Publishing

See [RELEASING.md](RELEASING.md). Do not create remotes or push until the owner asks.

