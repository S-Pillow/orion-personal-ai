"""Synthetic, offline checks: a new chat does not receive other chats' messages."""
from hashlib import sha256
import importlib.util
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/iai/stage_new_chat_330.py"
spec = importlib.util.spec_from_file_location("stage_new_chat_330", SCRIPT)
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)

SYNTHETIC = (b"import re\n\n\n" + stage.ANCHOR + b"\n    first = True\n" + stage.CALL
             + b"\n    return 0\n")
HEAD = "## Session continuity (always active)\ngoal: sample\n\n## Identity\nsample owner"
RECENT = ("## Most recent work (all sessions/projects; [labels] mark origin)\n"
          "- (2h) [s:abc123] other chat question ## not a heading\n- (3h) another one")
SNIPPETS = ("## Topic communities\n[community 1] W:E/other chat question\n\n"
            "## Topic communities\n[community 2] W:E/note fragment\n\n"
            "## Key memories\nE (3h): other chat question")
FACTS = "## Critical facts\n- kept fact"
TAIL = "_ages mark staleness_\n\n[iai-mcp available]"
TEXT = "\n\n".join((HEAD, RECENT, FACTS, SNIPPETS, TAIL))
CLEAN = "\n\n".join((HEAD, FACTS, TAIL))


class NewChatTests(unittest.TestCase):
    def setUp(self):
        scope = {"re": re, "_field": lambda payload, name: payload.get(name)}
        exec(stage.FOCUS, scope)
        self.new_chat = scope["_new_chat"]

    def test_new_question_drops_only_other_chat_sections(self):
        for prompt in ("What do you know about Harbor in Autumn?", "What did I write about backups?",
                       "Tell me about night markets", "How do I continue a line in bash?", "hi", "", None):
            with self.subTest(prompt=prompt):
                self.assertEqual(self.new_chat({"user_message": prompt}, TEXT), CLEAN)

    def test_looking_back_keeps_it(self):
        for prompt in ("Where did we leave off?", "Continue", "let's continue with the plan",
                       "What were we working on?", "What did we decide last time?", "what have I been working on",
                       "What did I just ask you?", "In my other chat I had a list", "pick up where we stopped"):
            with self.subTest(prompt=prompt):
                self.assertEqual(self.new_chat({"user_message": prompt}, TEXT), TEXT)

    def test_text_without_the_list_and_windows_newlines(self):
        self.assertEqual(self.new_chat({}, ""), "")
        self.assertEqual(self.new_chat({}, HEAD), HEAD)
        self.assertNotIn("other chat", self.new_chat({}, TEXT.replace("\n", "\r\n")))

    def test_list_in_last_position_or_alone(self):
        self.assertEqual(self.new_chat({}, HEAD + "\n\n" + RECENT), HEAD)
        self.assertEqual(self.new_chat({}, RECENT), "")

    def test_only_the_first_turn_is_changed(self):
        with patch.object(stage, "INSTALLED_HASH", sha256(SYNTHETIC).hexdigest()):
            out = stage.candidate(SYNTHETIC).decode()
        self.assertIn(stage.CALL.decode() + "\n    if first:\n        text = _new_chat(payload, text)\n", out)

    def test_refuses_unknown_or_drifted_hooks(self):
        with self.assertRaisesRegex(ValueError, "Unqualified"):
            stage.candidate(SYNTHETIC)
        drifted = SYNTHETIC.replace(stage.CALL, b"    text = ''")
        with patch.object(stage, "INSTALLED_HASH", sha256(drifted).hexdigest()):
            with self.assertRaisesRegex(ValueError, "drifted"):
                stage.candidate(drifted)

    def test_stage_writes_once_outside_companion_and_is_repeatable(self):
        with TemporaryDirectory() as tmp:
            profile, out = Path(tmp) / "companion", Path(tmp) / "staged.py"
            hook = profile / "agent-hooks" / stage.HOOK
            hook.parent.mkdir(parents=True)
            hook.write_bytes(SYNTHETIC)
            with patch.object(stage, "INSTALLED_HASH", sha256(SYNTHETIC).hexdigest()):
                expected = stage.candidate(SYNTHETIC)
                with patch.object(stage, "STAGED_HASH", sha256(expected).hexdigest()):
                    with self.assertRaisesRegex(ValueError, "outside"):
                        stage.stage(profile, profile / "x.py")
                    stage.stage(profile, out)
                    self.assertEqual(out.read_bytes(), expected)
                    with self.assertRaises(FileExistsError):
                        stage.stage(profile, out)
                    hook.write_bytes(expected)
                    stage.stage(profile, Path(tmp) / "again.py")


if __name__ == "__main__":
    unittest.main()
