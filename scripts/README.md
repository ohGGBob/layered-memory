# Scripts

| Script | Role |
| --- | --- |
| `ci.sh` | Public/local CI entry: upstream SHA, unittest, `py_compile`; optional `RUN_EXAMPLES` / `RUN_PACKAGING` / `RUN_COVERAGE` / `VERIFY_SERVICE_SHA` |
| `check_morning.sh` | Authoring-box gate: expected service divergence pin + tests + examples + optional snapshot hygiene + packaging |
| `check_packaging.sh` | Local wheel → throwaway venv smoke (no publish) |
| `baseline_hashes.sh` | Shared `UPSTREAM_SHA` / `SERVICE_SHA` pins (sourced by the gates above) |

GitHub Actions: `../.github/workflows/ci.yml` calls `ci.sh` (no morning snapshot path).
