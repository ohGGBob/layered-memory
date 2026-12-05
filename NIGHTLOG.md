# Overnight log — layered memory

- Start: 2026-12-05 00:00 Asia/Shanghai
- Deadline: about 07:00 Asia/Shanghai the same morning
- Local tree: /workspace/layered-memory
- Baseline: 9/9 unittest passed on the user's zip
- Tracks: local qwen4-max (Token Plan, qwen-tp) + Cursor cloud agent (new Origin repo)
- Do not notify the user until the morning acceptance report

## 2026-12-05 00:15 Asia/Shanghai — local track, first stretch

Work done on this box, tree `/workspace/layered-memory`.

- Wrote `DESIGN.md` (Chinese): data model, permissions, evidence vs `summary_revision`, decay, tickets, invariants, night backlog.
- Audited `src/layered_memory/service.py` (byte-identical to `upstream/layered_memory.py`). Findings in `REVIEW-QWEN.md` with file/line evidence. Memory semantics were **not** changed; surprising behaviors were locked in with characterization tests.
- Packaged the module: `pyproject.toml`, `src/layered_memory/` (`service.py`, `cli.py`, `__init__.py`, `__main__.py`), `tests/`, `run_tests.sh`, `.venv` editable install, user originals kept in `upstream/`.
- qwen4-max via `qwen-tp` (Token Plan, discount window): first non-interactive run got no source (wrapper stdin was `/dev/null`); rerun with a real stdin was started at 00:14 Asia/Shanghai. Local audit did not wait on that output to land tests.

### Test results

Command:

    cd /workspace/layered-memory
    .venv/bin/python -m unittest discover -s tests -v

Also equivalent: `./run_tests.sh`

- **37 tests, 0 failures, 0 errors** (Ran 37 tests, OK)
- Breakdown:
  - 9 original regressions: `tests/test_layered_memory.py`
  - 26 new invariant / permission / ticket / decay / evidence / concurrency tests: `tests/test_invariants.py`
  - 2 CLI smoke tests: `tests/test_cli.py`
- Earlier baseline on the user's zip (pre-packaging, root layout): 9/9 OK, unchanged in spirit.

### Bugs / traps found (not fixed this stretch)

See `REVIEW-QWEN.md`. Highest priority for a later semantic change (needs explicit approval):

1. `valid_from` after the 90-day retention window is never searchable and can be forgotten by decay before it becomes valid.
2. `forget_memory` hides + tombstones points (including adopted ones) but leaves `question`/`answer` text in the file.
3. `correct_summary` without `observed_at` nulls an existing `observed`.
4. `confirm_memory` will pin already-expired fields; they stay unreadable and decay still expires them. Explicit `expires` also wins over a confirmed summary.
5. In-memory tickets are not evicted after expiry; `field_catalog` takes an unnecessary write lock.

### Left for the Cursor cloud agent / next shift

- Merge or compare the qwen4-max write-up into `REVIEW-QWEN.md` when `/tmp/qwen-review/stdout.txt` is ready (pid recorded in `/tmp/qwen-review/pid`).
- Do **not** publish a repo, delete `upstream/`, or add a web/bot integration.
- Do **not** change memory semantics unless a new failing test plus review agreement says so. Suggested optional, test-first fixes: retention clock vs `valid_from`; forget wiping text; `correct_summary` should not clear `observed` unless passed; confirm should refuse dead fields; evict expired tickets; WAL mode.
- CLI covers record / search / confirm / permanent-read / forget / decay. Ticketed `open_details` and `attest` / `adopt` are still API-only.
- Continue until the morning acceptance window (~07:00 Asia/Shanghai). Prefer more tests, CLI polish, and documented decisions over speculative refactors.

## 2026-12-05 00:17 Asia/Shanghai — follow-up

- Added `test_correct_summary_does_not_require_the_summary_permission` after qwen4-max's in-progress review flagged that `correct_summary` ignores summary `permission`.
- Latest full suite:

      cd /workspace/layered-memory
      .venv/bin/python -m unittest discover -s tests -v

  **38 tests, 0 failures, 0 errors** (9 original + 27 invariant + 2 CLI).
- `src/layered_memory/service.py` remains byte-identical to `upstream/layered_memory.py`.

## 2026-12-05 00:20 Asia/Shanghai — local track, second stretch

- Appended the complete formal Chinese Qwen4-max review into `REVIEW-QWEN.md` under dated 「正式报告全文」 (session `55eb6c42-...` / stdout snapshot). Existing numbered findings 1–11 / 2b were **not** overwritten; added a short对照 table + three supplemental notes only.
- qwen pid from `/tmp/qwen-review/pid` had finished by ~00:20 Asia/Shanghai; formal report was already complete in stdout/session.
- Extended CLI (`src/layered_memory/cli.py`): `catalog`, `open-details`, `read-fields` (same-process ticket+open), `attest`, `adopt`, `erase-point`. Documented that one-shot `open-details` cannot redeem tokens across process boundaries.
- New tests: `tests/test_durability.py` (reopen, crash/tombstone, default journal delete, external WAL compatible, expired ticket retention, dual-handle concurrent writers); expanded `tests/test_cli.py`.
- WAL: **not** enabled inside `MemoryService`; recommended external opener documented in `DESIGN.md` §8 and README. `service.py` still byte-identical to `upstream/layered_memory.py`.
- Wrote `ACCEPTANCE-DRAFT.md` (Chinese morning checklist).

### Test results (second stretch)

Command:

    cd /workspace/layered-memory
    .venv/bin/python -m unittest discover -s tests -v

- **44 tests, 0 failures, 0 errors**
- Breakdown: 9 original + 27 invariant + 3 CLI + 5 durability

### Left for next shift / Cursor cloud agent

- Optional: interactive REPL that holds tickets across commands; CLI wrappers for classify/append/correct.
- Semantic fixes still need explicit approval (see ACCEPTANCE-DRAFT §4 / REVIEW-QWEN).
- Keep working toward ~07:00 Asia/Shanghai; do not notify the user from this track.

## 2026-12-05 00:21 Asia/Shanghai — second stretch wrap

- qwen4-max CLI quick review appended to `REVIEW-QWEN.md` (折叠块). Follow-ups applied without touching `service.py`: clearer `--now` / `--perm` / `open-details` help; `--field` must be `key=value` with a readable error; test `test_invalid_field_flag_is_reported`.
- Final suite this stretch:

      .venv/bin/python -m unittest discover -s tests -v

  **45 tests, 0 failures, 0 errors** (9 original + 27 invariant + 4 CLI + 5 durability).
- `ACCEPTANCE-DRAFT.md` ready for morning. Tree: `/workspace/layered-memory`.

## 2026-12-05 00:25 Asia/Shanghai — local track, third stretch

- Extended CLI: interactive `session` REPL (same-process catalog→open), `classify`, `append`, owner-level raw `audit` (sqlite `mode=ro`).
- Hardened after qwen4-max third-stretch CLI review: audit documented as raw owner bypass + `raw_owner_audit` flag; URI path percent-encoding; catch `sqlite3.Error` in session/main; early audit arg validation. **Did not change** `service.py`.
- Docs: `PERMISSIONS.md` matrix, README/DESIGN links, `examples/operator_walkthrough.sh`, `py.typed`, refreshed `ACCEPTANCE-DRAFT.md`.
- Tests: `tests/test_field_ops.py` (classify/append edges); expanded `tests/test_cli.py` (session, classify/append/audit, raw audit ignores --perm).

### Test results

    cd /workspace/layered-memory
    .venv/bin/python -m unittest discover -s tests -v

- **50 tests, 0 failures, 0 errors**
- Breakdown: 9 original + 27 invariant + 7 CLI + 5 durability + 2 field_ops
- `cmp upstream/layered_memory.py src/layered_memory/service.py` → identical

### Left for next shift / Cursor cloud agent

- Optional: `correct-detail` / `correct-summary` CLI; subprocess-level ticket test; tighter audit scope filtering if product wants (currently intentional raw).
- Still do **not** "fix" documented semantic issues in service.py without approval.
- Continue toward ~07:00 Asia/Shanghai; do not notify the user.

## 2026-12-05 00:27 Asia/Shanghai — local track, fourth stretch

- CLI: `correct-detail`, `correct-summary` (session + one-shot). Help documents footguns; JSON includes `observed_at_omitted` / `warning` when `--observed-at` is omitted (service still clears `observed`; no semantic soft-patch).
- True cross-process ticket tests: `tests/test_subprocess_tickets.py` (python -c issuer/redeemer + CLI catalog→open-details across processes).
- Extras: `scripts/ci.sh`, `.github/workflows/ci.yml`, `examples/correct_summary_footgun.sh`, packaging `py.typed` package-data, README/PERMISSIONS/ACCEPTANCE updates.
- qwen4-max short review of correct-* CLI appended to `REVIEW-QWEN.md`.

### Test results

    cd /workspace/layered-memory
    .venv/bin/python -m unittest discover -s tests -v
    # also: ./scripts/ci.sh

- 58:Ran 53 tests in 1.491s
- Breakdown: 9 original + 27 invariant + 8 CLI + 5 durability + 2 field_ops + 2 subprocess
- `service.py` remains byte-identical to `upstream/layered_memory.py`

### Left for next shift / Cursor cloud agent

- Optional: batch import/export; tighter audit if product wants; interactive confirm prompts (not required).
- Do **not** fix documented service semantic issues without explicit approval.
- Continue toward ~07:00 Asia/Shanghai; do not notify the user.

## 2026-12-05 00:30 Asia/Shanghai — local track, fifth stretch

- Added `src/layered_memory/batch.py` + CLI `import` / `export` (JSONL, public API only; `--all-owner` uses documented raw-audit **id discovery** only).
- Placeholders: `$last_memory_id` / `$last_version` / `$last_point_id` / `$alias_*`. Ops: record, confirm, append, classify, attest, adopt, correct_summary, correct_detail, forget, erase_point, search.
- Coverage: `coverage-report/` (summary + html + NOTES). After gap tests: service.py ~93%, batch.py ~90%+, total ~85%. Seeded fuzz loop in `tests/test_batch.py`.
- qwen4-max batch review appended; fixed permanent version mismatch + structured JSON parse errors.
- Example: `examples/batch_roundtrip.sh`. Docs/ACCEPTANCE/README/PERMISSIONS/ci (`RUN_COVERAGE=1`) updated.

### Test results

    .venv/bin/python -m unittest discover -s tests -v

- Ran 65 tests in 2.024s
- Breakdown approx: 9 original + 27 invariant + 8 CLI + 5 durability + 2 field_ops + 2 subprocess + 8 batch/fuzz + 4 api_edges
- `service.py` still byte-identical to upstream

### Left for next shift / Cursor cloud agent

- No get-by-id API ⇒ export of `--all-owner` ids can report `not_visible_via_public_api` when outside search window and no permanent fields.
- Session REPL still lightly tested; optional deeper session coverage.
- Do not fix documented service semantic issues without approval; do not publish/delete upstream/web-bot.
- Continue toward ~07:00 Asia/Shanghai; do not notify the user.

## 2026-12-05 00:30 Asia/Shanghai — fifth stretch wrap

- Fixed flaky CLI: `open-details` now takes `--token` (tokens from `token_urlsafe` may start with `-` and break positional argparse).
- Final suite: **65 tests, 0 failures, 0 errors**.
- Coverage snapshot in `coverage-report/summary.txt`: service.py ~93%, batch.py ~87–90%, cli.py ~72%, total ~85%.

## 2026-12-05 00:41 Asia/Shanghai — local track, sixth stretch

- Deepened CLI/session coverage without brittle UI snapshots:
  - `tests/test_session.py` (6): help/EOF/KeyboardInterrupt/shlex errors/full happy-path ops/catalog miss/argparse SystemExit via mocked `input`.
  - `tests/test_cli_edges.py` (6): empty field key, catalog/read-fields miss, audit requires-target + location/owner mismatch, export stdout, import stop/continue-on-error, correct-summary version miss.
  - `tests/test_api_edges.py` +2: forget→permanent-read empty; decay noop + confirm of dead field → `None` (documented).
- Morning packet: `REVIEW-INDEX.md` (local tree canonical vs cloud Origin rewrite), `CHANGELOG.md` (zip→now), refreshed `ACCEPTANCE-DRAFT.md` / `README.md` / `coverage-report/NOTES.md`.
- Coverage after stretch 6: **cli.py ~99%** (was ~72%), service ~94%, batch ~87%, **total ~94%**.
- Optional qwen4-max pass on new tests/docs: attempted via `qwen-tp` twice; both timed out with no review body (noted in `REVIEW-QWEN.md` sixth-班 stub). Did not block.
- `service.py` still byte-identical to `upstream/layered_memory.py`. Did not publish, delete upstream, or build web/bot.

### Test results

    .venv/bin/python -m unittest discover -s tests -v

- **Ran 79 tests, 0 failures, 0 errors**
- Breakdown: 9 original + 27 invariant + 8 CLI + 6 session + 6 cli_edges + 5 durability + 2 field_ops + 2 subprocess + 8 batch + 6 api_edges

### Left for next shift / Cursor cloud agent

- Do **not** copy a rewritten cloud `service.py` over the local original; local tree is acceptance SoT (`REVIEW-INDEX.md`).
- Batch.py still ~87% (a few error branches); export visibility without get-by-id.
- Optional: retry qwen when the Token Plan CLI is responsive; optional `__main__` smoke.
- Do not fix documented service semantic issues without approval; do not publish/delete upstream/web-bot.
- Continue toward ~07:00 Asia/Shanghai; do not notify the user.

## 2026-12-05 00:44 Asia/Shanghai — local track, seventh stretch

- Closed `batch.py` gaps: shared `_parse_jsonl_line` for `iter_jsonl` / `import_jsonl`; export rows with `not_visible_via_public_api` now include a `hint` (no get-by-id; pair `--all-owner` with `--query` and/or permanent fields).
- New `BatchGapTests` (7): selector required; all-owner visibility matrix; summaries-only; `_details_dict` list/errors; classify + unknown placeholder; `iter_jsonl` comments/non-objects; import comment/classify/non-object.
- Docs: corrected cloud Origin status in `REVIEW-INDEX.md` / `ACCEPTANCE-DRAFT.md` — rewrite **happened then reverted** (SHA-256 `9be6b577…`, original 9 tests, cloud run 5 = 79 OK on original module); local tree remains SoT. Updated CHANGELOG, PERMISSIONS, README, coverage NOTES, REVIEW-QWEN stub, `examples/batch_roundtrip.sh` note.
- Coverage: **batch.py ~98%** (was ~87%), cli ~99%, service ~94%, **total ~96%**.
- Optional qwen4-max on batch visibility: `qwen-tp` **TIMEOUT after 45s** (third consecutive no-body); recorded in `notes/qwen7-out.txt`; did not block.
- `service.py` still byte-identical to upstream. No publish / no delete upstream / no web-bot / no cloud service overwrite.

### Test results

    .venv/bin/python -m unittest discover -s tests -v

- **Ran 86 tests, 0 failures, 0 errors**
- Breakdown: 9 + 27 invariant + 8 CLI + 6 session + 6 cli_edges + 5 durability + 2 field_ops + 2 subprocess + **15 batch** + 6 api_edges

### Left for next shift / Cursor cloud agent

- Empty-search fallback in `export_memory` remains uncovered (service empty query yields no hits); defensive `unhandled op` raise likewise.
- Do not reintroduce a rewritten cloud `service.py`; local is acceptance SoT (`REVIEW-INDEX.md`).
- Continue toward ~07:00 Asia/Shanghai; do not notify the user.

## 2026-12-05 00:46 Asia/Shanghai — local track, eighth stretch

- Closed remaining `batch.py` misses:
  - Unsupported-op: removed duplicate early gate; final dispatch raises the same `unsupported op …` message (behavior preserved) → reachable.
  - Empty-query export fallback: `BatchMissBranchTests` stubs `search` so `""` returns a hit (real service empty search still returns none).
  - **`batch.py` coverage 100%.**
- Service characterization without editing `service.py`: `tests/test_service_validation.py` (Access/ctor guards, record_point idempotent/conflict, key_list via confirm, append/correct idempotent, attest future, draft scope/validity/duplicates, bad open_details keys).
- Packaging polish: `tests/test_main_module.py` (`python -m layered_memory --help`); `compileall` clean.
- Docs: ACCEPTANCE / REVIEW-INDEX / CHANGELOG / coverage NOTES / README / REVIEW-QWEN stub refreshed for **96** tests / ~98% overall.
- Optional qwen4-max: see `notes/qwen8-out.txt` (timeout or short reply); did not block.
- `service.py` still byte-identical to upstream. No publish / no delete upstream / no web-bot.

### Test results

    .venv/bin/python -m unittest discover -s tests -v

- **Ran 96 tests, 0 failures, 0 errors**
- Breakdown: 9 + 27 + 8 CLI + 6 session + 6 cli_edges + 5 durability + 2 field_ops + 2 subprocess + **17 batch** + 6 api_edges + **7 service_validation** + **1 main_module**

### Coverage

- service ~98%, **batch 100%**, cli ~99%, total ~98%
- Remaining service misses: rare OverflowError cast, a few consolidate/attest/ticket internal returns

### Left for next shift / Cursor cloud agent

- Optional chase of residual service internal branches without semantic changes.
- Morning packet is ready (`REVIEW-INDEX.md`, `ACCEPTANCE-DRAFT.md`).
- Continue toward ~07:00 Asia/Shanghai; do not notify the user.

## 2026-12-05 00:48 Asia/Shanghai — local track, ninth stretch

- Chased residual `service.py` branches with characterization only (`tests/test_service_branches.py`, 9 tests):
  - OverflowError via `10**4000` → ValueError
  - project-scope memory + `Access(project=None)` → forget false (`_scoped` 344)
  - consolidate missing point / membership+permission reject; fact-identity link on new point
  - classify version miss; confirm noop when already permanent
  - correct_detail after summary expiry (permanent ok / soft None)
  - adopt/attest false paths; open_details after **field expiry** (hits ~932 without version void)
- Remaining service miss **1214** (decay stage-60 empty-field break): documented as single-thread unreachable in `coverage-report/NOTES.md`; not rewritten.
- Clean morning snapshot (no `.venv`): `/workspace/layered-memory-morning-snapshot` + `SNAPSHOT.md`.
- Docs refreshed (ACCEPTANCE / REVIEW-INDEX / CHANGELOG / README / REVIEW-QWEN / NOTES). Packet skim: paths, cmp, footguns, cloud rewrite-then-restore still accurate.
- Optional qwen4-max: `notes/qwen9-out.txt` (timeout or short); did not block.
- `service.py` still byte-identical to upstream. No publish / no delete upstream / no web-bot.

### Test results

    .venv/bin/python -m unittest discover -s tests -v

- **Ran 105 tests, 0 failures, 0 errors**
- Breakdown: prior 96 + 9 service_branches

### Coverage

- service **~99%** (miss: 1214 only), batch **100%**, cli ~99%, total **~99%**

### Left for next shift / Cursor cloud agent

- Leave 1214 alone unless product wants a concurrent decay stress test.
- Morning packet + snapshot ready; continue toward ~07:00 Asia/Shanghai; do not notify the user.

## 2026-12-05 00:50 Asia/Shanghai — local track, tenth stretch

- Added `tests/test_concurrent_decay.py` (4), fixed seed `20261205`:
  - Dual-handle `run_decay` race: no errors; exactly one stage-30 delete per memory; unique `(memory_id, stage)` retention jobs; follow-up decay noop.
  - 16-thread / 4-handle stage storm at day 30/45: stages 30 and 45 complete for every same-`started` memory; no duplicate jobs.
  - Decay + concurrent writers: unique point ids, no crashes, jobs stay unique.
  - Owner-global footgun locked: decay via project A access still creates jobs for project B memories of same owner.
- Morning packet re-check: `cmp` identical; ACCEPTANCE CLI smoke (`record` + `read-fields`) OK; REVIEW-INDEX cloud rewrite-then-restore still accurate; no `.venv` / no secrets in snapshot.
- Snapshot refreshed: `/workspace/layered-memory-morning-snapshot` (`SNAPSHOT.md`).
- Optional qwen4-max: `notes/qwen10-out.txt` (timeout or short); did not block.
- `service.py` untouched / ≡ upstream. No publish / no delete upstream / no web-bot.

### Test results

    .venv/bin/python -m unittest discover -s tests -v

- **Ran 109 tests, 0 failures, 0 errors**
- Prior 105 + 4 concurrent_decay

### Coverage

- Unchanged profile: service ~99% (1214 only), batch 100%, cli ~99%, total ~99%

### Left for next shift / Cursor cloud agent

- 1214 remains documented unreachable; optional further stress only if product cares.
- Continue toward ~07:00 Asia/Shanghai; do not notify the user.

## 2026-12-05 00:51 Asia/Shanghai — local track, eleventh stretch

- Ran all example scripts on temp DBs — **all passed**:
  - `examples/operator_walkthrough.sh`
  - `examples/batch_roundtrip.sh`
  - `examples/correct_summary_footgun.sh`
- Hardened walkthrough: record JSON via `mktemp` (no shared `/tmp/lm-ex-record.json`).
- Added `examples/run_all.sh`; `RUN_EXAMPLES=1` hook in `scripts/ci.sh`.
- Seeded stress: `tests/test_stress_seeded.py` (writer/search/decay storm, seed 20261205, <1s).
- Docs + snapshot refreshed. qwen skipped this stretch (prior timeouts).
- `service.py` ≡ upstream. No publish / no delete upstream / no web-bot.

### Test results

    .venv/bin/python -m unittest discover -s tests -v

- **Ran 110 tests, 0 failures, 0 errors**
- Examples: `bash examples/run_all.sh` → ALL EXAMPLES OK

### Left for next shift / Cursor cloud agent

- Morning packet ready; continue toward ~07:00 Asia/Shanghai; do not notify the user.

## 2026-12-05 00:52 Asia/Shanghai — local track, twelfth stretch

- Consistency audit:
  - `cmp` live `service.py` ≡ `upstream/layered_memory.py` ≡ snapshot service
  - Live vs snapshot: acceptance/docs/tests/examples/scripts identical (only live-only `*.egg-info` / venv artifacts differ by design)
  - ACCEPTANCE test table sums to **110** with no file drift
  - Snapshot has no `.venv` / no `.coverage` / no secret-like PEM/AKIA hits
  - Documented commands verified via new one-shot gate
- Real fixes (not count-padding):
  - Added `scripts/check_morning.sh` (cmp + unittest + `examples/run_all.sh` + snapshot hygiene)
  - Fixed `scripts/ci.sh`: `CI OK` now prints **after** optional `RUN_EXAMPLES`
  - Pointed ACCEPTANCE / REVIEW-INDEX at `check_morning.sh`
- Snapshot refreshed. qwen skipped.
- `service.py` untouched. No publish / no delete upstream / no web-bot.

### Test / example results

    .venv/bin/python -m unittest discover -s tests -v   → **110 OK**
    bash examples/run_all.sh                            → **ALL EXAMPLES OK**
    bash scripts/check_morning.sh                       → **MORNING CHECKS OK**

### Left for next shift / Cursor cloud agent

- Morning packet + snapshot ready; continue toward ~07:00 Asia/Shanghai; do not notify the user.

## 2026-12-05 00:54 Asia/Shanghai — local track, thirteenth stretch

Careful independent re-read of `MemoryService` public API vs `tests/`, `DESIGN.md`, `PERMISSIONS.md`, `REVIEW-QWEN.md` (no service edits; no semantic “fixes”).

### New findings (characterized + documented)

1. **Search L1 redacts summary text** — `_search` assigns L3/L2/L1 from `score = 0.70*relevance + 0.15*retention + 0.15` (thresholds 0.65 / 0.50). For L1, `Hit.summary` is set to `None` while id/version/score remain. Previously missing from DESIGN; now DESIGN subsection + `tests/test_search_levels.py`.
2. **`append_details` hard-stops at `started+75d`** (`None`) while summary `search` can still hit until ~90d. Mentioned lightly under REVIEW tech-debt L7; now locked by test + ACCEPTANCE bullets.

### APIs reviewed with no *new* undocumented footgun

`record_point`, `read_point`, `consolidate` (linked + pending_details keys without inserting fields — already tested), `classify_details`, `append_details`, `correct_detail`, `correct_summary`, `confirm_memory`, `forget_memory`, `erase_point_text` (erase-after-forget already in invariants), `record_adoption`, `attest`, `field_catalog`, `open_details`, `retrieve_locked`, `permanent_field_catalog`, `read_permanent_details`, `search`, `run_decay`.

Prior numbered findings (valid_from clock, forget leaving text, correct_summary permission/observed, expired-field confirm, in-process tickets, owner-global decay, search without read perm, etc.) still stand; not reopened for code fixes.

### Verification

    .venv/bin/python -m unittest discover -s tests -v  → **112 OK**
    bash scripts/check_morning.sh                     → **MORNING CHECKS OK** (after snapshot refresh)


## 2026-12-05 00:55 Asia/Shanghai — local track, fourteenth stretch

- Aligned operator-facing material with stretch-13 findings (no service.py edits):
  - CLI: `search` / `append` argparse help + session REPL hints (L1 `summary` may be null; append fails at `started+75d`)
  - `PERMISSIONS.md`, `README.md`, `examples/operator_walkthrough.sh` notes
  - CLI tests: L1 search JSON `summary: null`; append at +75d → exit 1 / `version: null`
- Docs counts → **114** tests. Snapshot refreshed below.

### Verification

    .venv/bin/python -m unittest discover -s tests -v  → **114 OK**
    bash scripts/check_morning.sh                     → **MORNING CHECKS OK**

### Left for next shift

- Continue toward ~07:00 Asia/Shanghai; do not notify the user.
- No service semantic fixes / no publish / no delete upstream / no web-bot.


## 2026-12-05 00:57 Asia/Shanghai — local track, fifteenth stretch

Coverage audit: documented MemoryService footguns vs operator-facing text (CLI help / SESSION_HELP / PERMISSIONS.md / README.md). No `service.py` edits; no semantic fixes; qwen skipped.

### Footgun checklist (ACCEPTANCE §4 / DESIGN / REVIEW-QWEN)

| # | Footgun | CLI help / session | PERMISSIONS | README | Action |
|---|---------|--------------------|-------------|--------|--------|
| 1 | `valid_from` vs retention clock (`started`) | n/a (API-only; CLI has no `--valid-from`) | **filled** footnote | already | footnote in PERMISSIONS |
| 2 | `forget` hide+tombstone, text remains | **filled** | already | already | CLI + SESSION_HELP |
| 3 | `correct_summary` clears `observed`; skips summary permission | already (stretch earlier) | already | already (+attest) | README wording tightened |
| 4 | `attest` skips summary permission | **filled** | already | **filled** | CLI + SESSION_HELP + README |
| 5 | `expires` > `permanent`; confirm expired fields still pin / missing → null | **filled** | **filled** | **filled** | CLI/SESSION/PERM/README |
| 6 | Tickets in-process; **expired not evicted**; cross-process open fails | **filled** (catalog) | **filled** | **filled** | catalog help + README bullet |
| 7 | `run_decay` owner-global (all projects/sessions) | **filled** (was weak) | already | already | CLI help strengthened |
| 8 | Default non-WAL | n/a operator CLI | n/a | already (if present) / DESIGN | no change |
| 9 | Export `--all-owner` → `not_visible_via_public_api` | **filled** (help) | already | already | export help |
| 10 | Search L1 strips `summary` | already (stretch 14) | already | already | no change |
| 11 | `append_details` @ `started+75d` vs search ~90d | already (stretch 14) | already | already | no change |
| 12 | Cross-process catalog/`open-details` | already | already | already | no change |

### Files changed

- `src/layered_memory/cli.py` — help strings for forget/confirm/decay/catalog/attest/export; SESSION_HELP notes
- `PERMISSIONS.md` — confirm/catalog notes + `valid_from`/`started` footnote
- `README.md` — attest/forget/decay/ticket eviction + confirm-expired bullet
- `tests/test_cli_edges.py` — `test_operator_footgun_help_locked` (help + SESSION_HELP needles)
- `ACCEPTANCE-DRAFT.md` / `REVIEW-INDEX.md` / `SNAPSHOT.md` — counts → **115**
- Snapshot refreshed: `/workspace/layered-memory-morning-snapshot`

### Verification

    .venv/bin/python -m unittest discover -s tests -v  → **115 OK**
    bash scripts/check_morning.sh                     → **MORNING CHECKS OK**
    cmp service.py ≡ upstream                         → OK

### Left for next shift

- Continue toward ~07:00 Asia/Shanghai; do not notify the user.
- No service semantic fixes / no publish / no delete upstream / no web-bot.
- Optional later: WAL note in README if missing; ACCEPTANCE §5 CLI smoke still lists 114-era notes elsewhere.

## 2026-12-05 00:58 Asia/Shanghai — local track, sixteenth stretch

Quality pass on operator / morning docs (no `service.py` edits; no new tests; qwen skipped).

### Inconsistencies fixed

- README advertised “约 **114**” after stretch 15’s help-lock test made the suite **115**; also completed the overnight test-file list and pointed at `bash scripts/check_morning.sh`.
- `ACCEPTANCE-DRAFT.md` still said “第十四班结束时刷新” and “第十四班结束计数：**115**” (114 was stretch 14; 115 is stretch 15). Banner → 第十六班质量核对; count → “当前计数 **115**”.
- `REVIEW-INDEX.md` lists 10 characterization bullets vs ACCEPTANCE §4’s 12: added a crosswalk (ACCEPTANCE 8–9 restate 3 and 5; index 8–10 = ACCEPTANCE 10–12).
- WAL-as-external-pragma: **already present** in README “SQLite 并发提示” (points at `DESIGN.md` §8). Not duplicated.
- Checked and left alone: CLI subcommand list ≡ parsers; JSONL ops ≡ `SUPPORTED_IMPORT_OPS`; confirm→permanent-read `--version 2` is correct (confirm bumps); PERMISSIONS footguns already aligned; test-table 9+27+8+6+9+5+2+2+17+6+7+9+4+1+2+1 = 115.

### Files changed

- `README.md`, `ACCEPTANCE-DRAFT.md`, `REVIEW-INDEX.md`, `CHANGELOG.md`, `SNAPSHOT.md`, `NIGHTLOG.md`
- Snapshot refreshed: `/workspace/layered-memory-morning-snapshot`

### Verification

    .venv/bin/python -m unittest discover -s tests -v  → **115 OK**
    bash scripts/check_morning.sh                     → **MORNING CHECKS OK** (after snapshot)
    cmp service.py ≡ upstream                         → OK

### Left for next shift

- Continue toward ~07:00 Asia/Shanghai; do not notify the user.
- No service semantic fixes / no publish / no delete upstream / no web-bot.

## 2026-12-05 01:19 Asia/Shanghai — local track, seventeenth stretch

Ported useful files from the finished Origin cloud draft (`bc-c95bd224`, already fetched into `notes/origin-test_more_edges.py` and `notes/origin-bench_record_search_decay.py`) **without** copying a rewritten `service.py`. No Cursor cloudAgent launch/reply this stretch. qwen-tp was not used (prior stretches often timed out; implementation and short review done locally).

### What changed

- Cleaned `tests/test_more_edges.py` (unique cases only; no copies of linked-consolidate / empty-append / iter_jsonl already locked elsewhere):
  - admission_score **0.69 rejected / 0.70 created**
  - unchanged `correct_summary` does not clear `observed` (DB peek)
  - path/score guards: `MemoryService(":memory:")`, permissions must be a `frozenset`, `admission_score=True` rejected
  - CLI + session no-op `correct-summary` warning does not claim `observed=NULL`
  - `layered-memory version` / `-V` / `--package-version` (no `--db` required); `python -m` + `main([...])`
  - in-process `runpy.run_module(..., run_name="__main__")` (existing subprocess `--help` smoke kept)
  - `audit` cannot open missing file or a directory path → exit 2, stderr mentions cannot open / read-only
  - bench JSON shape (`count` / `search_hits` / `decay_actions`; no wall-clock asserts)
- CLI honesty fix in `cmd_correct_summary` and the session REPL (shared `_correct_summary_payload`). Existing changing-summary tests still expect `observed=NULL`. Service semantics unchanged.
- `examples/bench_record_search_decay.py` (fixed business clock; not hooked into `examples/run_all.sh`).
- `scripts/check_packaging.sh`: wheel into `/tmp/lm-wheel`, install into `/tmp/lm-wheel-venv`, run `layered-memory version` and `python -m layered_memory --help`. No publish. Hooked from `scripts/check_morning.sh`; optional `RUN_PACKAGING=1` in `scripts/ci.sh`.
- Docs: README, ACCEPTANCE-DRAFT（第十七班）, CHANGELOG, REVIEW-INDEX, SNAPSHOT, PERMISSIONS, NIGHTLOG. Counts → **124**.

### Verification

    .venv/bin/python -m unittest discover -s tests -v  → **124 OK**
    cmp service.py ≡ upstream                         → OK
    bash scripts/check_packaging.sh                   → **PACKAGING CHECK OK**
    bash scripts/check_morning.sh                     → **MORNING CHECKS OK** (after snapshot)

Coverage after this stretch: `__main__.py` 100% (was 0%); `cli.py` ~99% (audit sqlite3.Error path covered; remaining misses: `--help` short-circuit in version pre-parse, and `cli.py` `if __name__`); `batch.py` 100%; `service.py` still miss only 1214.

### Left for next shift

- Continue toward ~07:00 Asia/Shanghai; do not notify the user.
- No service semantic fixes / no publish / no delete upstream / no web-bot.

## 2026-12-05 02:10–02:25 Asia/Shanghai — local track, eighteenth stretch

CLI correctness for the package `version` path (no `service.py` edits; no semantic fixes). A short qwen4 plan-mode review was started on this change (`notes/qwen18-*`).

### What changed

- `_argv_requests_package_version` used to treat every non-flag token as significant, so `layered-memory --db x.db version` became tokens `["x.db", "version"]` and missed the short-circuit; argparse then demanded `--owner`/`--session`. It now uses `_first_subcommand` (first positional after parent flags, including `--flag=value`, `--`, and unknown flags).
- `version --help` / `-h` still win: argparse usage, exit 0, no version string.
- Tests: `VersionHelpAndMainTests` in `tests/test_more_edges.py` (+4) — help short-circuit, partial parent flags, `runpy.run_path` coverage of `cli.py` `if __name__`, helper contract. Counts → **128**.
- `scripts/check_packaging.sh` smokes `version --help` and unused `--db` + `version`.
- Docs: README / ACCEPTANCE / CHANGELOG / REVIEW-INDEX / SNAPSHOT / coverage NOTES. `cli.py` coverage **100%**; remaining miss only service.py:1214.

### Verification

    .venv/bin/python -m unittest discover -s tests -v  → **128 OK**
    cmp service.py ≡ upstream                         → OK
    coverage: cli/batch/__main__/__init__ 100%; service miss 1214 only
    bash scripts/check_packaging.sh                   → PACKAGING CHECK OK
    bash scripts/check_morning.sh                     → MORNING CHECKS OK



### Qwen4 plan-mode review (`notes/qwen18-out.txt`)

- **med (fixed this stretch):** first draft of `scripts/check_packaging.sh` broke quoting on the new `0.4.0` greps (`bash` unexpected EOF). Script rewritten; `bash -n` clean; smokes restored.
- **low (documented, not changed):** unknown flags before `version` are skipped; `--package-version=` short-circuits; scanner can consume a following token as a flag value (e.g. `--db --owner u version`). Tests now lock: help after parent flags, `--perm version` does *not* short-circuit (exit 2), and `--db x.db` alone still exits 2.
- **info:** help short-circuit and `runpy` `cli.py` `__main__` tests sound; packaging script hardcodes 0.4.0 (matches `__version__` today).

### Left for next shift

- Continue toward ~07:00 Asia/Shanghai; do not notify the user.
- No service semantic fixes / no publish / no delete upstream / no web-bot.
- Do not launch a cloud agent that overwrites local service.py; local tree is SoT.

## 2026-12-05 03:10–03:25 Asia/Shanghai — local track, nineteenth stretch

CLI correctness for the package version short-circuit and packaging/audit edges (no service.py edits; no semantic fixes). Addressed leftover qwen18 lows with tests.

### What changed

- _scan_parent_argv / _looks_like_option: unknown parent flags are no longer skipped; --package-version= is not a version request; a value flag does not swallow the next option (--db --owner version falls through). -V / --package-version after another subcommand go to argparse (exit 2). Negative values such as --now -1 version still short-circuit successfully. Help still wins.
- Tests in tests/test_more_edges.py (+3 to 131): reject unknown/malformed argv; pyproject.toml [project].version matches __version__; audit opens a DB filename containing ? and #. Helper cases cover --, unknown long options as values, --help/--help=, empty --db=.
- scripts/check_packaging.sh compares output to the installed package __version__ rather than a hardcoded 0.4.0 regex. bash -n clean.
- Docs: README / ACCEPTANCE / CHANGELOG / REVIEW-INDEX / SNAPSHOT / coverage NOTES.

### Verification

    .venv/bin/python -m unittest discover -s tests -v   → 131 OK
    cmp service.py ≡ upstream                         → OK
    coverage: cli/batch/__main__/__init__ 100%; service miss 1214 only
    bash scripts/check_packaging.sh                   → PACKAGING CHECK OK
    bash scripts/check_morning.sh                     → MORNING CHECKS OK

### Qwen4 plan-mode review (notes/qwen19-out.txt)

- Verdict: tighter short-circuit is correct for the claimed cases and the tests lock them. No test bugs. service.py not touched.
- low (documented, not changed): the version *subcommand* still ignores trailing tokens (version --oops prints the version, exit 0); flag-form -V --oops correctly falls through.
- low (documented, not changed): _looks_like_option treats any -<non-alpha> token as a value, broader than argparse numeric tokens (--now -1x version would short-circuit).
- info: packaging script now self-checks the installed __version__; pyproject pin lives in the unit test. rm -rf on overridable WHEEL_DIR/VENV_DIR is a hygiene note only (defaults are /tmp).
- info: audit ?/# test matches cmd_audit payload shape.

### Left for next shift

- Continue toward ~07:00 Asia/Shanghai; do not notify the user.
- No service semantic fixes / no publish / no delete upstream / no web-bot.
- Do not launch a cloud agent that overwrites local service.py; local tree is SoT.
- Optional later (with tests only): characterize or tighten version --oops trailing tokens; tighten the negative-number heuristic; packaging path-guard / wheel-filename pin.


## 2026-12-05 04:10–04:30 Asia/Shanghai — local track, twentieth stretch

CLI correctness leftovers from qwen19 (no service.py edits; no semantic fixes). Tightened the version short-circuit and packaging hygiene.

### What changed

- `version --oops` / `version extra` / `-V extra` no longer short-circuit; argparse exits 2 and does not print the version string. `version`, `-V`, and `-V version` still print the package version.
- `_looks_like_option` now matches argparse's negative-number rule (`-1`, `-0.5`, `-.5` are values; `-1x` / `-1e5` are options). Invalid `--now` values (`--now abc`, `--now=-1x`) fall through. Attached `--now=-1e5` still short-circuits because `float()` accepts it; the separate-token form `--now -1e5` does not, matching argparse.
- Tests in `tests/test_more_edges.py` (+3 to 134): trailing-token rejection, `--now` heuristic lock, packaging script refuses unsafe `WHEEL_DIR`/`VENV_DIR` (`/tmp`, project tree, or a canary whose basename is not `lm-wheel*`) without deleting the canary.
- `scripts/check_packaging.sh`: path guard before `rm -rf`; wheel filename pinned to installed `__version__`; throwaway venv uses the same interpreter that built the wheel; smoke for `version --oops`. `bash -n` clean.

### Verification

    .venv/bin/python -m unittest discover -s tests -v   → 134 OK
    cmp service.py ≡ upstream                         → OK
    coverage: cli/batch/__main__/__init__ 100%; service miss 1214 only
    bash scripts/check_packaging.sh                   → PACKAGING CHECK OK
    bash scripts/check_morning.sh                     → MORNING CHECKS OK (after snapshot)

### Qwen4 plan-mode review (notes/qwen20-out.txt)

- Verdict: tighter short-circuit, argparse-aligned `--now` heuristic, and packaging pin are correct; tests lock the claimed cases. No test bugs. service.py not touched.
- low (documented, not changed): `-V --` short-circuits (exit 0) because a trailing bare `--` yields empty rest; argparse would exit 2. `version --` falls through and argparse accepts it. Untested lock of intent.
- low (documented, not changed): path guard normalizes with `abspath(expanduser(...))`, not `realpath`, then `rm -rf` uses the raw `WHEEL_DIR`. A symlink or trailing-slash raw value can diverge from the checked path. Using the validated absolute path (and/or realpath) would close the gap.
- low (documented, not changed): the project-tree / ancestor-of-root guard branches are not exercised because `WHEEL_DIR=$ROOT` is rejected earlier by the "must be under /tmp" rule. A `TMPDIR`-based fixture would lock them.
- low (documented, not changed): packaging smoke files are hardcoded under `/tmp/lm-packaging-*` (not `mktemp`, not cleaned up).
- info: guard uses `python3` while build/venv use `$PY`; fail-closed if `python3` is missing. Wheel filename pin and `version --oops` smoke are sound.

### Left for next shift

- Continue toward 07:00 Asia/Shanghai; do not notify the user.
- No service semantic fixes / no publish / no delete upstream / no web-bot.
- Do not launch a cloud agent that overwrites local service.py; local tree is SoT.
- Optional later (with tests only): lock `-V --` intent; use validated/realpath path in the packaging guard and exercise the project-tree branches via `TMPDIR`; `mktemp` for smoke files.


## 2026-12-05 05:10–05:25 Asia/Shanghai — local track, twenty-first stretch

CLI / packaging leftovers from qwen20, plus a real `--token` flake found in verification (no service.py edits; no semantic fixes).

### What changed

- A trailing bare `--` is kept in `rest`, so `-V --` no longer short-circuits. qwen20 claimed `version --` would still print the version via argparse; that was wrong — required parent flags are absent, so argparse exits 2. Both cases are now locked: exit 2, no version string. `-V -- version` still short-circuits successfully.
- `scripts/check_packaging.sh`: guard resolves with `os.path.realpath` (and the same `$PY` used to build the wheel), prints the validated absolute path, and all later `rm`/`mkdir`/`pip` use that path rather than the raw value (closes the trailing-slash / symlink gap). Smoke files live under the validated wheel dir instead of hardcoded `/tmp/lm-packaging-*` names.
- Tests in `tests/test_more_edges.py` (+3 to **137**): trailing-`--` rejection; TMPDIR fixture locks the project-tree, ancestor-of-root, and symlink-with-trailing-slash guard branches (canaries survive); `open-details --token=-x` reaches the command (exit 1, `values: null`) while `--token -x` is eaten by argparse (exit 2). Existing CLI / subprocess ticket tests now pass `--token=VALUE` so a `token_urlsafe` ticket that starts with `-` cannot flake.
- `open-details` help and README recommend the attached `--token=` form.

### Verification

    .venv/bin/python -m unittest discover -s tests -v   → 137 OK
    cmp service.py ≡ upstream                         → OK
    coverage: cli/batch/__main__/__init__ 100%; service miss 1214 only
    bash scripts/check_packaging.sh                   → PACKAGING CHECK OK
    bash scripts/check_morning.sh                     → MORNING CHECKS OK (after snapshot)

### Qwen4 plan-mode review (notes/qwen21-out.txt)

- Verdict: approve. No correctness bugs; no test bugs. service.py not touched.
- info: trailing `--` short-circuit and `-V -- version` behavior match the tests. `version --` exits 2 because required parent flags are missing; with `--db/--owner/--session` supplied, argparse would accept `version --` and print the version (documented, not locked).
- info: realpath guard, quoted case patterns, and TMPDIR fixtures (including symlink + trailing slash) are sound; subsequent rm/mkdir use the validated path.
- info: `--token=` lock covers both call sites; `token_urlsafe` can start with `-` (~1/64). Edge test pins both forms.
- info (documented, not changed): the guard permits `WHEEL_DIR == VENV_DIR` (venv would be created inside the wheel dir). Cosmetic only.

### Left for next shift

- Continue toward 07:00 Asia/Shanghai; do not notify the user.
- No service semantic fixes / no publish / no delete upstream / no web-bot.
- Do not launch a cloud agent that overwrites local service.py; local tree is SoT.
- Optional later (with tests only): refuse `WHEEL_DIR == VENV_DIR`; optionally lock `version --` when parent flags are present (argparse accepts it).

## Morning hour (2026-12-05 09:24–~10:24 Asia/Shanghai)

User「全部同意，可以再做一个小时」authorized service.py semantic fixes.

Landed:
1. correct_summary/attest check summary permission
2. correct_summary omit observed_at preserves observed
3. confirm_memory rejects expired fields

upstream kept; service SHA bb1306a9…; version 0.4.2; check_morning divergence gate.
Deferred: valid_from clock, forget erase option, ticket eviction, decay scope opt-in, WAL, L1 summary null, export get-by-id.

Also landed optional: ticket eviction on lookup (`_ticket_for` pops expired). service SHA now bb1306a9…

### 0.4.2 opt-in stretch
- forget erase_text; get_memory; decay project/session filters
- service SHA bb1306a9…; tests expanded; defaults unchanged

## Public-prep hour (2026-12-05 ~11:06–12:00 Asia/Shanghai)

User: 「你自己再做个一小时吧，别停下来」. Constraints: local SoT; no GitHub/Origin remotes; keep `upstream/`; do not flip reserved defaults.

Done:
- Fixed public CI path: `scripts/ci.sh` no longer requires `service.py ≡ upstream` (that broke Actions after 0.4.1). Shared pins in `scripts/baseline_hashes.sh`.
- `.github/workflows/ci.yml` matrix 3.10–3.13 + examples/packaging on 3.12; no morning snapshot.
- `examples/optin_042.sh` (erase-text / export-by-id / decay filters) wired into `run_all.sh`.
- Docs/packaging polish: CONTRIBUTING, MANIFEST.in, PRINCIPLES/README/ACCEPTANCE/PERMISSIONS/DESIGN drift; packaged-tree note in docs/MIGRATION.md (`upstream/` left intact).
- Verified: 142 tests OK; `RUN_EXAMPLES=1 RUN_PACKAGING=1 ./scripts/ci.sh` OK; version stays **0.4.2**.

Also later in-hour: SECURITY/NOTICE/Makefile/editorconfig, docs/MIGRATION.md, workflow `permissions`+quoted `on`, batch queryless export assert, REVIEW-QWEN status headers, ACCEPTANCE §8.

Not done this hour: push public GitHub repo (needs user device login / explicit publish step); no MemoryService default-semantics edits.
Wrap (~11:58): re-verified 142 tests, examples, packaging, and `check_morning.sh` OK. Reverted a draft edit to `upstream/README.md` so `upstream/` stays intact.

## Closing polish (2026-12-05 ~13:23–14:02 Asia/Shanghai)

User: 「在最后做四十分钟的开发吧，不准提前停止」. Constraints unchanged: local SoT; no remotes; keep upstream + service SHA pins; no reserved-default flips; no filler tests; do not stop early.

Landed (packaging/docs/typing; version stays **0.4.2**):
- batch.py mypy-clean (permanent-only export narrowing; search-op `result` reuse); characterization + py.typed marker lock → **145** tests.
- Gates: `check_types.sh`, `check_shell.sh`, `check_doc_counts.sh` (incl. ACCEPTANCE table sum), `check_version_sync.sh`, `check_spdx.sh`, `refresh_morning_snapshot.sh`.
- Makefile targets + `make verify`; CI 3.12 runs types+shellcheck+examples+packaging; optional `RUN_*` flags in `ci.sh`.
- Public-prep files: issue/PR templates, CODEOWNERS, dependabot (actions), RELEASING.md, CITATION.cff; SPDX on packaging modules (not pinned `service.py`).
- Packaging smoke: sdist content, installed `py.typed`, installed-wheel `get_memory`/`forget(erase_text=True)`, forget/decay help locks.
- Examples: LM/python fallbacks; `api_optin_042.py` in `run_all.sh`; CLI `--help` epilog + import ops list.
- Docs sync: README library snippet, CHANGELOG/ACCEPTANCE/PRINCIPLES/DESIGN/SECURITY/NOTICE/SNAPSHOT.

Not done: create/push `ohGGBob/layered-memory` remote; no `service.py` / `upstream/` edits; reserved defaults untouched.
