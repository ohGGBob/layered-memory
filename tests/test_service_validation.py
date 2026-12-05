"""Public-API validation / edge characterization (does not edit service.py)."""

from __future__ import annotations

import math
import tempfile
import unittest
from pathlib import Path

from layered_memory import Access, DAY, Detail, Draft, MemoryService
from layered_memory.service import Hit, Search


ALL = frozenset({
    "conversation:read", "conversation:write", "conversation:erase",
    "memory:write", "memory:manage_fields", "memory:confirm",
    "memory:read_pinned", "memory:forget", "memory:decay_owner",
    "memory:evidence", "memory:attest",
})


class ServiceValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "memory.db"
        self.svc = MemoryService(self.path)
        self.access = Access("u", "s", "p", ALL)
        self.t = 100 * DAY

    def test_access_and_constructor_guards(self):
        with self.assertRaises(ValueError):
            Access(" u", "s", "p", ALL)  # surrounding whitespace
        with self.assertRaises(ValueError):
            Access("u", "s", "p", frozenset({""}))  # empty perm string
        with self.assertRaises(ValueError):
            MemoryService(self.path, short_seconds=-1)
        with self.assertRaises(ValueError):
            MemoryService(self.path, short_cap=101)
        with self.assertRaises(ValueError):
            MemoryService(self.path, short_seconds=float("nan"))

    def test_record_point_idempotent_and_conflict(self):
        pid = self.svc.record_point(
            self.access, "q", "a", source_key="same", now=self.t
        )
        again = self.svc.record_point(
            self.access, "q", "a", source_key="same", now=self.t
        )
        self.assertEqual(pid, again)
        with self.assertRaises(ValueError) as ctx:
            self.svc.record_point(
                self.access, "q", "other", source_key="same", now=self.t
            )
        self.assertIn("source_key already belongs", str(ctx.exception))

    def test_clean_and_key_list_via_public_calls(self):
        with self.assertRaises(ValueError):
            self.svc.record_point(self.access, "  ", "a", source_key="k", now=self.t)
        with self.assertRaises(ValueError):
            self.svc.read_point(self.access, 0, now=self.t)
        # oversized question
        with self.assertRaises(ValueError):
            self.svc.record_point(
                self.access, "x" * 9000, "a", source_key="big", now=self.t
            )
        point = self.svc.record_point(
            self.access, "q2", "a2", source_key="k2", now=self.t
        )
        adm = self.svc.consolidate(
            self.access, point, Draft("sum", "k2"), admission_score=1, now=self.t
        )
        # confirm_memory uses key_list: empty field_keys with fields_only
        with self.assertRaises(ValueError):
            self.svc.confirm_memory(
                self.access, adm.memory_id, adm.version,
                include_summary=False, field_keys=(), now=self.t,
            )
        with self.assertRaises(ValueError):
            self.svc.confirm_memory(
                self.access, adm.memory_id, adm.version,
                include_summary=False, field_keys=tuple(f"k{i}" for i in range(65)),
                now=self.t,
            )
        # open_details / read_permanent: _requested_keys returns None for empty/oversized
        self.assertIsNone(
            self.svc.read_permanent_details(
                self.access, adm.memory_id, adm.version, [], now=self.t
            )
        )
        self.assertIsNone(
            self.svc.read_permanent_details(
                self.access, adm.memory_id, adm.version, ["k"] * 65, now=self.t
            )
        )

    def test_consolidate_score_and_detail_limits(self):
        point = self.svc.record_point(
            self.access, "q", "a", source_key="score", now=self.t
        )
        with self.assertRaises(ValueError):
            self.svc.consolidate(
                self.access, point, Draft("s", "score"),
                admission_score=1.5, now=self.t,
            )
        too_many = tuple(Detail(f"k{i}", f"k{i}", "v") for i in range(65))
        with self.assertRaises(ValueError):
            self.svc.consolidate(
                self.access, point, Draft("s", "score", details=too_many),
                admission_score=1, now=self.t,
            )

    def test_append_empty_and_correct_idempotent_paths(self):
        point = self.svc.record_point(
            self.access, "q", "a", source_key="idemp", now=self.t
        )
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft("sum", "idemp", details=(Detail("n", "n", "v"),)),
            admission_score=1,
            now=self.t,
        )
        # append with empty details → same version
        same = self.svc.append_details(
            self.access, adm.memory_id, adm.version, (), now=self.t
        )
        self.assertEqual(same, adm.version)
        # correct_detail same value → same version
        same2 = self.svc.correct_detail(
            self.access, adm.memory_id, adm.version, "n", "v", now=self.t
        )
        self.assertEqual(same2, adm.version)
        # missing key / bad version → None
        self.assertIsNone(
            self.svc.correct_detail(
                self.access, adm.memory_id, adm.version, "missing", "x", now=self.t
            )
        )
        self.assertIsNone(
            self.svc.correct_detail(
                self.access, adm.memory_id, adm.version + 9, "n", "x", now=self.t
            )
        )
        # correct_summary same text → same version
        same3 = self.svc.correct_summary(
            self.access, adm.memory_id, adm.version, "sum",
            observed_at=self.t, now=self.t,
        )
        self.assertEqual(same3, adm.version)
        with self.assertRaises(ValueError):
            self.svc.correct_summary(
                self.access, adm.memory_id, adm.version, "sum2",
                observed_at=self.t + 10, now=self.t,
            )

    def test_attest_future_and_open_details_bad_token(self):
        point = self.svc.record_point(
            self.access, "q", "a", source_key="att", now=self.t
        )
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft("sum", "att", details=(Detail("n", "n", "v"),)),
            admission_score=1,
            now=self.t,
        )
        with self.assertRaises(ValueError):
            self.svc.attest(
                self.access, adm.memory_id, adm.version,
                evidence_key="e", observed_at=self.t + 1, now=self.t,
            )
        self.assertIsNone(
            self.svc.open_details(self.access, "not-a-ticket", ["n"], now=self.t)
        )
        self.assertIsNone(
            self.svc.permanent_field_catalog(self.access, "missing", now=self.t)
        )
        self.assertIsNone(
            self.svc.field_catalog(
                self.access, "sum", "missing", 1, now=self.t
            )
        )
        self.assertIsNone(self.svc.open_details(self.access, "tok", [""], now=self.t))
        self.assertIsNone(self.svc.open_details(self.access, "tok", [1], now=self.t))  # type: ignore[list-item]
        self.assertIsNone(self.svc.open_details(self.access, "tok", ["x" * 129], now=self.t))



    def test_draft_scope_validity_and_duplicate_details(self):
        point = self.svc.record_point(
            self.access, "q", "a", source_key="draft1", now=self.t
        )
        with self.assertRaises(ValueError) as ctx:
            self.svc.consolidate(
                self.access, point, Draft("s", "draft1", scope="nope"),
                admission_score=1, now=self.t,
            )
        self.assertIn("invalid scope", str(ctx.exception))
        with self.assertRaises(ValueError):
            self.svc.consolidate(
                self.access,
                point,
                Draft("s", "draft1", valid_from=self.t + 10, valid_to=self.t),
                admission_score=1,
                now=self.t,
            )
        with self.assertRaises(ValueError) as ctx2:
            self.svc.consolidate(
                self.access,
                point,
                Draft(
                    "s",
                    "draft1",
                    details=(Detail("x", "x", "1"), Detail("x", "x", "2")),
                ),
                admission_score=1,
                now=self.t,
            )
        self.assertIn("duplicate or expired", str(ctx2.exception))
        with self.assertRaises(ValueError):
            MemoryService(self.path, short_seconds=float("inf"))
        with self.assertRaises(ValueError):
            MemoryService(self.path, short_seconds="nope")


if __name__ == "__main__":
    unittest.main()
