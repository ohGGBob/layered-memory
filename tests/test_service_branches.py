"""Chase remaining service.py coverage with public-API characterization only."""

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


class ServiceBranchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "memory.db"
        self.svc = MemoryService(self.path)
        self.access = Access("u", "s", "p", ALL)
        self.t = 100 * DAY

    def test_number_overflowerror_via_huge_int(self):
        # float(10**N) raises OverflowError on CPython → wrapped ValueError.
        with self.assertRaises(ValueError) as ctx:
            MemoryService(self.path, short_seconds=10**4000)
        self.assertIn("finite number", str(ctx.exception))

    def test_project_scope_false_when_access_project_is_none(self):
        proj = Access("u", "s", "proj", ALL)
        point = self.svc.record_point(
            proj, "q", "a", source_key="proj1", now=self.t
        )
        adm = self.svc.consolidate(
            proj, point, Draft("sum", "proj1", scope="project"),
            admission_score=1, now=self.t,
        )
        self.assertEqual(adm.status, "created")
        bare = Access("u", "s", None, ALL)
        self.assertFalse(
            self.svc.forget_memory(bare, adm.memory_id, now=self.t)
        )

    def test_consolidate_rejects_missing_point_and_permission(self):
        rejected = self.svc.consolidate(
            self.access, 99999, Draft("x", "x"),
            admission_score=1, now=self.t,
        )
        self.assertEqual(rejected.status, "rejected")

        point = self.svc.record_point(
            self.access, "q", "a", source_key="perm1", now=self.t
        )
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft("sum", "perm1", permission="memory:confirm"),
            admission_score=1,
            now=self.t,
        )
        self.assertEqual(adm.status, "created")
        limited = Access(
            "u", "s", "p",
            frozenset({"conversation:read", "conversation:write", "memory:write"}),
        )
        again = self.svc.consolidate(
            limited, point, Draft("sum", "perm1", permission="memory:confirm"),
            admission_score=1, now=self.t,
        )
        self.assertEqual(again.status, "rejected")

    def test_consolidate_links_identical_fact_on_new_point(self):
        p1 = self.svc.record_point(
            self.access, "q1", "body", source_key="lf1", now=self.t
        )
        first = self.svc.consolidate(
            self.access, p1, Draft("same-summary", "same-fact"),
            admission_score=1, now=self.t,
        )
        self.assertEqual(first.status, "created")
        p2 = self.svc.record_point(
            self.access, "q2", "body", source_key="lf2", now=self.t
        )
        second = self.svc.consolidate(
            self.access, p2, Draft("same-summary", "same-fact"),
            admission_score=1, now=self.t,
        )
        self.assertEqual(second.status, "linked")
        self.assertEqual(second.memory_id, first.memory_id)

    def test_classify_none_on_version_miss(self):
        point = self.svc.record_point(
            self.access, "q", "a", source_key="cl", now=self.t
        )
        adm = self.svc.consolidate(
            self.access, point, Draft("s", "cl"),
            admission_score=1, now=self.t,
        )
        self.assertIsNone(
            self.svc.classify_details(
                self.access, adm.memory_id, 999,
                (Detail("n", "n", "v"),), now=self.t,
            )
        )

    def test_confirm_noop_when_already_permanent(self):
        point = self.svc.record_point(
            self.access, "q", "a", source_key="cnf", now=self.t
        )
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft("s", "cnf", details=(Detail("n", "n", "v"),)),
            admission_score=1,
            now=self.t,
        )
        v = self.svc.confirm_memory(
            self.access, adm.memory_id, adm.version,
            field_keys=("n",), now=self.t,
        )
        again = self.svc.confirm_memory(
            self.access, adm.memory_id, v,
            field_keys=("n",), now=self.t,
        )
        self.assertEqual(again, v)

    def test_correct_detail_when_summary_expired(self):
        point = self.svc.record_point(
            self.access, "q", "a", source_key="ex1", now=self.t
        )
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft(
                "s",
                "ex1",
                expires_at=self.t + 10,
                details=(Detail("perm", "p", "v"), Detail("soft", "s", "1")),
            ),
            admission_score=1,
            now=self.t,
        )
        v = self.svc.confirm_memory(
            self.access, adm.memory_id, adm.version,
            include_summary=False, field_keys=("perm",), now=self.t,
        )
        later = self.t + 20
        # Permanent field after summary expiry still correctable (needs read_pinned).
        bumped = self.svc.correct_detail(
            self.access, adm.memory_id, v, "perm", "v2", now=later
        )
        self.assertEqual(bumped, v + 1)
        # Non-permanent field with dead summary → None
        self.assertIsNone(
            self.svc.correct_detail(
                self.access, adm.memory_id, bumped, "soft", "2", now=later
            )
        )

    def test_adopt_and_attest_false_paths(self):
        point = self.svc.record_point(
            self.access, "q", "a", source_key="ad", now=self.t
        )
        adm = self.svc.consolidate(
            self.access, point, Draft("s", "ad"),
            admission_score=1, now=self.t,
        )
        self.assertFalse(
            self.svc.record_adoption(
                self.access, adm.memory_id, 999, point, now=self.t
            )
        )
        self.assertFalse(
            self.svc.record_adoption(
                self.access, adm.memory_id, adm.version, 99999, now=self.t
            )
        )
        self.assertFalse(
            self.svc.attest(
                self.access, adm.memory_id, 999,
                evidence_key="e", observed_at=self.t, now=self.t,
            )
        )

    def test_open_details_none_when_ticket_field_expired(self):
        """Hit _open_ticket permanent/missing check (line ~932) without version bump.

        Confirming a field bumps version and voids the ticket earlier; instead
        expire the field so it drops out of _field_rows while ticket version matches.
        """
        point = self.svc.record_point(
            self.access, "q", "a", source_key="tk", now=self.t
        )
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft(
                "headline",
                "tk",
                details=(Detail("k", "k", "v", expires_at=self.t + 10),),
            ),
            admission_score=1,
            now=self.t,
        )
        catalogued = self.svc.field_catalog(
            self.access, "headline", adm.memory_id, adm.version, now=self.t
        )
        self.assertIsNotNone(catalogued)
        _search, token = catalogued
        self.assertEqual(
            self.svc.open_details(self.access, token, ["k"], now=self.t),
            {"k": "v"},
        )
        self.assertIsNone(
            self.svc.open_details(self.access, token, ["k"], now=self.t + 20)
        )


if __name__ == "__main__":
    unittest.main()
