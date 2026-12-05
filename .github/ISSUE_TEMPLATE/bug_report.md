---
name: Bug report
about: Something in MemoryService, CLI, batch, or packaging looks wrong
title: ""
labels: bug
---

## What happened

<!-- Observed behavior -->

## What you expected

<!-- Expected behavior -->

## Repro

```bash
# minimal commands / JSONL if possible
```

## Environment

- layered-memory version (`layered-memory version`):
- Python:
- OS:

## Notes

- Do **not** paste production DB contents, secrets, or private conversation text.
- Reserved defaults (please do not propose flipping casually): retention from `started`; default `forget` leaves point text; `expires` beats permanent; default `run_decay` owner-global; default non-WAL; L1 `Hit.summary` may be `None`.
