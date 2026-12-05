# Coverage / API review notes (closing polish, 2026-12-05 ~13:23–14:02 Asia/Shanghai)

Suite **145** tests (+1 permanent-only export characterization). No `service.py` edits; residual miss at decay stage-60 `break` (~line 1214) unchanged on purpose.

| Module | Cover (expected) |
| --- | --- |
| `service.py` | ~99% (miss 1214 only) |
| `batch.py` / `cli.py` | ~100% after typing-only + permanent-only lock |
| TOTAL | ~99% (1 statement) |

# Coverage / API review notes (public-prep hour, 2026-12-05 ~11:06 Asia/Shanghai)

After morning 0.4.2 suite (**142** tests). No service edits this hour; coverage figures unchanged from prior report:

| Module | Cover |
| --- | --- |
| `service.py` | ~99% (miss **1214** only — decay stage-60 unreachable break) |
| `batch.py` | 100% |
| `cli.py` | 100% |
| `__main__.py` / `__init__.py` | 100% |
| TOTAL | ~99% (1 statement) |

Do not edit `service.py` to chase 1214. Public CI does not re-require this report.

# Coverage / API review notes (twenty-first stretch)

After stretch 21 tests (**137**):

| Module | Cover |
| --- | --- |
| `service.py` | ~99% (miss **1214** only — decay stage-60 unreachable break) |
| `batch.py` | 100% |
| `cli.py` | **100%** (`-V --` / `version --` fall through; packaging realpath/TMPDIR guards; `--token=` leading-dash tickets) |
| `__main__.py` / `__init__.py` | 100% |
| TOTAL | ~99% (1 statement) |

Do not edit `service.py` to chase 1214.

# Coverage / API review notes (twentieth stretch)

After stretch 20 tests (**134**):

| Module | Cover |
| --- | --- |
| `service.py` | ~99% (miss **1214** only — decay stage-60 unreachable break) |
| `batch.py` | 100% |
| `cli.py` | **100%** (trailing tokens after `version` rejected; `--now` heuristic matches argparse; invalid `--now` values fall through) |
| `__main__.py` / `__init__.py` | 100% |
| TOTAL | ~99% (1 statement) |

Do not edit `service.py` to chase 1214.

# Coverage / API review notes (nineteenth stretch)

After stretch 19 tests (**131**):

| Module | Cover |
| --- | --- |
| `service.py` | ~99% (miss **1214** only — decay stage-60 unreachable break) |
| `batch.py` | 100% |
| `cli.py` | **100%** (stricter version-prefix scanner, including unknown flags, `--package-version=`, `--db=`, `--help=` / `--help` skip, `--now -1`) |
| `__main__.py` / `__init__.py` | 100% |
| TOTAL | ~99% (1 statement) |

Do not edit `service.py` to chase 1214.

# Coverage / API review notes (eighteenth stretch)

After stretch 18 tests (**128**):

| Module | Cover |
| --- | --- |
| `service.py` | ~99% (miss **1214** only — decay stage-60 unreachable break) |
| `batch.py` | 100% |
| `cli.py` | **100%** (`version --help`, unused parent flags, `cli.py` `if __name__`, helper edges) |
| `__main__.py` / `__init__.py` | 100% |
| TOTAL | ~99% (1 statement) |

Do not edit `service.py` to chase 1214.

# Coverage / API review notes (thirteenth stretch)

## Public API re-read (stretch 13)

Checked against tests + DESIGN + PERMISSIONS + REVIEW-QWEN (no service.py edits):

| API | Outcome |
| --- | --- |
| record_point / read_point | Covered; tombstone + idempotent paths known |
| consolidate | linked/pending_details-without-insert locked; rejects documented |
| classify/append/correct_* / confirm | Footguns documented; **new:** append hard-stop at +75d vs search to +90d |
| forget / erase_point_text | erase-after-forget already in invariants |
| adopt / attest | false paths + permission footguns documented |
| field_catalog / open_details / retrieve_locked / permanent_* | tickets + L5 write-tx known |
| search | **new:** L1/L2/L3 bands; L1 sets `Hit.summary=None` |
| run_decay | owner-global + stage jobs; 1214 unreachable single-thread |

Remaining intentional miss: service.py line ~1214.

# Coverage notes (tenth stretch)

Command:

```bash
.venv/bin/coverage run --source=layered_memory -m unittest discover -s tests -q
.venv/bin/coverage report -m --include='*/layered_memory/*.py' | tee coverage-report/summary.txt
```

Snapshot after stretch 10 (**109** tests):

| Module | Cover |
| --- | --- |
| `service.py` | ~99% (miss **1214** only — decay stage-60 unreachable break) |
| `batch.py` | 100% |
| `cli.py` | ~99% |
| TOTAL | ~99% |

## Concurrent decay characterization (`tests/test_concurrent_decay.py`)

- Dual/multi-handle `run_decay` races: no exceptions; `(memory_id, stage)` retention jobs stay unique (SQLite write serialization + `INSERT OR IGNORE`).
- Day-45 storm completes stages 30 and 45 for every same-`started` memory.
- Decay + concurrent writers: unique point ids, no corruption.
- Owner-global footgun locked: decay from project A still schedules jobs for project B same owner.

Do not edit `service.py` to chase 1214.
