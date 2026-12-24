"""Real iai 3.3.0 check: pinned vault notes survive the erasure sweep; retired chunks do not.

Opt-in (needs iai-pme 3.3.0 and its embedding model available offline):
    ORION_IAI_INTEGRATION=1 python -m pytest tests/dc02/test_orion_vault_ingest_protect_iai.py
Run it in a scratch environment; it builds its own throwaway store.
"""
from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CORE = ROOT / "scripts" / "dc02" / "orion_vault_markdown_ingest_core.py"
spec = importlib.util.spec_from_file_location("orion_vault_markdown_ingest_core", CORE)
core = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = core
spec.loader.exec_module(core)

ENABLED = os.environ.get("ORION_IAI_INTEGRATION") == "1"


def _paragraphs(prefix: str, n: int) -> str:
    return "\n\n".join(
        f"{prefix} section {i}: synthetic paragraph about topic {i} with distinct wording {i * 7919} "
        f"so that it becomes its own chunk and is never a duplicate of another section."
        for i in range(n)
    )


@unittest.skipUnless(ENABLED, "set ORION_IAI_INTEGRATION=1 to run against a real iai 3.3.0")
class RealIaiProtectionTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        base = Path(self._td.name)
        self.root = base / "store"
        self.notes = base / "notes"
        self.root.mkdir()
        self.notes.mkdir()
        os.environ["IAI_MCP_STORE"] = str(self.root)
        os.environ["IAI_MCP_ERASURE_DRY_RUN"] = "0"
        from iai_mcp.store import MemoryStore, RECORDS_TABLE
        from iai_mcp.study import _doc_tag, study_document
        from iai_mcp.lilli.cycle.sleep_pipeline._erasure import step_erasure_agent

        self.MemoryStore, self.RECORDS_TABLE = MemoryStore, RECORDS_TABLE
        self.study, self.erase, self.doc_tag = study_document, step_erasure_agent, _doc_tag
        self.prot = core.NoteProtection(
            doc_tag=_doc_tag, records_for_tag=core.iai_records_for_tag, pin=core.iai_pin
        )

    def tearDown(self):
        self._td.cleanup()

    def _write(self, rel: str, text: str, age_days: int = 60) -> Path:
        path = self.notes / rel
        path.write_text(text)
        old = time.time() - age_days * 86400
        os.utime(path, (old, old))
        return path

    def _sweep(self, store, days_later: int) -> int:
        class Host:
            _store = store

            def _now(self):
                return datetime.now(timezone.utc) + timedelta(days=days_later)

            def _check_interrupt(self, *_a, **_k):
                return False

        _ok, out = self.erase(Host(), None)
        return int(out["count_quarantined"])

    def _plan(self, **kw):
        base = {"new": (), "changed": (), "unchanged": (), "deleted": ()}
        base.update({k: tuple(v) for k, v in kw.items()})
        return core.SyncPlan(**base)

    def test_unprotected_note_is_erased_but_pinned_note_survives(self):
        with self.MemoryStore(path=self.root) as store:
            a = self._write("a.md", _paragraphs("Alpha", 40))
            b = self._write("b.md", _paragraphs("Beta", 40))
            core.apply_plan(store, {"a.md": a}, self._plan(new=["a.md"]), self.study, self.prot)
            core.apply_plan(store, {"b.md": b}, self._plan(new=["b.md"]), self.study)  # no protection
            a_live = len(core.iai_records_for_tag(store, self.doc_tag("a.md")))
            b_live = len(core.iai_records_for_tag(store, self.doc_tag("b.md")))
            self.assertGreater(a_live, 1)
            self.assertGreater(b_live, 1)
            self.assertEqual(self._sweep(store, 0), 0, "study's own self-test protects for 30 days")
            quarantined = self._sweep(store, 31)
            self.assertEqual(len(core.iai_records_for_tag(store, self.doc_tag("a.md"))), a_live)
            self.assertEqual(len(core.iai_records_for_tag(store, self.doc_tag("b.md"))), 0)
            self.assertGreaterEqual(quarantined, b_live)

    def test_changed_note_lets_iai_retire_only_the_stale_chunks(self):
        with self.MemoryStore(path=self.root) as store:
            v1 = self._write("a.md", _paragraphs("Alpha", 30))
            core.apply_plan(store, {"a.md": v1}, self._plan(new=["a.md"]), self.study, self.prot)
            v2 = self._write("a.md", _paragraphs("Gamma", 30))
            reports = core.apply_plan(store, {"a.md": v2}, self._plan(changed=["a.md"]), self.study, self.prot)
            outcome = reports["protected"]["a.md"]
            self.assertGreater(outcome["released"], 0)
            self.assertGreater(outcome["retired"], 0, "iai must be able to retire the old version")
            current = outcome["pinned"] + outcome["already_pinned"]
            self._sweep(store, 31)
            self.assertEqual(len(core.iai_records_for_tag(store, self.doc_tag("a.md"))), current)

    def test_deleted_note_becomes_erasable(self):
        with self.MemoryStore(path=self.root) as store:
            a = self._write("a.md", _paragraphs("Alpha", 20))
            core.apply_plan(store, {"a.md": a}, self._plan(new=["a.md"]), self.study, self.prot)
            core.apply_plan(store, {}, self._plan(deleted=["a.md"]), self.study, self.prot)
            self._sweep(store, 31)
            self.assertEqual(len(core.iai_records_for_tag(store, self.doc_tag("a.md"))), 0)


if __name__ == "__main__":
    unittest.main()
