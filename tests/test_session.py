"""Deterministic session REPL coverage via mocked input (no UI snapshots)."""

from __future__ import annotations

import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

from layered_memory.cli import main


class SessionReplTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = str(Path(self.temp.name) / "memory.db")
        self.base = [
            "--db", self.db, "--owner", "u", "--session", "s", "--project", "p",
        ]
        self.now = 100 * 86400

    def seed(self):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(self.base + [
                "--now", str(self.now),
                "record",
                "--question", "meal",
                "--answer", "猪脚饭",
                "--source-key", "meal-sess",
                "--summary", "猪脚饭",
                "--field", "addr=road",
                "--field", "note=alpha",
            ])
        self.assertEqual(code, 0, err.getvalue())
        payload = json.loads(out.getvalue())
        return (
            payload["admission"]["memory_id"],
            payload["admission"]["version"],
            payload["point_id"],
        )

    def run_session(self, lines, *, now=None, expect=0):
        now = self.now if now is None else now
        # side_effect consumes lines then raises EOFError so REPL always exits.
        queue: list = list(lines) + [EOFError()]
        out, err = StringIO(), StringIO()
        with mock.patch("builtins.input", side_effect=queue):
            with redirect_stdout(out), redirect_stderr(err):
                code = main(self.base + ["--now", str(now), "session"])
        self.assertEqual(code, expect, err.getvalue() or out.getvalue())
        return out.getvalue(), err.getvalue()

    def _json_objects(self, text: str):
        """Extract top-level JSON objects printed by the REPL (brace-balanced)."""
        objs = []
        i = 0
        while i < len(text):
            if text[i] != "{":
                i += 1
                continue
            depth = 0
            start = i
            for j in range(i, len(text)):
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                    if depth == 0:
                        objs.append(json.loads(text[start : j + 1]))
                        i = j + 1
                        break
            else:
                break
        return objs

    def test_help_blank_quit_and_unknown(self):
        out, err = self.run_session(["", "help", "nosuch", "quit"])
        self.assertIn("layered-memory session", out)
        self.assertIn("session commands", out)
        self.assertIn("unknown command", err)

    def test_eof_and_keyboard_interrupt_exit_cleanly(self):
        out, err = StringIO(), StringIO()
        with mock.patch("builtins.input", side_effect=EOFError()):
            with redirect_stdout(out), redirect_stderr(err):
                code = main(self.base + ["--now", str(self.now), "session"])
        self.assertEqual(code, 0)
        self.assertIn("layered-memory session", out.getvalue())

        out2, err2 = StringIO(), StringIO()
        with mock.patch("builtins.input", side_effect=KeyboardInterrupt()):
            with redirect_stdout(out2), redirect_stderr(err2):
                code = main(self.base + ["--now", str(self.now), "session"])
        self.assertEqual(code, 0)

    def test_shlex_error_and_bad_args(self):
        out, err = self.run_session(['search "unterminated', "search", "forget"])
        self.assertIn("error:", err)
        self.assertIn("usage: search", err)
        self.assertIn("usage: forget", err)

    def test_full_happy_path_ops(self):
        mid, version, point_id = self.seed()
        # Second point for adopt
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(self.base + [
                "--now", str(self.now),
                "record", "--question", "b", "--answer", "乙",
                "--source-key", "meal-b",
            ])
        self.assertEqual(code, 0, err.getvalue())
        point_b = json.loads(out.getvalue())["point_id"]

        lines = [
            f"search 猪脚饭",
            f"catalog {mid} --version {version} --query 猪脚饭",
            "open --field note",
            f"read-fields {mid} --version {version} --field addr --query 猪脚饭",
            f"classify {mid} --version {version} --field addr=road --field phone=1",
            f"append {mid} --version {version} --field phone=1",
            # version bumped by append → use version+1 below via correct-detail after re-read
            f"confirm {mid} --version {version + 1} --field phone --fields-only",
            f"attest {mid} --version {version + 2} --evidence-key ev1 --observed-at {self.now}",
            f"adopt {mid} --version {version + 2} --point-id {point_b}",
            f"correct-detail {mid} --version {version + 2} --key note --value beta",
            f"correct-summary {mid} --version {version + 3} --summary rewritten",
            f"correct-summary {mid} --version {version + 4} --summary rewritten2 --observed-at {self.now}",
            f"audit --memory-id {mid} --point-id {point_id}",
            f"forget {mid}",
            "exit",
        ]
        text, err = self.run_session(lines)
        self.assertEqual(err, "", msg=err)
        objs = self._json_objects(text)
        # search hits
        self.assertTrue(any("hits" in o for o in objs))
        # catalog token
        self.assertTrue(any(o.get("token") for o in objs if "token" in o and "search" in o))
        # open values
        self.assertTrue(any(o.get("values", {}).get("note") == "alpha" for o in objs if "values" in o))
        # classify
        self.assertTrue(
            any(o.get("classification", {}).get("phone") == "new" for o in objs)
        )
        # append version
        self.assertTrue(any(o.get("version") == version + 1 for o in objs))
        # confirm
        self.assertTrue(any(o.get("version") == version + 2 for o in objs))
        # attest / adopt
        self.assertTrue(any(o.get("attested") is True for o in objs))
        self.assertTrue(any(o.get("adopted") is True for o in objs))
        # correct-summary warning when observed omitted
        self.assertTrue(
            any(o.get("observed_at_omitted") is True and "warning" in o for o in objs)
        )
        # forget
        self.assertTrue(any(o.get("forgotten") is True for o in objs))
        # audit raw
        self.assertTrue(any(o.get("raw_owner_audit") is True for o in objs))

    def test_catalog_miss_and_open_without_token(self):
        mid, version, _ = self.seed()
        text, err = self.run_session([
            f"catalog dead-id --version 1 --query nope",
            "open --field note",
            f"read-fields dead-id --version 1 --field note",
            "quit",
        ])
        objs = self._json_objects(text)
        self.assertTrue(any(o.get("token") is None and "search" in o for o in objs))
        self.assertIn("token defaults to last catalog", err)
        self.assertTrue(any(o.get("token") is None and "values" in o for o in objs))

    def test_argparse_systemexit_is_caught(self):
        mid, version, _ = self.seed()
        # missing required --version → SystemExit from argparse
        text, err = self.run_session([
            f"catalog {mid}",
            "quit",
        ])
        self.assertIn("bad session command arguments", err)


if __name__ == "__main__":
    unittest.main()
