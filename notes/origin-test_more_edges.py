"""Extra characterization of the original public API and of CLI/batch branches.

These tests describe the service as it is. They do not request behavior changes.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from layered_memory import Access, DAY, Detail, Draft, MemoryService
from layered_memory.batch import export_memories, export_memory, import_jsonl, iter_jsonl
from layered_memory.cli import main


ALL = frozenset({
    "conversation:read", "conversation:write", "conversation:erase",
    "memory:write", "memory:manage_fields", "memory:confirm",
    "memory:read_pinned", "memory:forget", "memory:decay_owner",
    "memory:evidence", "memory:attest",
})


class PublicEdges(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.svc = MemoryService(Path(self.temp.name) / "memory.db")
        self.access = Access("u", "s", "p", ALL)
        self.t = 100 * DAY

    def test_same_source_replays_and_a_different_payload_is_rejected(self):
        first = self.svc.record_point(
            self.access, "问", "答", source_key="same", now=self.t
        )
        again = self.svc.record_point(
            self.access, "  问  ", " 答 ", source_key=" same ", now=self.t + 1
        )
        self.assertEqual(again, first)
        with self.assertRaises(ValueError):
            self.svc.record_point(
                self.access, "问", "另一答", source_key="same", now=self.t
            )

    def test_low_score_rejects_and_repeat_consolidate_links_without_new_fields(self):
        point = self.svc.record_point(
            self.access, "q", "a", source_key="fact", now=self.t
        )
        rejected = self.svc.consolidate(
            self.access, point, Draft("摘要", "fact"), admission_score=0.69, now=self.t
        )
        self.assertEqual(rejected.status, "rejected")
        self.assertIsNone(rejected.memory_id)
        created = self.svc.consolidate(
            self.access,
            point,
            Draft("摘要", "fact", details=(Detail("note", "注", "初值"),)),
            admission_score=0.70,
            now=self.t,
        )
        self.assertEqual(created.status, "created")
        linked = self.svc.consolidate(
            self.access,
            point,
            Draft("摘要", "fact", details=(Detail("extra", "另", "不入库"),)),
            admission_score=1,
            now=self.t,
        )
        self.assertEqual(linked.status, "linked")
        self.assertEqual(linked.memory_id, created.memory_id)
        self.assertEqual(linked.version, created.version)
        self.assertEqual(linked.pending_details, ("extra",))
        catalog = self.svc.field_catalog(
            self.access, "摘要", created.memory_id, created.version, now=self.t
        )
        self.assertIsNotNone(catalog)
        _search, token = catalog
        self.assertEqual(
            self.svc.open_details(self.access, token, ["note"], now=self.t),
            {"note": "初值"},
        )
        self.assertIsNone(self.svc.open_details(self.access, token, ["extra"], now=self.t))

    def test_unchanged_summary_does_not_clear_observed(self):
        point = self.svc.record_point(self.access, "q", "a", source_key="obs", now=self.t)
        created = self.svc.consolidate(
            self.access,
            point,
            Draft("同一句", "obs", observed_at=self.t - 3),
            admission_score=1,
            now=self.t,
        )
        version = self.svc.correct_summary(
            self.access, created.memory_id, created.version, "同一句", now=self.t + 1
        )
        self.assertEqual(version, created.version)
        with self.svc._transaction() as db:
            observed = db.execute(
                "SELECT observed FROM memories WHERE id = ?", (created.memory_id,)
            ).fetchone()[0]
        self.assertEqual(observed, self.t - 3)

    def test_same_field_value_does_not_bump_version_and_empty_append_is_a_noop(self):
        point = self.svc.record_point(self.access, "q", "a", source_key="fld", now=self.t)
        created = self.svc.consolidate(
            self.access,
            point,
            Draft("字段", "fld", details=(Detail("note", "注", "alpha"),)),
            admission_score=1,
            now=self.t,
        )
        same = self.svc.correct_detail(
            self.access, created.memory_id, created.version, "note", "alpha", now=self.t
        )
        self.assertEqual(same, created.version)
        empty = self.svc.append_details(
            self.access, created.memory_id, created.version, (), now=self.t
        )
        self.assertEqual(empty, created.version)

    def test_guards_on_access_score_time_and_tickets(self):
        with self.assertRaises(ValueError):
            MemoryService(":memory:")
        with self.assertRaises(ValueError):
            Access(" u", "s", "p", ALL)
        with self.assertRaises(ValueError):
            Access("u", "s", "p", {"conversation:write"})
        with self.assertRaises(ValueError):
            self.svc.consolidate(
                self.access,
                1,
                Draft("x", "x"),
                admission_score=True,
                now=self.t,
            )
        point = self.svc.record_point(self.access, "q", "a", source_key="g", now=self.t)
        created = self.svc.consolidate(
            self.access, point, Draft("守卫", "g"), admission_score=1, now=self.t
        )
        with self.assertRaises(ValueError):
            self.svc.attest(
                self.access,
                created.memory_id,
                created.version,
                evidence_key="late",
                observed_at=self.t + 5,
                now=self.t,
            )
        other = self.svc.record_point(self.access, "q2", "a2", source_key="g2", now=self.t)
        self.assertTrue(self.svc.record_adoption(
            self.access, created.memory_id, created.version, other, now=self.t
        ))
        self.assertFalse(self.svc.record_adoption(
            self.access, created.memory_id, created.version, other, now=self.t
        ))
        self.assertFalse(self.svc.record_adoption(
            self.access, created.memory_id, created.version, 999, now=self.t
        ))
        catalog = self.svc.field_catalog(
            self.access, "守卫", created.memory_id, created.version, now=self.t
        )
        _search, token = catalog
        self.assertIsNone(self.svc.open_details(self.access, token, [], now=self.t))
        self.assertIsNone(self.svc.open_details(self.access, token, ["x" * 129], now=self.t))
        self.assertIsNone(
            self.svc.read_permanent_details(
                self.access, created.memory_id, created.version, [], now=self.t
            )
        )
        plain = Access("u", "s", None, frozenset({"memory:write", "conversation:write"}))
        loose = self.svc.record_point(plain, "q3", "a3", source_key="scope", now=self.t)
        with self.assertRaises(ValueError):
            self.svc.consolidate(
                plain, loose, Draft("x", "x", scope="project"), admission_score=1, now=self.t
            )

    def test_writer_without_summary_permission_cannot_relink_the_point(self):
        point = self.svc.record_point(self.access, "q", "a", source_key="lock", now=self.t)
        created = self.svc.consolidate(
            self.access,
            point,
            Draft("上锁", "lock", permission="memory:confirm"),
            admission_score=1,
            now=self.t,
        )
        writer = Access("u", "s", "p", frozenset({"memory:write", "conversation:write"}))
        again = self.svc.consolidate(
            writer, point, Draft("上锁", "lock"), admission_score=1, now=self.t
        )
        self.assertEqual(again.status, "rejected")
        self.assertEqual(created.status, "created")

    def test_matching_fact_links_a_different_point_and_drops_new_details(self):
        first = self.svc.record_point(
            self.access, "q", "a", source_key="group-a", now=self.t
        )
        created = self.svc.consolidate(
            self.access,
            first,
            Draft("同一事实", "group", details=(Detail("note", "注", "初值"),)),
            admission_score=1,
            now=self.t,
        )
        second = self.svc.record_point(
            self.access, "q2", "a2", source_key="group-b", now=self.t
        )
        linked = self.svc.consolidate(
            self.access,
            second,
            Draft("同一事实", "group", details=(Detail("extra", "另", "不入库"),)),
            admission_score=1,
            now=self.t,
        )
        self.assertEqual(linked.status, "linked")
        self.assertEqual(linked.memory_id, created.memory_id)
        self.assertEqual(linked.pending_details, ("extra",))
        catalog = self.svc.field_catalog(
            self.access, "同一事实", created.memory_id, created.version, now=self.t
        )
        _search, token = catalog
        self.assertEqual(
            self.svc.open_details(self.access, token, ["note"], now=self.t),
            {"note": "初值"},
        )
        self.assertIsNone(self.svc.open_details(self.access, token, ["extra"], now=self.t))

    def test_public_misses_reject_or_return_the_current_version(self):
        with self.assertRaises(ValueError):
            MemoryService("")
        with self.assertRaises(ValueError):
            self.svc.consolidate(
                self.access, 1, Draft("x", "x"), admission_score=float("nan"), now=self.t
            )
        missing = self.svc.consolidate(
            self.access, 9, Draft("x", "x"), admission_score=1, now=self.t
        )
        self.assertEqual((missing.status, missing.memory_id), ("rejected", None))
        point = self.svc.record_point(self.access, "q", "a", source_key="miss", now=self.t)
        with self.assertRaises(ValueError):
            self.svc.consolidate(
                self.access,
                point,
                Draft("坏", "miss", details=(Detail("k", "k", "1"), Detail("k", "k", "2"))),
                admission_score=1,
                now=self.t,
            )
        with self.assertRaises(ValueError):
            self.svc.consolidate(
                self.access,
                point,
                Draft("坏", "miss", details="no"),
                admission_score=1,
                now=self.t,
            )
        created = self.svc.consolidate(
            self.access, point, Draft("可见", "miss"), admission_score=1, now=self.t
        )
        with self.assertRaises(ValueError):
            self.svc.correct_summary(
                self.access,
                created.memory_id,
                created.version,
                "改写",
                observed_at=self.t + 1,
                now=self.t,
            )
        self.assertIsNone(self.svc.correct_detail(
            self.access, created.memory_id, created.version, "missing", "v", now=self.t
        ))
        self.assertIsNone(self.svc.correct_detail(
            self.access, created.memory_id, 9, "missing", "v", now=self.t
        ))
        self.assertIsNone(self.svc.classify_details(
            self.access, created.memory_id, 9, (), now=self.t
        ))
        self.assertFalse(self.svc.attest(
            self.access,
            created.memory_id,
            9,
            evidence_key="e",
            observed_at=self.t,
            now=self.t,
        ))
        pinned = self.svc.confirm_memory(
            self.access, created.memory_id, created.version, now=self.t
        )
        again = self.svc.confirm_memory(
            self.access, created.memory_id, pinned, now=self.t
        )
        self.assertEqual(again, pinned)


class BatchAndCliEdges(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "memory.db"
        self.svc = MemoryService(self.path)
        self.access = Access("u", "s", "p", ALL)
        self.t = 100 * DAY

    def test_batch_detail_shapes_placeholder_and_empty_export(self):
        rows = import_jsonl(
            self.svc,
            self.access,
            StringIO(
                "\n".join([
                    json.dumps({
                        "op": "record",
                        "question": "q",
                        "answer": "a",
                        "source_key": "shape",
                        "summary": "形状",
                        "details": [{"key": "note", "value": "v", "label": "L", "depth": 2}],
                        "now": self.t,
                    }),
                    json.dumps({
                        "op": "record",
                        "question": "q2",
                        "answer": "a2",
                        "source_key": "pairs",
                        "summary": "键值",
                        "fields": ["code=42"],
                        "now": self.t,
                    }),
                    json.dumps({
                        "op": "classify",
                        "fields": [],
                        "now": self.t,
                    }),
                ])
                + "\n"
            ),
            now=self.t,
        )
        self.assertEqual(rows[0]["admission"]["status"], "created")
        self.assertEqual(rows[1]["admission"]["status"], "created")
        self.assertEqual(rows[2]["op"], "classify")
        narrow = Access(
            "u", "s", "p",
            frozenset({"conversation:read", "memory:write"}),
        )
        exported = export_memory(
            self.svc,
            narrow,
            rows[0]["admission"]["memory_id"],
            query="形状",
            now=self.t,
        )
        self.assertEqual(exported["summary"], "形状")
        self.assertEqual(exported["fields"], {})
        parsed = list(iter_jsonl(StringIO('# comment\n\n{"op": "search"}\n')))
        self.assertEqual(parsed, [(3, {"op": "search"})])
        with self.assertRaises(ValueError):
            list(iter_jsonl(StringIO("[\n")))
        with self.assertRaises(ValueError):
            list(iter_jsonl(StringIO("1\n")))
        bad_field = import_jsonl(
            self.svc,
            self.access,
            StringIO(json.dumps({
                "op": "record",
                "question": "q",
                "answer": "a",
                "source_key": "bad-field",
                "summary": "坏字段",
                "fields": [1],
                "now": self.t,
            }) + "\n"),
            now=self.t,
        )
        self.assertIn("unsupported field item", bad_field[0]["error"])
        missing = import_jsonl(
            self.svc,
            self.access,
            StringIO(json.dumps({
                "op": "confirm",
                "memory_id": "$missing",
                "version": 1,
                "now": self.t,
            }) + "\n"),
            now=self.t,
        )
        self.assertIn("unknown placeholder", missing[0]["error"])
        with self.assertRaises(ValueError):
            export_memories(self.svc, self.access, now=self.t)

    def test_cli_multi_export_help_and_session_permission_error(self):
        base = ["--db", str(self.path), "--owner", "u", "--session", "s", "--project", "p", "--now", str(self.t)]
        for key, summary in (("one", "shared-甲"), ("two", "shared-乙")):
            out, err = StringIO(), StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = main(base + [
                    "record", "--question", key, "--answer", summary,
                    "--source-key", key, "--summary", summary,
                ])
            self.assertEqual(code, 0, err.getvalue())
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(base + ["export", "--query", "shared"])
        self.assertEqual(code, 0, err.getvalue())
        body = json.loads(out.getvalue())
        self.assertEqual(len(body["rows"]), 2)
        self.assertTrue(all(row["summary"].startswith("shared-") for row in body["rows"]))

        hidden = export_memories(self.svc, self.access, all_owner=True, now=self.t)
        self.assertEqual(len(hidden), 2)
        self.assertTrue(all(row["error"] == "not_visible_via_public_api" for row in hidden))

        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--db", str(self.path)])
        self.assertEqual(code, 2)

        out, err = StringIO(), StringIO()
        from unittest import mock
        with mock.patch("builtins.input", side_effect=["forget nowhere", EOFError()]):
            with redirect_stdout(out), redirect_stderr(err):
                code = main([
                    "--db", str(self.path), "--owner", "u", "--session", "s",
                    "--project", "p", "--now", str(self.t),
                    "--perm", "conversation:read",
                    "session",
                ])
        self.assertEqual(code, 0)
        self.assertIn("memory:forget is required", err.getvalue())

        out, err = StringIO(), StringIO()
        with mock.patch("builtins.input", side_effect=["audit"]):
            with redirect_stdout(out), redirect_stderr(err):
                code = main(base + ["session"])
        self.assertEqual(code, 2)
        self.assertIn("audit requires", err.getvalue())

    def test_bench_script_reports_a_fixed_shape(self):
        root = Path(__file__).resolve().parents[1]
        proc = subprocess.run(
            [sys.executable, str(root / "examples" / "bench_record_search_decay.py"), "8"],
            check=True,
            capture_output=True,
            text=True,
            cwd=root,
        )
        body = json.loads(proc.stdout)
        self.assertEqual(body["count"], 8)
        self.assertEqual(body["search_hits"], 8)
        self.assertEqual(body["decay_actions"], 2)
        self.assertEqual(proc.stderr, "")

    def test_unchanged_summary_warning_does_not_claim_null(self):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([
                "--db", str(self.path), "--owner", "u", "--session", "s",
                "--project", "p", "--now", str(self.t),
                "record", "--question", "q", "--answer", "a",
                "--source-key", "warn", "--summary", "same words",
            ])
        self.assertEqual(code, 0, err.getvalue())
        recorded = json.loads(out.getvalue())
        mid = recorded["admission"]["memory_id"]
        version = recorded["admission"]["version"]
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([
                "--db", str(self.path), "--owner", "u", "--session", "s",
                "--project", "p", "--now", str(self.t + 1),
                "correct-summary", mid, "--version", str(version),
                "--summary", "same words",
            ])
        self.assertEqual(code, 0, err.getvalue())
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["version"], version)
        self.assertIn("leaves observed unchanged", payload["warning"])
        self.assertNotIn("observed=NULL", payload["warning"])


if __name__ == "__main__":
    unittest.main()
