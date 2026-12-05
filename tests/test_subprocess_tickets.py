"""True cross-process ticket characterization tests."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"


class SubprocessTicketTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = str(Path(self.temp.name) / "memory.db")
        self.now = 100 * 86400

    def _run(self, code: str) -> subprocess.CompletedProcess:
        env_pythonpath = str(SRC)
        script = textwrap.dedent(code)
        return subprocess.run(
            [sys.executable, "-c", script],
            capture_output=True,
            text=True,
            cwd=str(ROOT),
            env={
                **dict(**{k: v for k, v in __import__("os").environ.items()}),
                "PYTHONPATH": env_pythonpath,
            },
            check=False,
        )

    def test_ticket_from_one_process_cannot_be_opened_in_another(self):
        issuer = self._run(
            f"""
            import json
            from pathlib import Path
            from layered_memory import Access, DAY, Detail, Draft, MemoryService
            db = {self.db!r}
            now = {self.now}
            svc = MemoryService(db)
            access = Access("u", "s", "p", frozenset({{
                "conversation:read", "conversation:write",
                "memory:write", "memory:read_pinned", "memory:manage_fields",
            }}))
            point = svc.record_point(access, "q", "a", source_key="k", now=now)
            adm = svc.consolidate(
                access, point,
                Draft("meal", "k", details=(Detail("addr", "地址", "road"),)),
                admission_score=1, now=now,
            )
            search, token = svc.field_catalog(
                access, "meal", adm.memory_id, adm.version, now=now
            )
            # Prove the issuer process can open it.
            values = svc.open_details(access, token, ["addr"], now=now)
            assert values == {{"addr": "road"}}, values
            print(json.dumps({{
                "token": token,
                "memory_id": adm.memory_id,
                "version": adm.version,
            }}))
            """
        )
        self.assertEqual(issuer.returncode, 0, issuer.stderr)
        meta = json.loads(issuer.stdout.strip().splitlines()[-1])
        token = meta["token"]

        redeemer = self._run(
            f"""
            import json
            from layered_memory import Access, MemoryService
            db = {self.db!r}
            now = {self.now}
            token = {token!r}
            svc = MemoryService(db)
            access = Access("u", "s", "p", frozenset({{
                "conversation:read", "conversation:write",
                "memory:write", "memory:read_pinned", "memory:manage_fields",
            }}))
            values = svc.open_details(access, token, ["addr"], now=now)
            print(json.dumps({{"values": values, "tickets": list(svc._tickets)}}))
            """
        )
        self.assertEqual(redeemer.returncode, 0, redeemer.stderr)
        payload = json.loads(redeemer.stdout.strip().splitlines()[-1])
        self.assertIsNone(payload["values"])
        self.assertEqual(payload["tickets"], [])

    def test_cli_catalog_token_fails_open_details_in_fresh_cli_process(self):
        """End-to-end: layered-memory catalog | layered-memory open-details."""
        env = {
            **dict(**{k: v for k, v in __import__("os").environ.items()}),
            "PYTHONPATH": str(SRC),
        }
        cli = [sys.executable, "-m", "layered_memory"]
        base = [
            "--db", self.db, "--owner", "u", "--session", "s", "--project", "p",
            "--now", str(self.now),
        ]
        record = subprocess.run(
            cli + base + [
                "record", "--question", "q", "--answer", "a",
                "--source-key", "cli-k", "--summary", "meal",
                "--field", "addr=road",
            ],
            capture_output=True, text=True, cwd=str(ROOT), env=env, check=False,
        )
        self.assertEqual(record.returncode, 0, record.stderr)
        adm = json.loads(record.stdout)["admission"]
        catalog = subprocess.run(
            cli + base + [
                "catalog", adm["memory_id"],
                "--version", str(adm["version"]),
                "--query", "meal",
            ],
            capture_output=True, text=True, cwd=str(ROOT), env=env, check=False,
        )
        self.assertEqual(catalog.returncode, 0, catalog.stderr)
        token = json.loads(catalog.stdout)["token"]
        opened = subprocess.run(
            cli + base + ["open-details", f"--token={token}", "--field", "addr"],
            capture_output=True, text=True, cwd=str(ROOT), env=env, check=False,
        )
        self.assertEqual(opened.returncode, 1, opened.stdout + opened.stderr)
        self.assertIsNone(json.loads(opened.stdout)["values"])
