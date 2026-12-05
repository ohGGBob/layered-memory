"""Small deterministic timing of record, search, and decay.

Usage: PYTHONPATH=src python3 examples/bench_record_search_decay.py [count]
The clock is fixed. This does not change the database format.
"""

from __future__ import annotations

import json
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from layered_memory import DAY, Access, Draft, MemoryService


def main() -> int:
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 200
    access = Access(
        "bench",
        "s",
        "p",
        frozenset({
            "conversation:write",
            "conversation:read",
            "memory:write",
            "memory:decay_owner",
        }),
    )
    started = 1_000_000.0
    with tempfile.TemporaryDirectory() as directory:
        service = MemoryService(Path(directory) / "bench.db")
        t0 = time.perf_counter()
        for index in range(count):
            now = started + index
            point = service.record_point(
                access, f"q{index}", f"fact {index}", source_key=f"k{index}", now=now
            )
            service.consolidate(
                access,
                point,
                Draft(f"fact {index}", f"k{index}"),
                admission_score=1,
                now=now,
            )
        record_s = time.perf_counter() - t0
        t1 = time.perf_counter()
        hits = service.search(access, "fact", limit=10, now=started + count).hits
        search_s = time.perf_counter() - t1
        t2 = time.perf_counter()
        actions = service.run_decay(access, now=started + 90 * DAY)
        decay_s = time.perf_counter() - t2
    json.dump(
        {
            "count": count,
            "record_s": round(record_s, 6),
            "search_s": round(search_s, 6),
            "search_hits": len(hits),
            "decay_s": round(decay_s, 6),
            "decay_actions": len(actions),
        },
        sys.stdout,
        sort_keys=True,
    )
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
