"""Vault-note protection: imported notes are pinned so iai's erasure sweep cannot delete them."""
from __future__ import annotations

import importlib.util
import re
import sys
import unittest
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "scripts" / "dc02" / "orion_vault_markdown_ingest_core.py"
spec = importlib.util.spec_from_file_location("orion_vault_markdown_ingest_core", CORE)
core = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = core
spec.loader.exec_module(core)


def tag(name: str) -> str:
    slug = re.sub(r"[^a-z0-9._-]+", "-", name.lower()).strip("-")[:64]
    return f"doc:{slug or 'inline'}"


@dataclass
class Rec:
    tags: list[str]
    pinned: bool = False
    provenance: list[dict] = field(default_factory=list)
    id: UUID = field(default_factory=uuid4)


class FakeIai:
    """In-memory stand-in for the two iai operations NoteProtection uses."""

    def __init__(self):
        self.records: list[Rec] = []
        self.calls: list[tuple[str, bool]] = []
        self.refuse = False

    def records_for_tag(self, _store, doc_tag):
        return [r for r in self.records if doc_tag in r.tags]

    def pin(self, _store, record_id, on):
        self.calls.append((record_id, on))
        if self.refuse:
            return {"status": "error", "reason": "unknown record"}
        for r in self.records:
            if str(r.id) == record_id:
                r.pinned = on
        return {"status": "pinned" if on else "unpinned", "record_id": record_id}

    def protection(self):
        return core.NoteProtection(doc_tag=tag, records_for_tag=self.records_for_tag, pin=self.pin)


def supersede(rec: Rec, when: datetime) -> None:
    rec.provenance.append({"cue": "restudy-supersede", "ts": when.isoformat(), "session_id": "vault-study"})


class NoteProtectionTests(unittest.TestCase):
    def setUp(self):
        self.iai = FakeIai()
        self.prot = self.iai.protection()
        self.since = datetime.now(timezone.utc)

    def test_protect_pins_every_current_record(self):
        self.iai.records = [Rec([tag("a.md")]), Rec([tag("a.md")]), Rec([tag("b.md")])]
        out = self.prot.protect(None, "a.md", self.since, {"inserted": 2})
        self.assertEqual(out, {"pinned": 2, "already_pinned": 0, "retired": 0})
        self.assertEqual([r.pinned for r in self.iai.records], [True, True, False])

    def test_protect_skips_records_iai_retired_during_this_study(self):
        current, stale = Rec([tag("a.md")]), Rec([tag("a.md")])
        supersede(stale, self.since + timedelta(seconds=1))
        self.iai.records = [current, stale]
        out = self.prot.protect(None, "a.md", self.since, {"inserted": 1})
        self.assertEqual(out, {"pinned": 1, "already_pinned": 0, "retired": 1})
        self.assertTrue(current.pinned)
        self.assertFalse(stale.pinned)

    def test_an_older_supersede_does_not_block_a_reinforced_chunk(self):
        # iai's reinforce path appends no provenance, so a chunk retired in an
        # earlier run and present again now still carries the old cue.
        rec = Rec([tag("a.md")])
        supersede(rec, self.since - timedelta(days=3))
        self.iai.records = [rec]
        out = self.prot.protect(None, "a.md", self.since, {"inserted": 0, "reinforced": 1})
        self.assertEqual(out["pinned"], 1)

    def test_protect_counts_already_pinned_without_calling_iai(self):
        self.iai.records = [Rec([tag("a.md")], pinned=True)]
        out = self.prot.protect(None, "a.md", self.since, {"inserted": 0})
        self.assertEqual(out, {"pinned": 0, "already_pinned": 1, "retired": 0})
        self.assertEqual(self.iai.calls, [])

    def test_inserted_chunks_with_nothing_to_pin_fail_closed(self):
        with self.assertRaisesRegex(core.AdapterError, r"^protect_found_no_records:a\.md$"):
            self.prot.protect(None, "a.md", self.since, {"inserted": 3})

    def test_empty_note_with_no_records_is_fine(self):
        out = self.prot.protect(None, "a.md", self.since, {"inserted": 0, "chunks_total": 0})
        self.assertEqual(out, {"pinned": 0, "already_pinned": 0, "retired": 0})

    def test_refused_pin_fails_closed(self):
        self.iai.records = [Rec([tag("a.md")])]
        self.iai.refuse = True
        with self.assertRaisesRegex(core.AdapterError, r"^pin_refused:a\.md$"):
            self.prot.protect(None, "a.md", self.since, {"inserted": 1})

    def test_pin_exception_fails_closed(self):
        self.iai.records = [Rec([tag("a.md")])]

        def boom(*_a):
            raise RuntimeError("store closed")

        prot = core.NoteProtection(doc_tag=tag, records_for_tag=self.iai.records_for_tag, pin=boom)
        with self.assertRaisesRegex(core.AdapterError, r"^pin_call_failed:a\.md:RuntimeError$"):
            prot.protect(None, "a.md", self.since, {"inserted": 1})

    def test_release_unpins_only_records_owned_by_this_note_alone(self):
        own = Rec([tag("a.md")], pinned=True)
        shared = Rec([tag("a.md"), tag("b.md")], pinned=True)
        unpinned = Rec([tag("a.md")])
        other = Rec([tag("b.md")], pinned=True)
        self.iai.records = [own, shared, unpinned, other]
        self.assertEqual(self.prot.release(None, "a.md"), 1)
        self.assertEqual([r.pinned for r in (own, shared, unpinned, other)], [False, True, False, True])

    def test_release_refusal_fails_closed(self):
        self.iai.records = [Rec([tag("a.md")], pinned=True)]
        self.iai.refuse = True
        with self.assertRaisesRegex(core.AdapterError, r"^unpin_refused:a\.md$"):
            self.prot.release(None, "a.md")


def fake_study(iai: FakeIai, events: list):
    """Mimics iai 3.3.0 study: keeps current chunks, retires the rest, honours pins."""

    def study(_store, **kwargs):
        rel = kwargs["source_name"]
        doc = tag(rel)
        events.append(("study" if kwargs.get("path") is not None else "fade", rel))
        mine = [r for r in iai.records if doc in r.tags]
        if kwargs.get("path") is not None:
            text = Path(kwargs["path"]).read_text()
            wanted = [line for line in text.splitlines() if line]
            existing = {r.provenance[0]["chunk"]: r for r in mine if r.provenance and "chunk" in r.provenance[0]}
            inserted = 0
            for chunk in wanted:
                if chunk not in existing:
                    iai.records.append(Rec([doc], provenance=[{"chunk": chunk}]))
                    inserted += 1
            stale = [r for c, r in existing.items() if c not in wanted]
        else:
            wanted, inserted, stale = [], 0, mine
        now = datetime.now(timezone.utc)
        for r in stale:
            if not r.pinned:  # iai: "pinned refuse"
                supersede(r, now)
        total = len(wanted)
        return {"chunks_total": total, "inserted": inserted, "reinforced": total - inserted, "skipped": 0,
                "recall_tested": min(5, total), "recall_verified": min(5, total)}

    study.__module__ = "iai_mcp.study"
    study.__name__ = "study_document"
    return study


class ApplyPlanProtectionTests(unittest.TestCase):
    def _plan(self, new=(), changed=(), deleted=()):
        return core.SyncPlan(new=tuple(new), changed=tuple(changed), unchanged=(), deleted=tuple(deleted))

    def test_new_note_is_pinned_and_reported(self):
        iai, events = FakeIai(), []
        with self._staged({"a.md": "one\ntwo\n"}) as staged:
            reports = core.apply_plan(None, staged, self._plan(new=["a.md"]), fake_study(iai, events), iai.protection())
        self.assertEqual(reports["protected"]["a.md"], {"released": 0, "pinned": 2, "already_pinned": 0, "retired": 0})
        self.assertTrue(all(r.pinned for r in iai.records))

    def test_changed_note_releases_retires_stale_and_repins_current(self):
        iai, events = FakeIai(), []
        with self._staged({"a.md": "one\ntwo\n"}) as staged:
            core.apply_plan(None, staged, self._plan(new=["a.md"]), fake_study(iai, events), iai.protection())
        with self._staged({"a.md": "one\nthree\n"}) as staged:
            reports = core.apply_plan(None, staged, self._plan(changed=["a.md"]), fake_study(iai, events), iai.protection())
        by_chunk = {r.provenance[0]["chunk"]: r for r in iai.records}
        self.assertTrue(by_chunk["one"].pinned)
        self.assertTrue(by_chunk["three"].pinned)
        self.assertFalse(by_chunk["two"].pinned, "stale chunk must stay unpinned so iai can erase it")
        self.assertEqual(by_chunk["two"].provenance[-1]["cue"], "restudy-supersede")
        self.assertEqual(reports["protected"]["a.md"], {"released": 2, "pinned": 2, "already_pinned": 0, "retired": 1})

    def test_deleted_note_is_released_before_fade(self):
        iai, events = FakeIai(), []
        with self._staged({"a.md": "one\n"}) as staged:
            core.apply_plan(None, staged, self._plan(new=["a.md"]), fake_study(iai, events), iai.protection())
        core.apply_plan(None, {}, self._plan(deleted=["a.md"]), fake_study(iai, events), iai.protection())
        rec = iai.records[0]
        self.assertFalse(rec.pinned)
        self.assertEqual(rec.provenance[-1]["cue"], "restudy-supersede")

    def test_without_protection_reports_keep_their_old_shape(self):
        iai, events = FakeIai(), []
        with self._staged({"a.md": "one\n"}) as staged:
            reports = core.apply_plan(None, staged, self._plan(new=["a.md"]), fake_study(iai, events))
        self.assertEqual(set(reports), {"studied", "faded"})
        self.assertFalse(iai.records[0].pinned)

    def _staged(self, files: dict[str, str]):
        import contextlib
        import tempfile

        @contextlib.contextmanager
        def ctx():
            with tempfile.TemporaryDirectory() as td:
                paths = {}
                for rel, text in files.items():
                    p = Path(td) / rel
                    p.write_text(text)
                    paths[rel] = p
                yield paths

        return ctx()


if __name__ == "__main__":
    unittest.main()
