"""Characterization tests for classify_details / append_details."""

from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from layered_memory import Access, DAY, Detail, Draft, MemoryService


ALL = frozenset({
    "conversation:read", "conversation:write", "conversation:erase",
    "memory:write", "memory:manage_fields", "memory:confirm",
    "memory:read_pinned", "memory:forget", "memory:decay_owner",
    "memory:evidence", "memory:attest",
})


class FieldOpsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.svc = MemoryService(Path(self.temp.name) / "memory.db")
        self.access = Access("u", "s", "p", ALL)
        self.t = 100 * DAY

    def make(self, key, summary, **kwargs):
        point = self.svc.record_point(
            self.access, key, summary, source_key=key, now=self.t
        )
        result = self.svc.consolidate(
            self.access, point, Draft(summary, key, **kwargs),
            admission_score=1, now=self.t,
        )
        self.assertEqual(result.status, "created")
        return point, result

    def test_classify_new_unchanged_conflict_unavailable_and_review_required(self):
        _, memory = self.make(
            "f",
            "fields",
            details=(
                Detail("live", "Live", "v1"),
                Detail("gone", "Gone", "old", expires_at=self.t + 1),
                Detail("secret", "Secret", "x", permission="memory:confirm"),
            ),
        )
        # Expire the 'gone' field via decay expire path.
        self.svc.run_decay(self.access, now=self.t + 1)
        version = None
        with self.svc._transaction() as db:
            version = db.execute(
                "SELECT version FROM memories WHERE id = ?", (memory.memory_id,)
            ).fetchone()[0]

        # Caller without memory:confirm sees review_required on secret.
        limited = replace(
            self.access,
            permissions=ALL - {"memory:confirm"},
        )
        result = self.svc.classify_details(
            limited,
            memory.memory_id,
            version,
            (
                Detail("live", "Live", "v1"),
                Detail("extra", "Extra", "n"),
                Detail("gone", "Gone", "old"),
                Detail("secret", "Secret", "x"),
            ),
            now=self.t + 1,
        )
        self.assertEqual(result["live"], "unchanged")
        self.assertEqual(result["extra"], "new")
        self.assertEqual(result["gone"], "unavailable")
        self.assertEqual(result["secret"], "review_required")

        conflict = self.svc.classify_details(
            self.access,
            memory.memory_id,
            version,
            (Detail("live", "Live", "changed"),),
            now=self.t + 1,
        )
        self.assertEqual(conflict, {"live": "conflict"})

    def test_append_rejects_existing_key_and_requires_manage_fields(self):
        _, memory = self.make(
            "a", "append me", details=(Detail("a", "A", "1"),)
        )
        with self.assertRaises(PermissionError):
            self.svc.append_details(
                replace(self.access, permissions=frozenset({"memory:write"})),
                memory.memory_id,
                memory.version,
                (Detail("b", "B", "2"),),
                now=self.t,
            )
        with self.assertRaises(ValueError):
            self.svc.append_details(
                self.access,
                memory.memory_id,
                memory.version,
                (Detail("a", "A", "1"),),
                now=self.t,
            )
        version = self.svc.append_details(
            self.access,
            memory.memory_id,
            memory.version,
            (Detail("b", "B", "2"),),
            now=self.t,
        )
        self.assertEqual(version, 2)
        # Wrong version → None
        self.assertIsNone(
            self.svc.append_details(
                self.access,
                memory.memory_id,
                memory.version,
                (Detail("c", "C", "3"),),
                now=self.t,
            )
        )


if __name__ == "__main__":
    unittest.main()
