# Fixed Layered Memory

This directory contains the repaired single-file implementation and its
regression tests.

Run from this directory:

```powershell
python -m py_compile layered_memory.py test_layered_memory.py
python -m unittest -v test_layered_memory
```

The repaired file now includes the previously truncated service tail:
confirmation, permanent-field access, ticketed detail reads, search,
forgetting, point erasure, evidence attestations, adoption links, and decay.
Decay requires the owner-level `memory:decay_owner` permission. Summary
evidence is tracked by `summary_revision`, so field maintenance and field
expiry do not invalidate evidence.

The suite includes 9 regression tests, including a v3-to-v4 migration check.
