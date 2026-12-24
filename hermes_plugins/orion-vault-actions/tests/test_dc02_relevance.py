"""DC-02 relevance: unresolved references, single-topic evidence and word support.

Thresholds come from native iai 3.3.0 measurements recorded in
docs/hermes/dc02-relevance-2026-12-20.md; these tests pin the behaviour, not
the embedder.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_dc02_direct_injection import FakeContext, plugin, recall, vault_hit  # noqa: E402

HISTORY = [
    {"role": "user", "content": "Which slip is the sailboat in?"},
    {"role": "assistant", "content": "Slip C-14 at Harbor Point Marina."},
]


class DC02RelevanceTests(unittest.TestCase):
    def setUp(self):
        plugin._INFLIGHT = None
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name)
        self.old = os.environ.get("ORION_VAULT_ROOT")
        os.environ["ORION_VAULT_ROOT"] = str(self.vault)

    def tearDown(self):
        if self.old is None:
            os.environ.pop("ORION_VAULT_ROOT", None)
        else:
            os.environ["ORION_VAULT_ROOT"] = self.old
        self.tmp.cleanup()

    def note(self, name, text):
        (self.vault / name).write_text(text, encoding="utf-8")
        return text

    def hook(self, *responses):
        ctx = FakeContext(responses)
        plugin.register(ctx)
        return ctx, ctx.hooks["pre_llm_call"]

    def sources(self, result):
        context = (result or {}).get("context", "")
        return [name for name in ("Boat.md", "Snow.md", "Fence.md", "Volunteer.md")
                if f'"source_relative_path": "{name}"' in context]

    # Unresolved references -------------------------------------------------

    def test_fresh_reference_asks_for_context_without_searching(self):
        for message in ("And when does it start?", "Where was that again?",
                        "What about the other one?", "Who's bringing it?"):
            with self.subTest(message=message):
                ctx, hook = self.hook()
                result = hook(user_message=message, conversation_history=[])
                self.assertIn('status="needs_context"', result["context"])
                self.assertIn("instead of guessing", result["context"])
                self.assertEqual(ctx.mcp_calls, [])

    def test_small_talk_reference_does_not_search(self):
        ctx, hook = self.hook()
        result = hook(user_message="Is it raining?", conversation_history=[])
        self.assertEqual(ctx.mcp_calls, [])
        self.assertNotIn('status="relevant"', (result or {}).get("context", ""))

    def test_reference_with_history_searches_with_history(self):
        boat = self.note("Boat.md", "The sailboat is moored at slip C-14. Winter storage starts November 1.")
        ctx, hook = self.hook(recall(vault_hit("b", 0.92, boat)))
        result = hook(user_message="When does it start?", conversation_history=HISTORY)
        cue = ctx.mcp_calls[0][2]["cue"]
        self.assertIn("Which slip is the sailboat in?", cue)
        self.assertEqual(self.sources(result), ["Boat.md"])

    def test_underspecified_question_uses_available_history(self):
        boat = self.note("Boat.md", "The sailboat is moored at slip C-14. Winter storage starts November 1.")
        ctx, hook = self.hook(recall(vault_hit("b", 0.9, boat)))
        hook(user_message="Where's the marina?", conversation_history=HISTORY)
        self.assertIn("Which slip is the sailboat in?", ctx.mcp_calls[0][2]["cue"])

    def test_self_contained_topic_switch_drops_history(self):
        fence = self.note("Fence.md", "The backyard fence quote from Cedar Line was 3,200 dollars for 140 feet.")
        ctx, hook = self.hook(recall(vault_hit("f", 0.9, fence)))
        result = hook(user_message="What about the fence, how much was the quote?",
                      conversation_history=HISTORY)
        self.assertEqual(ctx.mcp_calls[0][2]["cue"],
                         "What about the fence, how much was the quote?")
        self.assertEqual(self.sources(result), ["Fence.md"])

    def test_named_topic_after_continuation_marker_is_searched(self):
        fence = self.note("Fence.md", "The backyard fence quote from Cedar Line was 3,200 dollars.")
        for message in ("What about the fence?", "Remind me about the fence."):
            with self.subTest(message=message):
                ctx, hook = self.hook(recall(vault_hit("f", 0.9, fence)))
                result = hook(user_message=message, conversation_history=[])
                self.assertEqual(len(ctx.mcp_calls), 1)
                self.assertEqual(self.sources(result), ["Fence.md"])

    def test_unresolved_remind_me_asks_for_context(self):
        ctx, hook = self.hook()
        result = hook(user_message="Remind me what we decided.", conversation_history=[])
        self.assertIn('status="needs_context"', result["context"])
        self.assertEqual(ctx.mcp_calls, [])

    def test_cue_wrapper_words_do_not_count_as_support(self):
        # Shares only the cue labels ("question", "context", "user") with the cue.
        noise = self.note("Snow.md", "Context for the user question form: shear pins, garage shelf.")
        ctx, hook = self.hook(recall(vault_hit("s", 0.80, noise)))
        result = hook(user_message="When does it start?", conversation_history=HISTORY)
        self.assertIn("Current user question", ctx.mcp_calls[0][2]["cue"])
        self.assertEqual(self.sources(result), [])

    # MCP failures name their cause ----------------------------------------------

    def test_mcp_error_envelope_reports_reason_and_elapsed_time(self):
        envelope = {"ok": False, "error": "MCP call failed: TimeoutError from C:\\Users\\x\\iai.js"}
        _, hook = self.hook(envelope)
        context = hook(user_message="What do my notes say about the fence?",
                       conversation_history=[])["context"]
        self.assertIn('status="unavailable"', context)
        self.assertIn("iai_recall_error:MCP call failed: TimeoutError from <path>", context)
        self.assertRegex(context, r"after \d+ms")
        self.assertNotIn("Users", context)

    def test_paths_with_spaces_are_redacted_whole(self):
        cases = {
            "cannot open 'C:\\Users\\Jane Doe\\iai.js'": "cannot open '<path>'",
            'spawn "C:\\Program Files\\node\\node.exe" failed': 'spawn "<path>" failed',
            "spawn C:\\Program Files\\node\\node.exe ENOENT": "spawn <path>",
            "read /home/jane doe/.iai-mcp/x (timeout)": "read <path>(timeout)",
            "MCP call failed: TimeoutError": "MCP call failed: TimeoutError",
        }
        for raw, expected in cases.items():
            with self.subTest(raw=raw):
                detail = plugin._mcp_error_detail({"ok": False, "error": raw})
                self.assertEqual(detail, expected)
                for fragment in ("Jane", "Doe", "jane", "doe", "Program", "Files"):
                    self.assertNotIn(fragment, detail)

    def test_bare_error_envelope_and_exception_still_fail_closed(self):
        for response, label in (({"ok": False}, "iai_recall_error:unspecified"),
                                (RuntimeError("offline"), "iai_recall_unavailable:RuntimeError")):
            with self.subTest(label=label):
                _, hook = self.hook(response)
                context = hook(user_message="What do my notes say about the fence?",
                               conversation_history=[])["context"]
                self.assertIn('status="unavailable"', context)
                self.assertIn(label, context)

    def test_precheck_allows_for_the_windows_mcp_path(self):
        self.assertGreaterEqual(plugin.PRECHECK_TIMEOUT_SECONDS, 5)
        self.assertLess(plugin.PRECHECK_TIMEOUT_SECONDS, plugin.RETRIEVAL_TIMEOUT_SECONDS)

    # Single-topic evidence --------------------------------------------------

    def test_runner_up_outside_margin_is_dropped(self):
        boat = self.note("Boat.md", "The sailboat is moored at slip C-14 at Harbor Point Marina.")
        snow = self.note("Snow.md", "The snowblower takes 5W-30 oil. Shear pins are on the garage shelf.")
        gap = plugin.SOURCE_SCORE_MARGIN + 0.01
        _, hook = self.hook(recall(vault_hit("b", 0.95, boat), vault_hit("s", 0.95 - gap, snow)))
        result = hook(user_message="Which slip is the sailboat in?", conversation_history=[])
        self.assertEqual(self.sources(result), ["Boat.md"])

    def test_close_runner_up_with_shared_word_is_kept(self):
        boat = self.note("Boat.md", "The sailboat is moored at slip C-14. Winter storage starts November 1.")
        snow = self.note("Snow.md", "Start the snowblower once in November to check it runs.")
        _, hook = self.hook(recall(vault_hit("b", 0.80, boat), vault_hit("s", 0.78, snow)))
        result = hook(user_message="When does winter storage start in November?", conversation_history=[])
        self.assertEqual(self.sources(result), ["Boat.md", "Snow.md"])

    # Word support -----------------------------------------------------------

    def test_weak_match_without_shared_word_is_not_supplied(self):
        tax = self.note("Volunteer.md", "Food pantry volunteering is the third Saturday. Park behind the church.")
        _, hook = self.hook(recall(vault_hit("v", 0.70, tax)))
        result = hook(user_message="What do my notes say about my dentist's phone number?",
                      conversation_history=[])
        self.assertIn('status="no_relevant"', result["context"])
        self.assertIn("no_unique_current_vault_source", result["context"])

    def test_weak_match_with_shared_word_stem_is_supplied(self):
        offsite = self.note("Boat.md", "The shuttle leaves the office at 9 am Friday for the retreat lodge.")
        _, hook = self.hook(recall(vault_hit("o", 0.80, offsite)))
        result = hook(user_message="When does the bus leave?", conversation_history=[])
        self.assertEqual(self.sources(result), ["Boat.md"])

    def test_strong_match_needs_no_shared_word(self):
        boat = self.note("Boat.md", "The sailboat is moored at slip C-14 at Harbor Point Marina.")
        _, hook = self.hook(recall(vault_hit("b", plugin.STRONG_RECALL_SCORE, boat)))
        result = hook(user_message="Where do I keep the yacht?", conversation_history=[])
        self.assertEqual(self.sources(result), ["Boat.md"])

    def test_content_words_ignore_question_and_vault_words(self):
        self.assertEqual(plugin._content_words("What do my notes say about it?"), set())
        for a, b in (("leave", "leaves"), ("stop", "stopped"), ("battery", "batteries"),
                     ("bake", "baking"), ("line", "lines"), ("pass", "passing"),
                     ("cookie", "cookies"), ("string", "strings"), ("plan", "planned"),
                     ("buzz", "buzzing"), ("provide", "provided"), ("hope", "hoping")):
            self.assertTrue(plugin._shares_word(a, b), (a, b))
        for a, b in (("news", "new"), ("care", "car"), ("hope", "hopping"),
                     ("string", "str"), ("bus", "busy"), ("wing", "win"),
                     ("evening", "even")):
            self.assertFalse(plugin._shares_word(a, b), (a, b))
        self.assertEqual(plugin._content_words("Biscuit's vet"), {"biscuit", "vet"})
        self.assertEqual(plugin._content_words("Remind me about the fence"), {"fence"})


if __name__ == "__main__":
    unittest.main()
