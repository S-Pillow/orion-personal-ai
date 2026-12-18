"""Payload boundaries for the isolated iai Windows delivery experiment."""
import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/iai/probe_query_delivery_windows.py"
spec = importlib.util.spec_from_file_location("query_delivery", SCRIPT)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class PayloadTests(unittest.TestCase):
    def wire(self, **extra):
        return {"hook_event_name": "pre_llm_call", "user_message": "wrong",
                "extra": {"conversation_history": [{"role": "user", "content": "wrong"}],
                          **extra}}

    def test_current_user_only(self):
        self.assertEqual(probe.cue_from_wire(self.wire(
            user_message="current", is_first_turn=False)), "current")
        self.assertEqual(probe.cue_from_wire(self.wire(is_first_turn=False)), "")

    def test_bound_by_characters(self):
        msg = "🌏" * 512 + "omitted"
        self.assertEqual(probe.cue_from_wire(self.wire(
            user_message=msg, is_first_turn=False)), msg[:512])

    def test_first_or_uncertain_turn_skips_acceleration(self):
        for value in (True, "false", 0, None):
            self.assertEqual(probe.cue_from_wire(self.wire(
                user_message="current", is_first_turn=value)), "")
        self.assertEqual(probe.cue_from_wire(self.wire(user_message="current")), "")

    def test_foreign_event_and_invalid_payloads(self):
        wrong = self.wire(is_first_turn=False, user_message="current")
        wrong["hook_event_name"] = "on_session_end"
        for item in (None, [], wrong, {"hook_event_name": "pre_llm_call", "extra": 1}):
            self.assertEqual(probe.cue_from_wire(item), "")
        for value in (None, {}, ["text"], " ", " " * 512 + "later"):
            self.assertEqual(probe.cue_from_wire(self.wire(
                user_message=value, is_first_turn=False)), "")


if __name__ == "__main__":
    unittest.main()
