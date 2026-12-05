"""Characterization: search L1 redacts summary; append stops at day 75 while search lives."""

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


class SearchLevelAndAppendWindowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.svc = MemoryService(Path(self.temp.name) / "memory.db")
        self.access = Access("u", "s", "p", ALL)
        self.t = 100 * DAY

    def test_l1_hits_omit_summary_text_but_keep_memory_id(self):
        """Weak relevance + aged retention → L1: summary is None, id still present.

        Scoring (service._search): score = 0.70*relevance + 0.15*retention + 0.15
        with levels L3≥0.65, L2≥0.50, else L1. L1 Hit.summary is forced to None.
        DESIGN historically omitted this redaction; locked here without changing service.
        """
        point = self.svc.record_point(
            self.access, "q", "a", source_key="l1sum", now=self.t
        )
        # Query tokens overlap summary but query is not a substring (avoids relevance=1.0).
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft("apple banana cherry date", "l1sum"),
            admission_score=1,
            now=self.t,
        )
        # Age ≥45d → retention 0.65; relevance("banana fig", ...) ≈ 0.354 → score ≈ 0.495 → L1
        hits = self.svc.search(
            self.access, "banana fig", now=self.t + 50 * DAY
        ).hits
        matched = [h for h in hits if h.memory_id == adm.memory_id]
        self.assertEqual(len(matched), 1)
        hit = matched[0]
        self.assertEqual(hit.level, "L1")
        self.assertIsNone(hit.summary)
        self.assertLess(hit.score, 0.50)
        # Stronger query at same age still returns summary text (L2/L3).
        strong = [
            h for h in self.svc.search(
                self.access, "apple banana cherry date", now=self.t + 50 * DAY
            ).hits
            if h.memory_id == adm.memory_id
        ]
        self.assertEqual(len(strong), 1)
        self.assertIsNotNone(strong[0].summary)
        self.assertIn(strong[0].level, ("L2", "L3"))

    def test_append_blocked_at_75_days_while_search_still_finds_summary(self):
        """append_details hard-stops at started+75d; summary search may continue until 90d."""
        point = self.svc.record_point(
            self.access, "q", "a", source_key="ap75", now=self.t
        )
        adm = self.svc.consolidate(
            self.access,
            point,
            Draft(
                "unique-append-window-summary",
                "ap75",
                details=(Detail("seed", "s", "1"),),
            ),
            admission_score=1,
            now=self.t,
        )
        at74 = self.t + 74 * DAY
        bumped = self.svc.append_details(
            self.access, adm.memory_id, adm.version,
            (Detail("late", "l", "74"),), now=at74,
        )
        self.assertEqual(bumped, adm.version + 1)
        at75 = self.t + 75 * DAY
        self.assertIsNone(
            self.svc.append_details(
                self.access, adm.memory_id, bumped,
                (Detail("too-late", "t", "75"),), now=at75,
            )
        )
        found = [
            h for h in self.svc.search(
                self.access, "unique-append-window-summary", now=at75
            ).hits
            if h.memory_id == adm.memory_id
        ]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].summary, "unique-append-window-summary")


if __name__ == "__main__":
    unittest.main()
