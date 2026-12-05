# Examples

All operator examples use temporary SQLite files and exit non-zero on failure.
They prefer `.venv/bin/layered-memory` and fall back to `python -m layered_memory`.

| Script | What it covers |
| --- | --- |
| `operator_walkthrough.sh` | record → search → read-fields → classify → append → audit |
| `batch_roundtrip.sh` | JSONL import/export; queryless `--all-owner` via `get_memory` |
| `correct_summary_footgun.sh` | summary permission deny + `observed` preserve |
| `optin_042.sh` | 0.4.2 opt-ins: `--erase-text`, export-by-id, `decay --only-*` |
| `api_optin_042.py` | Same opt-ins via Python API (also in `run_all.sh`) |
| `run_all.sh` | runs the four shell scripts above plus `api_optin_042.py` |
| `bench_record_search_decay.py` | optional micro-bench (not in `run_all.sh`) |

```bash
bash examples/run_all.sh
```
