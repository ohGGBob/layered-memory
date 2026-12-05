"""Additional regression tests for permissions, tickets, decay, evidence, and concurrency.

These tests characterize the current schema-v4 semantics. Surprising but
existing behavior is asserted explicitly so a later semantic change must be
deliberate.
"""

from __future__ import annotations

import sqlite3
import tempfile
import threading
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

from layered_memory import Access, DAY, Detail, Draft, MemoryService


ALL_PERMS = frozenset({
    "conversation:read",
    "conversation:write",
    "conversation:erase",
    "memory:write",
    "memory:manage_fields",
    "memory:confirm",
    "memory:read_pinned",
    "memory:forget",
    "memory:decay_owner",
    "memory:evidence",
    "memory:attest",
})


class ServiceTestCase(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.svc = MemoryService(Path(self.temp.name) / "memory.db")
        self.access = Access("u", "s", "p", ALL_PERMS)
        self.t = 100 * DAY

    def make(self, key, summary, *, access=None, at=None, **kwargs):
        access = self.access if access is None else access
        at = self.t if at is None else at
        point = self.svc.record_point(
            access, key, summary, source_key=key, now=at
        )
        result = self.svc.consolidate(
            access, point, Draft(summary, key, **kwargs),
            admission_score=1, now=at,
        )
        self.assertEqual(result.status, "created", result)
        return point, result

    def memory_row(self, memory_id):
        with self.svc._transaction() as db:
            row = db.execute(
                "SELECT * FROM memories WHERE id = ?", (memory_id,)
            ).fetchone()
            return None if row is None else dict(row)

    def point_row(self, point_id):
        with self.svc._transaction() as db:
            row = db.execute(
                "SELECT * FROM points WHERE id = ?", (point_id,)
            ).fetchone()
            return None if row is None else dict(row)


class PermissionTests(ServiceTestCase):
    def test_cannot_assign_unheld_summary_or_field_permission(self):
        with self.assertRaises(PermissionError):
            self.make("s1", "secret summary", permission="secret:area")
        with self.assertRaises(PermissionError):
            self.make(
                "s2",
                "secret field",
                details=(Detail("x", "X", "y", permission="secret:area"),),
            )

    def test_search_does_not_need_a_read_permission(self):
        _, plain = self.make("plain", "plain banana fact")
        _, locked = self.make(
            "locked", "locked kiwi fact", permission="memory:write"
        )
        bare = replace(self.access, permissions=frozenset())
        self.assertEqual(
            [h.memory_id for h in self.svc.search(bare, "banana", now=self.t).hits],
            [plain.memory_id],
        )
        self.assertEqual(self.svc.search(bare, "kiwi", now=self.t).hits, ())
        self.assertEqual(
            [h.memory_id for h in self.svc.search(self.access, "kiwi", now=self.t).hits],
            [locked.memory_id],
        )
        self.assertEqual(self.svc.search(bare, "banana", now=self.t).point_ids, ())

    def test_field_catalog_requires_read_pinned(self):
        _, memory = self.make(
            "meal", "noodle shop", details=(Detail("addr", "地址", "road"),)
        )
        blocked = replace(
            self.access, permissions=ALL_PERMS - {"memory:read_pinned"}
        )
        with self.assertRaises(PermissionError):
            self.svc.field_catalog(
                blocked, "noodle", memory.memory_id, memory.version, now=self.t
            )

    def test_open_details_is_location_bound_and_does_not_need_read_pinned(self):
        _, memory = self.make(
            "meal", "noodle shop", details=(Detail("addr", "地址", "road"),)
        )
        _, token = self.svc.field_catalog(
            self.access, "noodle", memory.memory_id, memory.version, now=self.t
        )
        # Ticket is a capability: read_pinned is not re-checked at open time.
        no_pin = replace(
            self.access, permissions=ALL_PERMS - {"memory:read_pinned"}
        )
        self.assertEqual(
            self.svc.open_details(no_pin, token, ["addr"], now=self.t),
            {"addr": "road"},
        )
        other_session = replace(self.access, session="other-session")
        self.assertIsNone(
            self.svc.open_details(other_session, token, ["addr"], now=self.t)
        )
        other_owner = replace(self.access, owner="someone-else")
        self.assertIsNone(
            self.svc.open_details(other_owner, token, ["addr"], now=self.t)
        )

    def test_attest_requires_both_evidence_and_attest(self):
        _, memory = self.make("ev", "needs evidence")
        for missing in ({"memory:evidence"}, {"memory:attest"}):
            limited = replace(self.access, permissions=frozenset(missing))
            with self.assertRaises(PermissionError):
                self.svc.attest(
                    limited,
                    memory.memory_id,
                    memory.version,
                    evidence_key="e",
                    observed_at=self.t,
                    now=self.t,
                )
        self.assertTrue(
            self.svc.attest(
                self.access,
                memory.memory_id,
                memory.version,
                evidence_key="e",
                observed_at=self.t,
                now=self.t,
            )
        )

    def test_confirm_and_forget_are_denied_without_their_permissions(self):
        _, memory = self.make("c", "confirm me")
        no_confirm = replace(
            self.access, permissions=ALL_PERMS - {"memory:confirm"}
        )
        with self.assertRaises(PermissionError):
            self.svc.confirm_memory(
                no_confirm, memory.memory_id, memory.version, now=self.t
            )
        no_forget = replace(
            self.access, permissions=ALL_PERMS - {"memory:forget"}
        )
        with self.assertRaises(PermissionError):
            self.svc.forget_memory(no_forget, memory.memory_id, now=self.t)

    def test_cross_owner_cannot_search_forget_or_read_points(self):
        point, memory = self.make("own", "owner only fact")
        other = Access("other", "s", "p", ALL_PERMS)
        self.assertEqual(
            self.svc.search(other, "owner only", now=self.t).hits, ()
        )
        self.assertFalse(
            self.svc.forget_memory(other, memory.memory_id, now=self.t)
        )
        self.assertIsNone(self.svc.read_point(other, point, now=self.t))
        self.assertTrue(
            self.svc.forget_memory(self.access, memory.memory_id, now=self.t)
        )

    def test_correct_summary_requires_the_summary_permission(self):
        _, memory = self.make(
            "gated", "secret headline", permission="memory:confirm"
        )
        writer = replace(
            self.access,
            permissions=frozenset({"memory:write"}),
        )
        # Writers who cannot see a gated summary also cannot rewrite it.
        self.assertEqual(
            self.svc.search(writer, "secret headline", now=self.t).hits, ()
        )
        self.assertIsNone(
            self.svc.correct_summary(
                writer, memory.memory_id, memory.version, "rewritten headline",
                now=self.t,
            )
        )
        self.assertEqual(
            self.memory_row(memory.memory_id)["summary"], "secret headline"
        )
        # Holding the summary permission allows the rewrite.
        holder = replace(
            self.access,
            permissions=frozenset({"memory:write", "memory:confirm"}),
        )
        version = self.svc.correct_summary(
            holder, memory.memory_id, memory.version, "rewritten headline",
            now=self.t,
        )
        self.assertEqual(version, 2)
        self.assertEqual(
            self.memory_row(memory.memory_id)["summary"], "rewritten headline"
        )

    def test_attest_requires_the_summary_permission(self):
        _, memory = self.make(
            "gated-attest", "locked evidence target", permission="memory:confirm"
        )
        attester = replace(
            self.access,
            permissions=frozenset({"memory:evidence", "memory:attest"}),
        )
        self.assertFalse(
            self.svc.attest(
                attester,
                memory.memory_id,
                memory.version,
                evidence_key="ev-locked",
                observed_at=self.t,
                now=self.t,
            )
        )
        holder = replace(
            self.access,
            permissions=frozenset({
                "memory:evidence", "memory:attest", "memory:confirm",
            }),
        )
        self.assertTrue(
            self.svc.attest(
                holder,
                memory.memory_id,
                memory.version,
                evidence_key="ev-locked",
                observed_at=self.t,
                now=self.t,
            )
        )

    def test_decay_runs_across_all_projects_of_the_owner(self):
        owner = "decay-owner"
        first = Access(owner, "s", "p1", ALL_PERMS)
        second = Access(owner, "s", "p2", ALL_PERMS)
        _, a = self.make("p1k", "project one unique", access=first)
        _, b = self.make("p2k", "project two unique", access=second)
        actions = self.svc.run_decay(first, now=self.t + 90 * DAY)
        affected = {item[0] for item in actions}
        self.assertIn(a.memory_id, affected)
        self.assertIn(b.memory_id, affected)
        self.assertEqual(self.memory_row(a.memory_id)["forgotten"], 1)
        self.assertEqual(self.memory_row(b.memory_id)["forgotten"], 1)


class TicketTests(ServiceTestCase):
    def test_ticket_expires_on_monotonic_clock_not_business_now(self):
        _, memory = self.make(
            "ticket", "ticket meal", details=(Detail("addr", "地址", "road"),)
        )
        with mock.patch(
            "layered_memory.service.time.monotonic", return_value=1_000.0
        ):
            _, token = self.svc.field_catalog(
                self.access, "ticket meal", memory.memory_id, memory.version,
                now=self.t,
            )
            self.assertEqual(
                self.svc.open_details(self.access, token, ["addr"], now=self.t),
                {"addr": "road"},
            )
        # Business time may jump; expiry is still wall-clock monotonic.
        later_business = self.t + 10 * DAY
        with mock.patch(
            "layered_memory.service.time.monotonic", return_value=1_000.0 + 4.9
        ):
            self.assertEqual(
                self.svc.open_details(
                    self.access, token, ["addr"], now=later_business
                ),
                {"addr": "road"},
            )
        with mock.patch(
            "layered_memory.service.time.monotonic", return_value=1_000.0 + 5.01
        ):
            self.assertIsNone(
                self.svc.open_details(self.access, token, ["addr"], now=self.t)
            )
        # Expired tickets are dropped from the process map on lookup.
        self.assertNotIn(token, self.svc._tickets)

    def test_ticket_rejects_unknown_keys_and_is_void_after_confirm(self):
        _, memory = self.make(
            "meal",
            "noodle shop",
            details=(Detail("addr", "地址", "road"),),
        )
        _, token = self.svc.field_catalog(
            self.access, "noodle", memory.memory_id, memory.version, now=self.t
        )
        self.assertIsNone(
            self.svc.open_details(self.access, token, ["missing"], now=self.t)
        )
        version = self.svc.confirm_memory(
            self.access,
            memory.memory_id,
            memory.version,
            include_summary=False,
            field_keys=("addr",),
            now=self.t,
        )
        self.assertIsNone(
            self.svc.open_details(self.access, token, ["addr"], now=self.t)
        )
        self.assertEqual(
            self.svc.read_permanent_details(
                self.access, memory.memory_id, version, ["addr"], now=self.t
            ),
            {"addr": "road"},
        )

    def test_ticket_cannot_read_permanent_fields_and_permanent_path_rejects_others(self):
        _, memory = self.make(
            "pair",
            "two fields",
            details=(
                Detail("temp", "Temp", "tval"),
                Detail("keep", "Keep", "kval"),
            ),
        )
        version = self.svc.confirm_memory(
            self.access,
            memory.memory_id,
            memory.version,
            include_summary=False,
            field_keys=("keep",),
            now=self.t,
        )
        catalog = self.svc.field_catalog(
            self.access, "two fields", memory.memory_id, version, now=self.t
        )
        self.assertIsNotNone(catalog)
        _, token = catalog
        self.assertIsNone(
            self.svc.open_details(self.access, token, ["keep"], now=self.t)
        )
        self.assertEqual(
            self.svc.open_details(self.access, token, ["temp"], now=self.t),
            {"temp": "tval"},
        )
        self.assertIsNone(
            self.svc.read_permanent_details(
                self.access, memory.memory_id, version, ["temp"], now=self.t
            )
        )


class DecayAndValidityTests(ServiceTestCase):
    def test_decay_stages_delete_nonpermanent_fields_then_forget(self):
        owner = Access("stage-user", "s", "p", ALL_PERMS)
        _, memory = self.make(
            "st",
            "stage demo",
            access=owner,
            details=(
                Detail("d", "D", "vd", depth=4),
                Detail("c", "C", "vc", depth=3),
                Detail("b", "B", "vb", depth=2),
                Detail("a", "A", "va", depth=1),
            ),
        )
        mid = memory.memory_id
        expected = {
            30: [(mid, "delete", "field", "d")],
            45: [(mid, "delete", "field", "c")],
            60: [(mid, "partial", "field", "b")],
            75: [(mid, "details", "field", "a")],
            90: [
                (mid, "external", "summary", None),
                (mid, "forget", "memory", None),
            ],
        }
        for day, actions in expected.items():
            got = [
                item
                for item in self.svc.run_decay(owner, now=self.t + day * DAY)
                if item[0] == mid
            ]
            self.assertEqual(got, actions, f"stage {day}")
        self.assertEqual(self.memory_row(mid)["forgotten"], 1)
        self.assertEqual(self.svc.run_decay(owner, now=self.t + 90 * DAY), ())

    def test_future_valid_from_after_retention_is_never_searchable(self):
        _, far = self.make(
            "far",
            "far window fact",
            valid_from=self.t + 100 * DAY,
            valid_to=self.t + 200 * DAY,
        )
        _, near = self.make(
            "near",
            "near window fact",
            valid_from=self.t + 10 * DAY,
            valid_to=self.t + 200 * DAY,
        )
        self.assertEqual(
            self.svc.search(self.access, "window fact", now=self.t).hits, ()
        )
        near_hits = [
            h.memory_id
            for h in self.svc.search(
                self.access, "window fact", now=self.t + 10 * DAY
            ).hits
        ]
        self.assertEqual(near_hits, [near.memory_id])
        # Far never becomes visible: valid_from is past the 90-day summary life.
        self.assertEqual(
            self.svc.search(
                self.access, "window fact", now=self.t + 100 * DAY
            ).hits,
            (),
        )
        self.assertIsNone(
            self.svc.confirm_memory(
                self.access, far.memory_id, far.version, now=self.t
            )
        )
        self.assertIsNone(
            self.svc.confirm_memory(
                self.access, far.memory_id, far.version,
                now=self.t + 100 * DAY,
            )
        )
        self.assertEqual(self.memory_row(far.memory_id)["forgotten"], 0)

        confirmed = self.svc.confirm_memory(
            self.access, near.memory_id, near.version, now=self.t + 10 * DAY
        )
        self.assertIsNotNone(confirmed)
        self.assertEqual(
            [
                h.memory_id
                for h in self.svc.search(
                    self.access, "near window", now=self.t + 100 * DAY
                ).hits
            ],
            [near.memory_id],
        )

    def test_decay_forgets_future_valid_memory_at_ninety_days(self):
        _, memory = self.make(
            "pending",
            "later fact",
            valid_from=self.t + 100 * DAY,
            valid_to=self.t + 200 * DAY,
        )
        actions = [
            item
            for item in self.svc.run_decay(self.access, now=self.t + 90 * DAY)
            if item[0] == memory.memory_id
        ]
        self.assertEqual(
            actions,
            [
                (memory.memory_id, "external", "summary", None),
                (memory.memory_id, "forget", "memory", None),
            ],
        )
        self.assertEqual(self.memory_row(memory.memory_id)["forgotten"], 1)

    def test_confirming_an_expired_field_is_rejected(self):
        _, memory = self.make(
            "exp",
            "has temp note",
            details=(Detail("note", "Note", "temp", expires_at=self.t + 1),),
        )
        # At expires_at the field is no longer live; confirm must no-op.
        version = self.svc.confirm_memory(
            self.access,
            memory.memory_id,
            memory.version,
            include_summary=False,
            field_keys=("note",),
            now=self.t + 1,
        )
        self.assertIsNone(version)
        with self.svc._transaction() as db:
            row = dict(
                db.execute(
                    "SELECT permanent, deleted, value, expires FROM fields "
                    "WHERE memory_id = ? AND key = 'note'",
                    (memory.memory_id,),
                ).fetchone()
            )
        self.assertEqual(row["permanent"], 0)
        self.assertIsNone(row["deleted"])
        self.assertEqual(self.memory_row(memory.memory_id)["version"], memory.version)
        # Still-live field can be confirmed just before expiry.
        live = self.svc.confirm_memory(
            self.access,
            memory.memory_id,
            memory.version,
            include_summary=False,
            field_keys=("note",),
            now=self.t,
        )
        self.assertEqual(live, memory.version + 1)

    def test_explicit_expiry_clears_a_confirmed_summary(self):
        _, memory = self.make(
            "exp-sum",
            "temporary headline",
            expires_at=self.t + 5,
        )
        version = self.svc.confirm_memory(
            self.access, memory.memory_id, memory.version, now=self.t
        )
        self.assertIsNotNone(version)
        actions = self.svc.run_decay(self.access, now=self.t + 5)
        self.assertIn((memory.memory_id, "expire", "summary", None), actions)
        self.assertEqual(
            self.svc.search(
                self.access, "temporary headline", now=self.t + 5
            ).hits,
            (),
        )
        self.assertIsNone(self.memory_row(memory.memory_id)["summary"])
        self.assertEqual(self.memory_row(memory.memory_id)["forgotten"], 0)
        self.assertEqual(self.memory_row(memory.memory_id)["permanent"], 1)


class ForgetAdoptionAndIdentityTests(ServiceTestCase):
    def test_forget_hides_and_tombstones_points_but_leaves_text(self):
        point, memory = self.make("keeptext", "alpha summary")
        self.assertTrue(
            self.svc.forget_memory(self.access, memory.memory_id, now=self.t)
        )
        row = self.point_row(point)
        self.assertEqual(row["hidden"], 1)
        self.assertEqual(row["question"], "keeptext")
        self.assertEqual(row["answer"], "alpha summary")
        self.assertIsNone(self.svc.read_point(self.access, point, now=self.t))
        self.assertNotIn(
            point, self.svc.search(self.access, "keeptext", now=self.t).point_ids
        )
        with self.assertRaises(ValueError):
            self.svc.record_point(
                self.access, "keeptext", "alpha summary",
                source_key="keeptext", now=self.t,
            )
        self.assertTrue(
            self.svc.erase_point_text(self.access, point, now=self.t)
        )
        erased = self.point_row(point)
        self.assertEqual(erased["question"], "")
        self.assertEqual(erased["answer"], "")

    def test_forget_erase_text_option_scrubs_point_text(self):
        point, memory = self.make("scrubme", "beta summary")
        # erase_text requires conversation:erase
        limited = replace(
            self.access,
            permissions=frozenset({"memory:forget"}),
        )
        with self.assertRaises(PermissionError):
            self.svc.forget_memory(
                limited, memory.memory_id, now=self.t, erase_text=True
            )
        self.assertTrue(
            self.svc.forget_memory(
                self.access, memory.memory_id, now=self.t, erase_text=True
            )
        )
        row = self.point_row(point)
        self.assertEqual(row["hidden"], 1)
        self.assertEqual(row["question"], "")
        self.assertEqual(row["answer"], "")
        self.assertEqual(self.memory_row(memory.memory_id)["forgotten"], 1)

    def test_get_memory_by_id_returns_summary_live_hit(self):
        _, memory = self.make("byid", "lookup by identifier")
        hit = self.svc.get_memory(self.access, memory.memory_id, now=self.t)
        self.assertIsNotNone(hit)
        self.assertEqual(hit.memory_id, memory.memory_id)
        self.assertEqual(hit.summary, "lookup by identifier")
        self.assertEqual(hit.level, "ID")
        gated = self.make(
            "gated-id", "secret by id", permission="memory:confirm"
        )[1]
        writer = replace(self.access, permissions=frozenset({"memory:write"}))
        self.assertIsNone(self.svc.get_memory(writer, gated.memory_id, now=self.t))
        self.assertIsNone(self.svc.get_memory(self.access, "missing", now=self.t))

    def test_decay_optional_project_session_filter(self):
        owner = "decay-filter-owner"
        a = Access(owner, "s1", "p1", ALL_PERMS)
        b = Access(owner, "s2", "p2", ALL_PERMS)
        u = Access(owner, "s1", "p1", ALL_PERMS)
        _, mem_a = self.make(
            "fa", "project one scoped", access=a, scope="project",
        )
        _, mem_b = self.make(
            "fb", "project two scoped", access=b, scope="project",
        )
        _, mem_user = self.make(
            "fu", "user scoped fact", access=u, scope="user",
        )
        # Opt-in project filter skips other projects and user scope.
        actions = self.svc.run_decay(
            a, now=self.t + 90 * DAY, project="p1"
        )
        affected = {item[0] for item in actions}
        self.assertIn(mem_a.memory_id, affected)
        self.assertNotIn(mem_b.memory_id, affected)
        self.assertNotIn(mem_user.memory_id, affected)
        self.assertEqual(self.memory_row(mem_a.memory_id)["forgotten"], 1)
        self.assertEqual(self.memory_row(mem_b.memory_id)["forgotten"], 0)
        self.assertEqual(self.memory_row(mem_user.memory_id)["forgotten"], 0)
        with self.assertRaises(ValueError):
            self.svc.run_decay(a, now=self.t + 90 * DAY, session="s1")

        # Session filter: only that session-scoped group.
        s_access = Access(owner, "sess-a", "p3", ALL_PERMS)
        _, mem_sess = self.make(
            "fs", "session scoped", access=s_access, scope="session",
        )
        _, mem_proj = self.make(
            "fp3", "project three", access=Access(owner, "x", "p3", ALL_PERMS),
            scope="project",
        )
        actions = self.svc.run_decay(
            s_access, now=self.t + 90 * DAY, project="p3", session="sess-a"
        )
        affected = {item[0] for item in actions}
        self.assertIn(mem_sess.memory_id, affected)
        self.assertNotIn(mem_proj.memory_id, affected)

    def test_forgotten_memory_id_is_not_reissued(self):
        _, memory = self.make("gone", "to be forgotten")
        mid = memory.memory_id
        self.svc.forget_memory(self.access, mid, now=self.t)
        _, other = self.make("next", "a later memory")
        self.assertNotEqual(other.memory_id, mid)
        self.assertEqual(self.memory_row(mid)["forgotten"], 1)

    def test_same_source_key_is_allowed_for_different_owners(self):
        first = self.svc.record_point(
            self.access, "same", "A", source_key="shared", now=self.t
        )
        other = Access("other", "s", "p", ALL_PERMS)
        second = self.svc.record_point(
            other, "same", "A", source_key="shared", now=self.t
        )
        self.assertNotEqual(first, second)
        self.assertEqual(
            self.svc.read_point(self.access, first, now=self.t), ("same", "A")
        )
        self.assertEqual(
            self.svc.read_point(other, second, now=self.t), ("same", "A")
        )
        self.assertIsNone(self.svc.read_point(other, first, now=self.t))

    def test_append_details_cannot_reuse_a_deleted_key(self):
        _, memory = self.make(
            "fld",
            "fields cap",
            details=(Detail("k", "K", "v", expires_at=self.t + 1),),
        )
        actions = self.svc.run_decay(self.access, now=self.t + 1)
        self.assertIn((memory.memory_id, "expire", "field", "k"), actions)
        version = self.memory_row(memory.memory_id)["version"]
        with self.assertRaises(ValueError):
            self.svc.append_details(
                self.access,
                memory.memory_id,
                version,
                (Detail("k", "K", "v2"),),
                now=self.t + 1,
            )


class EvidenceTests(ServiceTestCase):
    def test_evidence_survives_field_edit_and_confirm_but_not_summary_correction(self):
        _, old = self.make(
            "old", "state pending", canonical_key="st.key"
        )
        self.svc.confirm_memory(
            self.access, old.memory_id, old.version, now=self.t
        )
        _, new = self.make(
            "new",
            "state done",
            canonical_key="st.key",
            details=(Detail("note", "N", "x"),),
        )
        self.assertEqual(
            self.svc.search(self.access, "state", now=self.t).hits[0].memory_id,
            old.memory_id,
        )
        self.assertTrue(
            self.svc.attest(
                self.access,
                new.memory_id,
                new.version,
                evidence_key="tracker-1",
                observed_at=self.t,
                now=self.t,
            )
        )
        self.assertEqual(
            self.svc.search(self.access, "state", now=self.t).hits[0].memory_id,
            new.memory_id,
        )
        edited = self.svc.correct_detail(
            self.access, new.memory_id, new.version, "note", "y", now=self.t
        )
        self.assertEqual(
            self.svc.search(self.access, "state", now=self.t).hits[0].memory_id,
            new.memory_id,
        )
        # Pinning a field bumps version/revision but not summary_revision,
        # so the attestation must still outrank the older confirmed fact.
        # (Confirming the *summary* would also win via confirmed_seq, which
        # would hide whether evidence itself survived.)
        pinned = self.svc.confirm_memory(
            self.access,
            new.memory_id,
            edited,
            include_summary=False,
            field_keys=("note",),
            now=self.t,
        )
        self.assertEqual(
            self.svc.search(self.access, "state", now=self.t).hits[0].memory_id,
            new.memory_id,
        )
        self.svc.correct_summary(
            self.access,
            new.memory_id,
            pinned,
            "state done typo-fixed",
            now=self.t + 1,
        )
        # Old attestation is bound to the previous summary_revision.
        self.assertEqual(
            self.svc.search(self.access, "state", now=self.t + 1).hits[0].memory_id,
            old.memory_id,
        )

    def test_correct_summary_without_observed_at_preserves_existing_observed(self):
        _, memory = self.make(
            "obs",
            "old wording",
            observed_at=self.t - 10 * DAY,
        )
        self.assertEqual(
            self.memory_row(memory.memory_id)["observed"], self.t - 10 * DAY
        )
        version = self.svc.correct_summary(
            self.access, memory.memory_id, memory.version, "new wording",
            now=self.t + 1,
        )
        self.assertEqual(version, memory.version + 1)
        self.assertEqual(
            self.memory_row(memory.memory_id)["observed"], self.t - 10 * DAY
        )
        self.assertEqual(
            self.memory_row(memory.memory_id)["summary"], "new wording"
        )
        # Explicit observed_at still replaces the stored observation.
        version = self.svc.correct_summary(
            self.access, memory.memory_id, version, "newer wording",
            observed_at=self.t, now=self.t + 1,
        )
        self.assertEqual(version, memory.version + 2)
        self.assertEqual(self.memory_row(memory.memory_id)["observed"], self.t)


class ConstraintAndConcurrencyTests(ServiceTestCase):
    def test_session_constraint_wins_over_user_constraint(self):
        _, user = self.make(
            "cu",
            "use chinese",
            kind="constraint",
            canonical_key="lang",
            scope="user",
        )
        self.svc.confirm_memory(
            self.access, user.memory_id, user.version, now=self.t
        )
        _, session = self.make(
            "cs",
            "use english",
            kind="constraint",
            canonical_key="lang",
            scope="session",
        )
        self.svc.confirm_memory(
            self.access, session.memory_id, session.version, now=self.t
        )
        constraints = self.svc.search(self.access, "unused", now=self.t).constraints
        lang = [h for h in constraints if h.memory_id in {user.memory_id, session.memory_id}]
        self.assertEqual([h.memory_id for h in lang], [session.memory_id])
        self.assertEqual(lang[0].summary, "use english")

    def test_concurrent_point_writers_get_unique_ids(self):
        ids = []
        errors = []
        lock = threading.Lock()

        def write(index):
            try:
                point_id = self.svc.record_point(
                    self.access,
                    f"q{index}",
                    f"a{index}",
                    source_key=f"conc-{index}",
                    now=self.t,
                )
                with lock:
                    ids.append(point_id)
            except Exception as exc:  # pragma: no cover - failure is asserted empty
                with lock:
                    errors.append(repr(exc))

        threads = [
            threading.Thread(target=write, args=(i,)) for i in range(25)
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(ids), 25)
        self.assertEqual(len(set(ids)), 25)

    def test_concurrent_confirms_allocate_unique_confirmed_seq(self):
        memories = [
            self.make(f"cseq{i}", f"confirm seq {i}")[1] for i in range(8)
        ]
        seqs = []
        errors = []
        lock = threading.Lock()

        def confirm(admission):
            try:
                version = self.svc.confirm_memory(
                    self.access, admission.memory_id, admission.version,
                    now=self.t,
                )
                self.assertIsNotNone(version)
                seq = self.memory_row(admission.memory_id)["confirmed_seq"]
                with lock:
                    seqs.append(seq)
            except Exception as exc:  # pragma: no cover
                with lock:
                    errors.append(repr(exc))

        threads = [
            threading.Thread(target=confirm, args=(item,)) for item in memories
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(errors, [])
        self.assertEqual(len(seqs), 8)
        self.assertEqual(len(set(seqs)), 8)
        self.assertEqual(sorted(seqs), list(range(1, 9)))

    def test_sqlite_rejects_incompatible_existing_file(self):
        path = Path(self.temp.name) / "other.db"
        db = sqlite3.connect(path)
        db.execute("CREATE TABLE unrelated(x INTEGER)")
        db.commit()
        db.close()
        with self.assertRaises(ValueError):
            MemoryService(path)


if __name__ == "__main__":
    unittest.main()
