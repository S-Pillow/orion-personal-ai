"""DC-02 when iai is parked: report memory as asleep and wake it the supported way.

iai's MCP wrapper answers memory_recall from `iai-mcp bank-recall` when its
daemon is unreachable; those hits carry no session_id. Before 0.4.0 the injector
reported "no matching notes" for every question while iai hibernated.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_dc02_direct_injection import FakeContext, plugin, recall, vault_hit  # noqa: E402

QUESTION = "What do my notes say about the fence?"


def bank_fallback(*hits):
    return {"ok": True, "result": {"hits": list(hits), "_source": "bank-fallback"}}


class MemoryAsleepTests(unittest.TestCase):
    def setUp(self):
        plugin._INFLIGHT = None
        plugin._LAST_WAKE_REQUEST = 0.0
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.vault = base / "vault"
        self.store = base / "store"
        self.vault.mkdir()
        self.store.mkdir()
        self.env = mock.patch.dict(os.environ, {"ORION_VAULT_ROOT": str(self.vault), "IAI_MCP_STORE": str(self.store)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def hook(self, *responses):
        ctx = FakeContext(responses)
        plugin.register(ctx)
        return ctx.hooks["pre_llm_call"]

    def lifecycle(self, state):
        (self.store / "lifecycle_state.json").write_text(json.dumps({"current_state": state}), encoding="utf-8")

    # Detection --------------------------------------------------------------

    def test_bank_fallback_is_reported_as_asleep_not_no_notes(self):
        hook = self.hook(bank_fallback({"record_id": "x", "score": 0.9, "literal_surface": "fence " * 20}))
        with mock.patch.object(plugin, "_request_iai_wake", return_value="wake_requested") as wake:
            context = hook(user_message=QUESTION, conversation_history=[])["context"]
        wake.assert_called_once()
        self.assertIn('status="asleep"', context)
        self.assertIn("iai_memory_asleep:bank-fallback; wake_requested", context)
        self.assertIn("It is waking up", context)
        self.assertNotIn("no_scored_vault_hits", context)

    def test_hits_without_any_session_id_are_degraded(self):
        hook = self.hook(recall({"record_id": "x", "score": 0.9, "literal_surface": "fence " * 20}))
        with mock.patch.object(plugin, "_request_iai_wake", return_value="wake_not_requested:not_windows"):
            context = hook(user_message=QUESTION, conversation_history=[])["context"]
        self.assertIn("iai_memory_asleep:hits_without_session", context)
        self.assertIn("It was not woken automatically", context)
        self.assertNotIn("It is waking up", context)

    def test_daemon_answer_is_not_degraded(self):
        self.assertEqual(plugin._degraded_recall_source({"hits": [vault_hit()]}), "")
        self.assertEqual(plugin._degraded_recall_source({"hits": [{"session_id": "api_1", "record_id": "r"}]}), "")
        self.assertEqual(plugin._degraded_recall_source({"hits": []}), "")
        self.assertEqual(plugin._degraded_recall_source({"hits": [], "_source": "daemon"}), "")

    def test_asleep_stays_silent_for_turns_not_about_notes(self):
        hook = self.hook(bank_fallback())
        with mock.patch.object(plugin, "_request_iai_wake", return_value="wake_requested"):
            self.assertIsNone(hook(user_message="Draft a short thank-you message for the plumber.", conversation_history=[]))

    def test_timeouts_and_errors_never_trigger_a_wake(self):
        for response in (RuntimeError("offline"), {"ok": False, "error": "TimeoutError"}):
            with self.subTest(response=repr(response)):
                hook = self.hook(response)
                with mock.patch.object(plugin, "_request_iai_wake") as wake:
                    context = hook(user_message=QUESTION, conversation_history=[])["context"]
                wake.assert_not_called()
                self.assertIn('status="unavailable"', context)

    # Wake policy ------------------------------------------------------------

    def test_wake_writes_signal_then_starts_the_vendor_task(self):
        self.lifecycle("HIBERNATION")
        with mock.patch.object(plugin, "_IS_WINDOWS", True), mock.patch.object(plugin, "_start_iai_task") as start:
            self.assertEqual(plugin._request_iai_wake(), "wake_requested")
            start.assert_called_once()
            signal = json.loads((self.store / "wake.signal").read_text(encoding="utf-8"))
            self.assertEqual(signal["source"], "orion-vault-recall-injector")
            self.assertEqual(plugin._request_iai_wake(), "wake_already_requested")
            start.assert_called_once()
        self.assertEqual(list(self.store.glob("wake.signal.*.tmp")), [])

    def test_no_wake_unless_iai_itself_says_hibernation(self):
        with mock.patch.object(plugin, "_IS_WINDOWS", True), mock.patch.object(plugin, "_start_iai_task") as start:
            self.assertEqual(plugin._request_iai_wake(), "wake_not_requested:lifecycle=unknown")
            for state in ("WAKE", "DROWSY", "SLEEP"):
                self.lifecycle(state)
                self.assertEqual(plugin._request_iai_wake(), f"wake_not_requested:lifecycle={state}")
            self.lifecycle("HIBERNATION")
            (self.store / ".daemon.port").write_text("50000", encoding="utf-8")
            self.assertEqual(plugin._request_iai_wake(), "wake_not_requested:daemon_port_present")
        start.assert_not_called()
        self.assertFalse((self.store / "wake.signal").exists())

    def test_wake_never_runs_off_windows(self):
        self.lifecycle("HIBERNATION")
        with mock.patch.object(plugin, "_IS_WINDOWS", False), mock.patch.object(plugin, "_start_iai_task") as start:
            self.assertEqual(plugin._request_iai_wake(), "wake_not_requested:not_windows")
        start.assert_not_called()

    def test_failed_task_start_is_reported_not_raised(self):
        self.lifecycle("HIBERNATION")
        with mock.patch.object(plugin, "_IS_WINDOWS", True), \
                mock.patch.object(plugin, "_start_iai_task", side_effect=FileNotFoundError("schtasks")):
            self.assertEqual(plugin._request_iai_wake(), "wake_failed:FileNotFoundError")

    # Vault root -------------------------------------------------------------

    def test_default_root_matches_the_import_root(self):
        self.assertEqual(plugin.DEFAULT_VAULT_ROOT, r"C:\Personal")

    def test_hidden_folders_are_never_evidence(self):
        surface = "The fence gate latch was replaced with a stainless one in spring."
        (self.vault / ".trash").mkdir()
        (self.vault / ".trash" / "Old.md").write_text(surface, encoding="utf-8")
        (self.vault / "Me").mkdir()
        (self.vault / "Me" / "Fence.md").write_text(surface + " Keep the receipt.", encoding="utf-8")
        hook = self.hook(recall(vault_hit("f", 0.92, surface)))
        context = hook(user_message=QUESTION, conversation_history=[])["context"]
        self.assertIn('"source_relative_path": "Me/Fence.md"', context)
        self.assertNotIn(".trash", context)


if __name__ == "__main__":
    unittest.main()
