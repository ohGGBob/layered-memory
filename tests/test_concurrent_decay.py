"""Deterministic concurrent decay / multi-handle stress (characterization only)."""

from __future__ import annotations

import random
import sqlite3
import tempfile
import threading
import unittest
from collections import Counter
from pathlib import Path

from layered_memory import Access, DAY, Detail, Draft, MemoryService


ALL = frozenset({
    "conversation:read", "conversation:write", "conversation:erase",
    "memory:write", "memory:manage_fields", "memory:confirm",
    "memory:read_pinned", "memory:forget", "memory:decay_owner",
    "memory:evidence", "memory:attest",
})


class ConcurrentDecayTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "memory.db"
        self.t0 = 100 * DAY
        self.access = Access("u", "s", "p", ALL)
        self.rng = random.Random(20261205)

    def _handles(self, n=2):
        return [MemoryService(self.path) for _ in range(n)]

    def _seed(self, svc, n_memories=12, n_fields=4):
        mids = []
        for i in range(n_memories):
            point = svc.record_point(
                self.access, f"q{i}", f"a{i}",
                source_key=f"seed-{i}", now=self.t0,
            )
            details = tuple(
                Detail(f"f{j}", f"f{j}", f"{i}-{j}") for j in range(n_fields)
            )
            adm = svc.consolidate(
                self.access,
                point,
                Draft(f"sum-{i}", f"seed-{i}", details=details),
                admission_score=1,
                now=self.t0,
            )
            self.assertEqual(adm.status, "created")
            mids.append(adm.memory_id)
        return mids

    def _jobs(self):
        db = sqlite3.connect(self.path)
        try:
            return db.execute(
                "SELECT memory_id, stage FROM retention_jobs"
            ).fetchall()
        finally:
            db.close()

    def test_dual_handle_decay_no_duplicate_retention_jobs(self):
        """Two handles racing run_decay: no exceptions, unique (memory, stage) jobs."""
        h1, h2 = self._handles(2)
        mids = self._seed(h1, n_memories=10, n_fields=3)
        results = []
        errors = []
        lock = threading.Lock()

        def run(svc, label):
            try:
                actions = svc.run_decay(self.access, now=self.t0 + 30 * DAY)
                with lock:
                    results.append((label, actions))
            except Exception as exc:  # pragma: no cover
                with lock:
                    errors.append((label, repr(exc)))

        threads = [
            threading.Thread(target=run, args=(h1, "a")),
            threading.Thread(target=run, args=(h2, "b")),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])
        total_actions = sum(len(actions) for _label, actions in results)
        # Exactly one delete per memory at stage 30 (one field each).
        self.assertEqual(total_actions, len(mids))
        jobs = self._jobs()
        self.assertEqual(len(jobs), len(mids))
        self.assertEqual([stage for _mid, stage in jobs], [30] * len(mids))
        self.assertEqual([k for k, v in Counter(jobs).items() if v > 1], [])
        # Idempotent follow-up
        self.assertEqual(h1.run_decay(self.access, now=self.t0 + 30 * DAY), ())

    def test_multi_handle_stage_storm_is_serialized_and_complete(self):
        """Fixed-seed storm of decay calls at day 45 across 4 handles."""
        handles = self._handles(4)
        mids = self._seed(handles[0], n_memories=16, n_fields=4)
        errors = []
        lock = threading.Lock()

        def run(svc, idx):
            # Mix requested clocks; day-45 callers also apply stage 30 if needed.
            day = 30 if idx % 3 == 0 else 45
            try:
                svc.run_decay(self.access, now=self.t0 + day * DAY)
            except Exception as exc:  # pragma: no cover
                with lock:
                    errors.append(repr(exc))

        threads = [
            threading.Thread(target=run, args=(handles[i % 4], i))
            for i in range(16)
        ]
        self.rng.shuffle(threads)
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.assertEqual(errors, [])
        jobs = self._jobs()
        self.assertEqual([k for k, v in Counter(jobs).items() if v > 1], [])
        by_stage = Counter(stage for _mid, stage in jobs)
        # Every memory completed stage 30; stage 45 likewise (same started).
        self.assertEqual(by_stage[30], len(mids))
        self.assertEqual(by_stage[45], len(mids))

    def test_decay_plus_writers_do_not_corrupt_point_ids(self):
        """Writers on one handle while another decays — unique point ids, no crash."""
        writer, decay_svc = self._handles(2)
        self._seed(writer, n_memories=6, n_fields=3)
        point_ids = []
        errors = []
        lock = threading.Lock()
        stop = threading.Event()

        def write_loop():
            for i in range(30):
                if stop.is_set():
                    break
                try:
                    pid = writer.record_point(
                        self.access,
                        f"wq{i}",
                        f"wa{i}",
                        source_key=f"w-{i}",
                        now=self.t0 + i,
                    )
                    with lock:
                        point_ids.append(pid)
                except Exception as exc:  # pragma: no cover
                    with lock:
                        errors.append(f"write:{exc!r}")

        def decay_loop():
            for day in (30, 45, 60, 30, 45):
                try:
                    decay_svc.run_decay(
                        self.access, now=self.t0 + day * DAY
                    )
                except Exception as exc:  # pragma: no cover
                    with lock:
                        errors.append(f"decay:{exc!r}")

        threads = [
            threading.Thread(target=write_loop),
            threading.Thread(target=decay_loop),
            threading.Thread(target=decay_loop),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        stop.set()

        self.assertEqual(errors, [])
        self.assertEqual(len(point_ids), len(set(point_ids)))
        # Decay jobs still unique.
        self.assertEqual([k for k, v in Counter(self._jobs()).items() if v > 1], [])

    def test_owner_global_decay_from_other_project_handle(self):
        """Documented footgun: decay_owner from project A still processes project B."""
        svc = MemoryService(self.path)
        a = Access("owner", "s1", "proj-a", ALL)
        b = Access("owner", "s2", "proj-b", ALL)
        pa = svc.record_point(a, "qa", "aa", source_key="a", now=self.t0)
        adm_a = svc.consolidate(
            a, pa, Draft("sum-a", "a", details=(Detail("x", "x", "1"),)),
            admission_score=1, now=self.t0,
        )
        pb = svc.record_point(b, "qb", "ab", source_key="b", now=self.t0)
        adm_b = svc.consolidate(
            b, pb, Draft("sum-b", "b", details=(Detail("y", "y", "2"),)),
            admission_score=1, now=self.t0,
        )
        # Decay using only proj-a access — still touches proj-b memory.
        other = MemoryService(self.path)
        actions = other.run_decay(a, now=self.t0 + 30 * DAY)
        touched = {mid for mid, _action, _target, _key in actions}
        self.assertEqual(touched, {adm_a.memory_id, adm_b.memory_id})
        jobs = {(mid, stage) for mid, stage in self._jobs()}
        self.assertIn((adm_a.memory_id, 30), jobs)
        self.assertIn((adm_b.memory_id, 30), jobs)


if __name__ == "__main__":
    unittest.main()
