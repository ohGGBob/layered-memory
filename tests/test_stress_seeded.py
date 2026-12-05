"""Seeded multi-thread stress: writers + search + decay (deterministic, seconds)."""

from __future__ import annotations

import random
import tempfile
import threading
import unittest
from pathlib import Path

from layered_memory import Access, DAY, Detail, Draft, MemoryService


ALL = frozenset({
    "conversation:read", "conversation:write", "conversation:erase",
    "memory:write", "memory:manage_fields", "memory:confirm",
    "memory:read_pinned", "memory:forget", "memory:decay_owner",
    "memory:evidence", "memory:attest",
})


class SeededStressTests(unittest.TestCase):
    def test_seeded_writer_search_decay_storm(self):
        rng = random.Random(20261205)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        path = Path(temp.name) / "stress.db"
        handles = [MemoryService(path) for _ in range(3)]
        access = Access("stress", "s", "p", ALL)
        t0 = 80 * DAY
        errors: list[str] = []
        lock = threading.Lock()
        created: list[str] = []

        def writer(svc, start, count):
            for i in range(start, start + count):
                try:
                    now = t0 + (i % 5)
                    point = svc.record_point(
                        access, f"q{i}", f"a{i}",
                        source_key=f"st-{i}", now=now,
                    )
                    details = ()
                    if i % 2 == 0:
                        details = (Detail("n", "n", str(i)),)
                    adm = svc.consolidate(
                        access,
                        point,
                        Draft(f"sum-{i % 7}", f"st-{i}", details=details),
                        admission_score=1,
                        now=now,
                    )
                    with lock:
                        if adm.memory_id:
                            created.append(adm.memory_id)
                except Exception as exc:  # pragma: no cover
                    with lock:
                        errors.append(f"write:{exc!r}")

        def searcher(svc, n):
            for i in range(n):
                try:
                    q = f"sum-{rng.randint(0, 6)}"
                    svc.search(access, q, now=t0 + 10)
                except Exception as exc:  # pragma: no cover
                    with lock:
                        errors.append(f"search:{exc!r}")

        def decayer(svc):
            for day in (30, 45, 30, 60):
                try:
                    svc.run_decay(access, now=t0 + day * DAY)
                except Exception as exc:  # pragma: no cover
                    with lock:
                        errors.append(f"decay:{exc!r}")

        threads = [
            threading.Thread(target=writer, args=(handles[0], 0, 25)),
            threading.Thread(target=writer, args=(handles[1], 25, 25)),
            threading.Thread(target=searcher, args=(handles[2], 40)),
            threading.Thread(target=decayer, args=(handles[0],)),
            threading.Thread(target=decayer, args=(handles[1],)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(created), 40)
        # Ids unique among successful consolidations
        self.assertEqual(len(created), len(set(created)))
        # Follow-up single-threaded decay still succeeds
        leftover = handles[2].run_decay(access, now=t0 + 75 * DAY)
        self.assertIsInstance(leftover, tuple)


if __name__ == "__main__":
    unittest.main()
