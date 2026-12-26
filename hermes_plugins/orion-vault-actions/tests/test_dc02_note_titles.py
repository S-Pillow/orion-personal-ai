"""Notes named in the question are found by title, and failed searches are visible.

iai indexes note text, not file names. A note that never repeats its own title
was ranked low and then dropped by the shared-word check.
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

BODY = "A walking route that links the old piers with quiet cafes so visitors can plan an easy afternoon."


class NoteTitleTests(unittest.TestCase):
    def setUp(self):
        plugin._INFLIGHT = None
        self.tmp = tempfile.TemporaryDirectory()
        self.vault = Path(self.tmp.name)
        self.env = mock.patch.dict(os.environ, {"ORION_VAULT_ROOT": str(self.vault)})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def note(self, relative, text=BODY):
        path = self.vault / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return text

    def ask(self, message, *responses):
        ctx = FakeContext(responses or (recall(),))
        plugin.register(ctx)
        result = ctx.hooks["pre_llm_call"](user_message=message, conversation_history=[])
        return (result or {}).get("context", "")

    def test_title_finds_a_note_that_never_repeats_its_title(self):
        self.note("Projects/Harbor in Autumn.md")
        for question in ("What do you know about Harbor in Autumn?", "tell me about harbor in autumn",
                         "Summarize Harbor In Autumn for me"):
            with self.subTest(question=question):
                self.assertIn('"Projects/Harbor in Autumn.md"', self.ask(question))

    def test_named_note_beats_an_unrelated_note_sharing_a_word(self):
        self.note("Harbor in Autumn.md")
        other = self.note("Tools.md", "Autumn planting tables rate harbor soils for early bulbs.")
        context = self.ask("What do my notes say about Harbor in Autumn?", recall(vault_hit("t", 0.9, other)))
        self.assertIn('"Harbor in Autumn.md"', context)
        self.assertNotIn("Tools.md", context)

    def test_named_note_is_delivered_when_iai_fails(self):
        self.note("Harbor in Autumn.md")
        for response in (RuntimeError("offline"), {"ok": False, "error": "TimeoutError"}):
            with self.subTest(response=repr(response)):
                self.assertIn('status="relevant"', self.ask("What is Harbor in Autumn?", response))

    def test_named_note_is_delivered_and_iai_still_woken_when_parked(self):
        self.note("Harbor in Autumn.md")
        parked = {"ok": True, "result": {"hits": [], "_source": "bank-fallback"}}
        with mock.patch.object(plugin, "_request_iai_wake", return_value="wake_requested") as wake:
            context = self.ask("What is Harbor in Autumn?", parked)
        wake.assert_called_once()
        self.assertIn('"Harbor in Autumn.md"', context)

    def test_iai_adds_a_later_passage_from_the_named_note(self):
        late = "The launch budget was set at forty hours of evening work spread over spring."
        self.note("Harbor in Autumn.md", BODY + "\n\n" + "Filler sentence for length. " * 120 + "\n\n" + late)
        context = self.ask("What is the budget in Harbor in Autumn?", recall(vault_hit("p", 0.7, late)))
        self.assertIn("links the old piers", context)
        self.assertIn("forty hours", context)

    def test_evidence_says_the_vault_is_accessible_and_where_the_note_is(self):
        self.note("Me/Harbor in Autumn.md")
        self.note("Me/The Night Ledger.md", "Entry with an accent: caf\u00e9. " * 400)
        whole = self.ask("Search my vault especially harbor in autumn. Suggest two ideas")
        self.assertIn("You have access to this vault", whole)
        self.assertIn('"excerpt_only": false', whole)
        self.assertIn(str(self.vault / "Me/Harbor in Autumn.md"), json.loads(whole.splitlines()[-2])[0]["full_path"])
        self.assertIn('"excerpt_only": true', self.ask("Search my vault for the night ledger"))
        # A note a few characters over the limit loses its end, so it is partial.
        self.note("Blue Kettle Club.md", "x" * (plugin.MAX_SOURCE_CHARS - 1) + "\nTotal: $500")
        self.assertIn('"excerpt_only": true', self.ask("Search my vault for blue kettle club"))

    def test_longest_title_wins_and_articles_are_optional(self):
        self.note("Kettle.md")
        self.note("Blue Kettle Club.md")
        self.note("The Night Ledger.md")
        context = self.ask("What do you know about Blue Kettle Club?")
        self.assertIn('"Blue Kettle Club.md"', context)
        self.assertNotIn('"Kettle.md"', context)
        self.assertIn('"The Night Ledger.md"', self.ask("tell me about Night Ledger"))

    def test_one_word_titles_need_a_question_about_notes(self):
        self.note("Test.md")
        self.assertNotIn("Test.md", self.ask("Write a unit test for this function"))
        self.assertIn('"Test.md"', self.ask("What do my notes say about test?"))

    def test_partial_and_hidden_titles_do_not_match(self):
        self.note("Harbor in Autumn.md")
        self.note(".trash/Old Garden Plan.md")
        self.assertNotIn('status="relevant"', self.ask("What is the harbor fee this autumn?"))
        self.assertNotIn("Old Garden Plan", self.ask("What do you know about Old Garden Plan?"))

    def test_shared_word_check_counts_the_title(self):
        self.note("Harbor in Autumn.md")
        context = self.ask("How long is that harbor project?", recall(vault_hit("p", 0.7, BODY)))
        self.assertIn('"Harbor in Autumn.md"', context)

    def test_failed_or_empty_search_is_reported_for_know_about_questions(self):
        for question in ("What do you know about sailing knots?", "Tell me about sailing knots",
                         "Do you remember anything about sailing knots?"):
            with self.subTest(question=question):
                empty = self.ask(question)
                self.assertIn('status="no_relevant"', empty)
                self.assertIn("no matching note", empty)
                failed = self.ask(question, RuntimeError("offline"))
                self.assertIn('status="unavailable"', failed)
                self.assertIn("could not be checked", failed)
        self.assertEqual(self.ask("Draft a thank-you message for the plumber."), "")


if __name__ == "__main__":
    unittest.main()
