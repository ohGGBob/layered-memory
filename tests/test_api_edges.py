"""Extra public-API branch coverage without changing service semantics."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from layered_memory import Access, DAY, Detail, Draft, MemoryService


ALL = frozenset({
    "conversation:read", "conversation:write", "conversation:erase",
    "memory:write", "memory:manage_fields", "memory:confirm",
    "memory:read_pinned", "memory:forget", "memory:decay_owner",
    "memory:evidence", "memory:attest",
})


class ApiEdgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.svc = MemoryService(Path(self.temp.name) / "memory.db")
        self.access = Access("u", "s", "p", ALL)
        self.t = 100 * DAY

    def test_consolidate_idempotent_link_and_low_score_reject(self):
        point = self.svc.record_point(
            self.access, "q", "a", source_key="link", now=self.t
        )
        first = self.svc.consolidate(
            self.access, point, Draft("sum", "link"), admission_score=1, now=self.t
        )
        self.assertEqual(first.status, "created")
        second = self.svc.consolidate(
            self.access,
            point,
            Draft("sum", "link", details=(Detail("x", "x", "1"),)),
            admission_score=1,
            now=self.t,
        )
        self.assertEqual(second.status, "linked")
        self.assertEqual(second.memory_id, first.memory_id)
        self.assertEqual(second.pending_details, ("x",))

        other = self.svc.record_point(
            self.access, "q2", "a2", source_key="reject", now=self.t
        )
        rejected = self.svc.consolidate(
            self.access, other, Draft("nope", "reject"), admission_score=0.5, now=self.t
        )
        self.assertEqual(rejected.status, "rejected")

    def test_correct_detail_permanent_and_constraint_observed_rejected(self):
        point = self.svc.record_point(
            self.access, "c", "use chinese", source_key="c", now=self.t
        )
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft(
                "use chinese",
                "c",
                kind="constraint",
                canonical_key="lang",
                details=(Detail("note", "n", "v"),),
            ),
            admission_score=1,
            now=self.t,
        )
        version = self.svc.confirm_memory(
            self.access, adm.memory_id, adm.version,
            field_keys=("note",), now=self.t,
        )
        # Permanent field correction requires confirm (already held).
        bumped = self.svc.correct_detail(
            self.access, adm.memory_id, version, "note", "v2", now=self.t
        )
        self.assertEqual(bumped, version + 1)
        with self.assertRaises(ValueError):
            self.svc.correct_summary(
                self.access,
                adm.memory_id,
                bumped,
                "use english",
                observed_at=self.t,
                now=self.t,
            )

    def test_retrieve_locked_and_read_point_erase_roundtrip(self):
        point = self.svc.record_point(
            self.access, "q", "a", source_key="rp", now=self.t
        )
        self.assertEqual(self.svc.read_point(self.access, point, now=self.t), ("q", "a"))
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft("meal", "rp", details=(Detail("addr", "a", "road"),)),
            admission_score=1,
            now=self.t,
        )
        _search, token = self.svc.field_catalog(
            self.access, "meal", adm.memory_id, adm.version, now=self.t
        )
        locked, values = self.svc.retrieve_locked(
            self.access, token, ["addr"], now=self.t
        )
        self.assertEqual(values, {"addr": "road"})
        self.assertIsInstance(locked.constraints, tuple)
        self.assertTrue(self.svc.erase_point_text(self.access, point, now=self.t))
        self.assertIsNone(self.svc.read_point(self.access, point, now=self.t))
        # second erase is false
        self.assertFalse(self.svc.erase_point_text(self.access, point, now=self.t))

    def test_invalid_query_and_memory_file_guards(self):
        with self.assertRaises(ValueError):
            MemoryService("")
        with self.assertRaises(ValueError):
            self.svc.search(self.access, "x" * 5000, now=self.t)


if __name__ == "__main__":
    unittest.main()


class ApiEdgeMoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.svc = MemoryService(Path(self.temp.name) / "memory.db")
        self.access = Access("u", "s", "p", ALL)
        self.t = 100 * DAY

    def test_forget_then_search_and_permanent_read_empty(self):
        point = self.svc.record_point(
            self.access, "q", "visible", source_key="fg", now=self.t
        )
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft("visible", "fg", details=(Detail("k", "k", "v"),)),
            admission_score=1,
            now=self.t,
        )
        version = self.svc.confirm_memory(
            self.access, adm.memory_id, adm.version,
            field_keys=("k",), now=self.t,
        )
        self.assertTrue(self.svc.forget_memory(self.access, adm.memory_id, now=self.t))
        self.assertEqual(self.svc.search(self.access, "visible", now=self.t).hits, ())
        # permanent read after forget: typically None / empty depending on service
        values = self.svc.read_permanent_details(
            self.access, adm.memory_id, version, ["k"], now=self.t
        )
        self.assertTrue(values is None or values == {})

    def test_decay_noop_and_confirm_dead_field(self):
        # Fresh DB: decay has nothing to do
        self.assertEqual(list(self.svc.run_decay(self.access, now=self.t)), [])
        point = self.svc.record_point(
            self.access, "q", "a", source_key="dead", now=self.t
        )
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft("a", "dead", details=(Detail("gone", "g", "1"),)),
            admission_score=1,
            now=self.t,
        )
        # Confirm of a dead/missing field: service returns None (documented footgun).
        bumped = self.svc.confirm_memory(
            self.access, adm.memory_id, adm.version,
            include_summary=False, field_keys=("missing",), now=self.t,
        )
        self.assertIsNone(bumped)
