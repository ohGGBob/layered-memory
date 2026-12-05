"""CLI branch coverage for catalog/read-fields misses, audit edges, export stdout."""

from __future__ import annotations

import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from layered_memory.cli import SESSION_HELP, build_parser, main


class CliEdgeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = str(Path(self.temp.name) / "memory.db")
        self.base = [
            "--db", self.db, "--owner", "u", "--session", "s", "--project", "p",
        ]
        self.now = 100 * 86400

    def run_cli(self, args, *, expect=0, extra_prefix=None):
        prefix = list(extra_prefix or self.base) + ["--now", str(self.now)]
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(prefix + args)
        self.assertEqual(code, expect, err.getvalue() or out.getvalue())
        text = out.getvalue()
        return (json.loads(text) if text.strip() else None), err.getvalue()

    def seed(self):
        payload, _ = self.run_cli([
            "record",
            "--question", "q",
            "--answer", "a",
            "--source-key", "edge-seed",
            "--summary", "headline",
            "--field", "note=alpha",
        ])
        return payload["admission"]["memory_id"], payload["admission"]["version"], payload["point_id"]

    def test_empty_field_key_rejected(self):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(self.base + [
                "--now", str(self.now),
                "record", "--question", "q", "--answer", "a",
                "--source-key", "ek", "--summary", "s",
                "--field", "=novaluekey",
            ])
        self.assertEqual(code, 2)
        self.assertIn("field key is empty", err.getvalue())

    def test_catalog_and_read_fields_miss(self):
        payload, err = self.run_cli(
            ["catalog", "nope", "--version", "1", "--query", "x"],
            expect=1,
        )
        self.assertEqual(payload, {"token": None, "search": None})
        payload, err = self.run_cli(
            ["read-fields", "nope", "--version", "1", "--field", "note"],
            expect=1,
        )
        self.assertEqual(payload, {"token": None, "values": None})

    def test_audit_requires_target_and_misses(self):
        # Ensure DB file exists (audit opens read-only and fails if absent).
        self.seed()
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(self.base + ["--now", str(self.now), "audit"])
        self.assertEqual(code, 2)
        self.assertIn("audit requires", err.getvalue())

        payload, _ = self.run_cli(["audit", "--memory-id", "missing"], expect=1)
        self.assertEqual(payload, {"memory": None, "point": None})

        payload, _ = self.run_cli(["audit", "--point-id", "999999"], expect=1)
        self.assertIsNone(payload["point"])

    def test_audit_location_mismatch_and_other_owner(self):
        mid, version, point_id = self.seed()
        # Same owner, different session → location_match False
        other = [
            "--db", self.db, "--owner", "u", "--session", "other-sess", "--project", "p",
        ]
        payload, _ = self.run_cli(
            ["audit", "--point-id", str(point_id)],
            extra_prefix=other,
        )
        self.assertFalse(payload["point"]["point"]["location_match"])

        # Different owner → None
        foreign = [
            "--db", self.db, "--owner", "other", "--session", "s", "--project", "p",
        ]
        payload, _ = self.run_cli(
            ["audit", "--point-id", str(point_id)],
            expect=1,
            extra_prefix=foreign,
        )
        self.assertIsNone(payload["point"])

        payload, _ = self.run_cli(
            ["audit", "--memory-id", mid],
            expect=1,
            extra_prefix=foreign,
        )
        self.assertEqual(payload, {"memory": None, "point": None})

    def test_export_stdout_and_import_stop_on_error(self):
        mid, version, _ = self.seed()
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(self.base + [
                "--now", str(self.now),
                "export", "--memory-id", mid, "--summaries-only",
            ])
        self.assertEqual(code, 0, err.getvalue())
        # One JSON object printed (may be multi-line indented)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["memory_id"], mid)

        bad = Path(self.temp.name) / "bad.jsonl"
        bad.write_text('{"op":"nope"}\n{"op":"search","query":"x"}\n', encoding="utf-8")
        payload, _ = self.run_cli(["import", str(bad)], expect=1)
        self.assertGreaterEqual(payload["errors"], 1)
        # stopped early → only first row processed when stop_on_error
        self.assertEqual(payload["ok"] + payload["errors"], len(payload["results"]))

        payload, _ = self.run_cli(
            ["import", str(bad), "--continue-on-error"],
            expect=1,
        )
        self.assertGreaterEqual(len(payload["results"]), 2)

    def test_correct_summary_version_miss_returns_1(self):
        mid, version, _ = self.seed()
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(self.base + [
                "--now", str(self.now),
                "correct-summary", mid, "--version", "999",
                "--summary", "x", "--observed-at", str(self.now),
            ])
        # service returns None on version miss → exit 1
        self.assertEqual(code, 1, err.getvalue())
        payload = json.loads(out.getvalue())
        self.assertIsNone(payload["version"])



    def test_forget_erase_text_and_decay_filter_cli(self):
        now = self.now
        from layered_memory import Access, Detail, Draft, MemoryService

        svc = MemoryService(self.db)
        access = Access("u", "s", "p1", frozenset({
            "conversation:read", "conversation:write", "conversation:erase",
            "memory:write", "memory:manage_fields", "memory:confirm",
            "memory:read_pinned", "memory:forget", "memory:decay_owner",
            "memory:evidence", "memory:attest",
        }))
        point = svc.record_point(access, "q", "a", source_key="scrub", now=now)
        adm = svc.consolidate(
            access, point, Draft("scrub summary", "scrub", scope="project"),
            admission_score=1, now=now,
        )
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([
                "--db", self.db, "--owner", "u", "--session", "s", "--project", "p1",
                "--now", str(now),
                "forget", adm.memory_id, "--erase-text",
            ])
        self.assertEqual(code, 0, err.getvalue())
        payload = json.loads(out.getvalue())
        self.assertTrue(payload["forgotten"])
        self.assertTrue(payload["erase_text"])
        with svc._transaction() as db:
            row = dict(db.execute(
                "SELECT question, answer, hidden FROM points WHERE id = ?", (point,)
            ).fetchone())
        self.assertEqual(row["question"], "")
        self.assertEqual(row["answer"], "")
        self.assertEqual(row["hidden"], 1)

        # Seed another project memory; filtered decay should ignore it.
        other = Access("u", "s", "p2", access.permissions)
        point2 = svc.record_point(other, "q2", "a2", source_key="otherp", now=now)
        adm2 = svc.consolidate(
            other, point2, Draft("other project", "otherp", scope="project"),
            admission_score=1, now=now,
        )
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([
                "--db", self.db, "--owner", "u", "--session", "s", "--project", "p1",
                "--now", str(now + 90 * 86400),
                "decay", "--only-project", "p1",
            ])
        self.assertEqual(code, 0, err.getvalue())
        payload = json.loads(out.getvalue())
        ids = {a["memory_id"] for a in payload["actions"]}
        # p1 already forgotten; filter must not touch p2
        self.assertNotIn(adm2.memory_id, ids)
        with svc._transaction() as db:
            forgotten = db.execute(
                "SELECT forgotten FROM memories WHERE id = ?", (adm2.memory_id,)
            ).fetchone()[0]
        self.assertEqual(forgotten, 0)



class CliSearchAppendWindowTests(unittest.TestCase):
    """CLI JSON must not imply every hit has a summary, or that append tracks search."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = str(Path(self.temp.name) / "memory.db")
        self.base = [
            "--db", self.db, "--owner", "u", "--session", "s", "--project", "p",
        ]
        self.t = 100 * 86400

    def test_search_cli_json_can_have_null_summary_on_l1(self):
        from layered_memory import Access, DAY, Draft, MemoryService

        svc = MemoryService(self.db)
        access = Access("u", "s", "p", frozenset({
            "conversation:read", "conversation:write", "conversation:erase",
            "memory:write", "memory:manage_fields", "memory:confirm",
            "memory:read_pinned", "memory:forget", "memory:decay_owner",
            "memory:evidence", "memory:attest",
        }))
        point = svc.record_point(
            access, "q", "a", source_key="cli-l1", now=self.t
        )
        adm = svc.consolidate(
            access,
            point,
            Draft("apple banana cherry date", "cli-l1"),
            admission_score=1,
            now=self.t,
        )
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(self.base + [
                "--now", str(self.t + 50 * DAY),
                "search", "banana fig",
            ])
        self.assertEqual(code, 0, err.getvalue())
        payload = json.loads(out.getvalue())
        matched = [h for h in payload["hits"] if h["memory_id"] == adm.memory_id]
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["level"], "L1")
        self.assertIsNone(matched[0]["summary"])
        self.assertIn("score", matched[0])

    def test_append_cli_returns_null_version_at_day_75(self):
        from layered_memory import Access, DAY, Detail, Draft, MemoryService

        svc = MemoryService(self.db)
        access = Access("u", "s", "p", frozenset({
            "conversation:read", "conversation:write", "conversation:erase",
            "memory:write", "memory:manage_fields", "memory:confirm",
            "memory:read_pinned", "memory:forget", "memory:decay_owner",
            "memory:evidence", "memory:attest",
        }))
        point = svc.record_point(
            access, "q", "a", source_key="cli-ap75", now=self.t
        )
        adm = svc.consolidate(
            access,
            point,
            Draft(
                "cli-append-window",
                "cli-ap75",
                details=(Detail("seed", "s", "1"),),
            ),
            admission_score=1,
            now=self.t,
        )
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(self.base + [
                "--now", str(self.t + 75 * DAY),
                "--perm", "memory:write", "--perm", "memory:manage_fields",
                "--perm", "conversation:read", "--perm", "conversation:write",
                "append", adm.memory_id, "--version", str(adm.version),
                "--field", "late=75",
            ])
        # cmd_append returns 0 if version is not None else 1
        self.assertEqual(code, 1, err.getvalue() or out.getvalue())
        payload = json.loads(out.getvalue())
        self.assertIsNone(payload["version"])


    def test_operator_footgun_help_locked(self):
        """Top-level CLI help + session help keep operator notes visible."""
        # argparse wraps long help; collapse whitespace for substring checks.
        help_text = " ".join(build_parser().format_help().split())
        for needle in (
            "does NOT erase",
            "--erase-text",
            "Expired or missing fields yield",
            "ALL projects/sessions",
            "--only-project",
            "evicted on lookup",
            "requires holding the summary permission when one is set",
            "preserves existing observed",
            "not_visible_via_public_api",
            "get_memory by-id",
            "summary to null",
            "started+75d",
            # Top-level epilog (closing polish)
            "docs/PRINCIPLES.md",
            "Tickets are process-local",
            "retention from started",
            "correct_summary, correct_detail, forget",
        ):
            self.assertIn(needle, help_text, needle)
        for needle in (
            "default leaves text",
            "--erase-text",
            "requires summary permission when set",
            "omit observed_at => preserves observed",
            "expired fields are rejected",
            "summary may be null",
            "fails at started+75d",
        ):
            self.assertIn(needle, SESSION_HELP, needle)


if __name__ == "__main__":
    unittest.main()
