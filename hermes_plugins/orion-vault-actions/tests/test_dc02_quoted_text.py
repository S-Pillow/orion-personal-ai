"""Text the user quotes is found word for word, and a better match is never swapped for a weaker note."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from test_dc02_direct_injection import plugin, recall, vault_hit  # noqa: E402
from test_dc02_note_titles import NoteTitleTests as _Base  # noqa: E402

QUOTE = "Don't laugh at the baker because today his oven is cold. Every warm kitchen was cold once."
ASK = f'Can you look through my notes and tell me who said "{QUOTE}"'


class QuotedTextTests(unittest.TestCase):
    setUp, tearDown, note, ask = _Base.setUp, _Base.tearDown, _Base.note, _Base.ask

    def paths(self, context):
        if 'status="relevant"' not in context:
            return []
        return [item["source_relative_path"] for item in json.loads(context.splitlines()[-2])]

    def test_quote_is_found_whatever_iai_says(self):
        self.note("Quotes/Ada Fenwick.md", f'> "{QUOTE}"\n> \u2014 Ada Fenwick')
        weak = self.note("Quotes/Bo.md", "A road forgets every foot except the one that turned back to the kitchen.")
        for response in (recall(), recall(vault_hit("w", 0.9, weak)), RuntimeError("offline")):
            with self.subTest(response=repr(response)[:40]):
                context = self.ask(ASK, response)
                self.assertEqual(self.paths(context), ["Quotes/Ada Fenwick.md"])
                self.assertIn('"source_match": "quoted_text"', context)

    def test_typing_differences_do_not_matter(self):
        self.note("Ada.md", QUOTE.replace("'", "\u2019").replace("oven is", "oven\n> *is*").upper())
        self.assertEqual(self.paths(self.ask(ASK)), ["Ada.md"])
        self.assertEqual(self.paths(self.ask(ASK.replace('"', "\u201c", 1).replace('"', "\u201d"))), ["Ada.md"])

    def test_only_the_whole_passage_counts(self):
        self.note("Near.md", "Don't laugh at the baker because today his ovens are cold, every warm kitchen.")
        self.assertEqual(self.paths(self.ask(ASK)), [])
        self.note("Short.md", "a cold oven again")
        self.assertEqual(self.paths(self.ask('Who said "cold oven"?')), [])

    def test_a_word_inside_the_quote_does_not_name_a_note(self):
        self.note("Today.md", "Water the plants and call the plumber about the kitchen tap before noon.")
        self.assertEqual(self.paths(self.ask(ASK)), [])
        self.note("Ada.md", QUOTE)
        self.assertEqual(self.paths(self.ask(ASK)), ["Ada.md"])
        self.assertEqual(self.paths(self.ask("What do my notes say under today?")), ["Today.md"])

    def test_a_one_word_note_named_after_a_quote_is_kept(self):
        self.note("Blue Kettle Club.md")
        self.note("Budget.md")
        context = self.ask('In my notes, compare "Blue Kettle Club has a meeting" with Budget')
        self.assertEqual(self.paths(context), ["Blue Kettle Club.md", "Budget.md"])

    def test_more_notes_than_fit_are_counted(self):
        for number in range(5):
            self.note(f"Copy {number}.md", QUOTE)
        context = self.ask(ASK)
        self.assertEqual(len(self.paths(context)), 3)
        self.assertIn('"other_notes_with_this_text": 2', context)
        (self.vault / "Copy 3.md").unlink()
        (self.vault / "Copy 4.md").unlink()
        self.assertNotIn("other_notes_with_this_text", self.ask(ASK))

    def test_quote_in_a_long_note_is_inside_the_excerpt(self):
        self.note("All quotes.md", "Filler line.\n" * 900 + QUOTE + "\n\u2014 Ada Fenwick\n" + "Filler line.\n" * 900)
        context = self.ask(ASK)
        self.assertIn("Ada Fenwick", context)
        self.assertIn('"excerpt_only": true', context)

    def test_copies_are_all_supplied_and_hide_weaker_notes(self):
        text = "The copper kettle club meets in the boathouse on the first Monday of every month."
        weak = self.note("Other.md", "The kettle on the boathouse stove needs a new lid before the winter season.")
        question = "When does the copper kettle club meet according to my notes?"
        hits = recall(vault_hit("best", 1.8, text), vault_hit("weak", 0.7, weak))
        for copies, expected in ((1, ["Copy 0.md"]), (2, ["Copy 0.md", "Copy 1.md"]), (4, [])):
            for number in range(copies):
                self.note(f"Copy {number}.md", text)
            with self.subTest(copies=copies):
                self.assertEqual(self.paths(self.ask(question, hits)), expected)


if __name__ == "__main__":
    unittest.main()
