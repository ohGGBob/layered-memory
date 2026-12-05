"""Durability and process-boundary characterization tests.

These do not change MemoryService semantics. WAL is documented as a
recommended external opener, not enabled inside the service.
"""

from __future__ import annotations

import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from layered_memory import Access, DAY, Detail, Draft, MemoryService


ALL_PERMS = frozenset({
    "conversation:read",
    "conversation:write",
    "conversation:erase",
    "memory:write",
    "memory:manage_fields",
    "memory:confirm",
    "memory:read_pinned",
    "memory:forget",
    "memory:decay_owner",
    "memory:evidence",
    "memory:attest",
})


class DurabilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "memory.db"
        self.access = Access("u", "s", "p", ALL_PERMS)
        self.t = 100 * DAY

    def open_service(self):
        return MemoryService(self.path)

    def make(self, svc, key, summary, **kwargs):
        point = svc.record_point(
            self.access, key, summary, source_key=key, now=self.t
        )
        result = svc.consolidate(
            self.access, point, Draft(summary, key, **kwargs),
            admission_score=1, now=self.t,
        )
        self.assertEqual(result.status, "created")
        return point, result

    def test_reopen_after_close_preserves_memories_and_schema(self):
        svc = self.open_service()
        _, memory = self.make(
            svc, "meal", "猪脚饭", details=(Detail("addr", "地址", "road"),)
        )
        version = svc.confirm_memory(
            self.access, memory.memory_id, memory.version,
            include_summary=False, field_keys=("addr",), now=self.t,
        )
        self.assertTrue(
            svc.attest(
                self.access, memory.memory_id, version,
                evidence_key="ev", observed_at=self.t, now=self.t,
            )
        )
        mid = memory.memory_id
        del svc  # drop the in-process ticket map and connections

        again = self.open_service()
        hits = again.search(self.access, "猪脚饭", now=self.t).hits
        self.assertEqual(hits[0].memory_id, mid)
        self.assertEqual(
            again.read_permanent_details(
                self.access, mid, version, ["addr"], now=self.t
            ),
            {"addr": "road"},
        )
        # Tickets are process-local: a new process cannot open the old token.
        self.assertIsNone(
            again.open_details(self.access, "not-a-real-token", ["addr"], now=self.t)
        )
        with again._transaction() as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 4)
            self.assertEqual(
                db.execute(
                    "SELECT COUNT(*) FROM attestations WHERE memory_id = ?",
                    (mid,),
                ).fetchone()[0],
                1,
            )

    def test_crash_reopen_keeps_committed_rows_and_rejects_tombstoned_source(self):
        svc = self.open_service()
        point, memory = self.make(svc, "gone", "to vanish")
        self.assertTrue(svc.forget_memory(self.access, memory.memory_id, now=self.t))
        # Simulate process death: abandon the object without an orderly shutdown.
        del svc

        again = self.open_service()
        self.assertIsNone(again.read_point(self.access, point, now=self.t))
        with self.assertRaises(ValueError):
            again.record_point(
                self.access, "gone", "to vanish", source_key="gone", now=self.t
            )
        self.assertEqual(
            again.search(self.access, "to vanish", now=self.t).hits, ()
        )

    def test_default_journal_mode_is_not_wal_and_external_wal_is_compatible(self):
        svc = self.open_service()
        self.make(svc, "plain", "plain fact")
        with svc._transaction() as db:
            mode = db.execute("PRAGMA journal_mode").fetchone()[0]
        self.assertEqual(str(mode).lower(), "delete")

        # Recommended opener for callers: enable WAL outside MemoryService.
        # This must not require editing service.py.
        del svc
        raw = sqlite3.connect(self.path)
        try:
            result = raw.execute("PRAGMA journal_mode=WAL").fetchone()[0]
            self.assertEqual(str(result).lower(), "wal")
            raw.execute("PRAGMA busy_timeout = 5000")
            raw.commit()
        finally:
            raw.close()

        again = self.open_service()
        hits = again.search(self.access, "plain fact", now=self.t).hits
        self.assertEqual(len(hits), 1)
        with again._transaction() as db:
            self.assertEqual(
                str(db.execute("PRAGMA journal_mode").fetchone()[0]).lower(),
                "wal",
            )

    def test_expired_tickets_are_evicted_on_lookup(self):
        """Expired tickets are dropped from the process map when looked up."""
        svc = self.open_service()
        _, memory = self.make(
            svc, "ticket", "ticket meal",
            details=(Detail("addr", "地址", "road"),),
        )
        with mock.patch(
            "layered_memory.service.time.monotonic", return_value=2_000.0
        ):
            _, token = svc.field_catalog(
                self.access, "ticket meal", memory.memory_id, memory.version,
                now=self.t,
            )
        self.assertIn(token, svc._tickets)
        with mock.patch(
            "layered_memory.service.time.monotonic", return_value=2_000.0 + 5.01
        ):
            self.assertIsNone(
                svc.open_details(self.access, token, ["addr"], now=self.t)
            )
        self.assertNotIn(token, svc._tickets)

    def test_many_concurrent_writers_across_two_service_handles(self):
        first = self.open_service()
        second = self.open_service()
        ids = []
        errors = []
        lock = threading.Lock()

        def write(svc, index):
            try:
                point_id = svc.record_point(
                    self.access,
                    f"q{index}",
                    f"a{index}",
                    source_key=f"multi-{index}",
                    now=self.t,
                )
                with lock:
                    ids.append(point_id)
            except Exception as exc:  # pragma: no cover
                with lock:
                    errors.append(repr(exc))

        threads = []
        for i in range(40):
            svc = first if i % 2 == 0 else second
            threads.append(threading.Thread(target=write, args=(svc, i)))
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(ids), 40)
        self.assertEqual(len(set(ids)), 40)


if __name__ == "__main__":
    unittest.main()
