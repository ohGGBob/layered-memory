#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Python-API smoke for 0.4.2 opt-ins (defaults unchanged).

Mirrors examples/optin_042.sh without the CLI:
  - forget_memory(..., erase_text=True)
  - get_memory / export path by id
  - run_decay(..., project=, session=)
"""
from __future__ import annotations

import sqlite3
import tempfile
from pathlib import Path

from layered_memory import DAY, Access, Detail, Draft, MemoryService
from layered_memory.batch import export_memory


ALL = frozenset({
    "conversation:read", "conversation:write", "conversation:erase",
    "memory:write", "memory:manage_fields", "memory:confirm",
    "memory:read_pinned", "memory:forget", "memory:decay_owner",
    "memory:evidence", "memory:attest",
})


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "memory.db"
        svc = MemoryService(path)
        access = Access("u", "s", "p", ALL)
        now = 100 * DAY

        point = svc.record_point(
            access, "meal", "猪脚饭", source_key="meal-api", now=now
        )
        adm = svc.consolidate(
            access,
            point,
            Draft(
                "猪脚饭",
                "meal-api",
                details=(Detail("address", "address", "新港西路"),),
            ),
            admission_score=1,
            now=now,
        )
        assert adm.memory_id

        hit = svc.get_memory(access, adm.memory_id, now=now)
        assert hit is not None and hit.level == "ID"
        assert hit.summary == "猪脚饭"

        row = export_memory(svc, access, adm.memory_id, now=now, include_details=False)
        assert row is not None and row["summary"] == "猪脚饭"

        # Default forget leaves text; erase_text clears it.
        assert svc.forget_memory(access, adm.memory_id, now=now, erase_text=True) is True
        # Raw read only to verify on-disk scrub (not a MemoryService private API).
        db = sqlite3.connect(path)
        try:
            q, a = db.execute(
                "SELECT question, answer FROM points WHERE id=?", (point,)
            ).fetchone()
        finally:
            db.close()
        assert q in ("", None) and a in ("", None)

        # Session-scoped memory + filtered decay (excludes user scope).
        point2 = svc.record_point(
            access, "s-meal", "艇仔粥", source_key="meal-sess", now=now
        )
        adm2 = svc.consolidate(
            access,
            point2,
            Draft("艇仔粥", "meal-sess", scope="session"),
            admission_score=1,
            now=now,
        )
        actions = svc.run_decay(
            access, now=now + 200 * DAY, project="p", session="s"
        )
        assert isinstance(actions, tuple)
        assert any(a[0] == adm2.memory_id for a in actions), actions
        print("api_optin_042 OK", "decay_actions", len(actions))


if __name__ == "__main__":
    main()
