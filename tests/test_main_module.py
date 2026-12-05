"""Smoke: python -m layered_memory reaches cli main."""

from __future__ import annotations

import subprocess
import sys
import unittest


class MainModuleTests(unittest.TestCase):
    def test_module_help_exits_zero_or_two(self):
        # argparse may exit 0 on --help or 2 if required args missing without help.
        proc = subprocess.run(
            [sys.executable, "-m", "layered_memory", "--help"],
            capture_output=True,
            text=True,
            cwd="/workspace/layered-memory",
            env={**dict(**{k: v for k, v in __import__("os").environ.items()}),
                 "PYTHONPATH": "/workspace/layered-memory/src"},
            timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("layered-memory", proc.stdout.lower() + proc.stderr.lower())


if __name__ == "__main__":
    unittest.main()
