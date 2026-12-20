"""Synthetic, offline checks of strict next-turn pack ownership."""
from hashlib import sha256
import importlib.util
import json
import re
import time
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/iai/stage_pack_ownership_330.py"
spec = importlib.util.spec_from_file_location("stage_pack_ownership_330", SCRIPT)
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)

# The installed hook's helpers, reproduced so the replacement runs in isolation.
HELPERS = r'''
def _safe_session(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", value)[:64]


def _read_fresh(path: Path, max_age: int, cap: int) -> str:
    try:
        if not path.is_file():
            return ""
        if max(0.0, time.time() - path.stat().st_mtime) > max_age:
            return ""
        return path.read_text(encoding="utf-8", errors="replace")[:cap]
    except OSError:
        return ""
'''

SYNTHETIC = (b"import json\n\n\n" + stage.START + b"\n    return ''\n\n\n"
             + stage.END + b"\n    return cached\n")


class PackOwnershipTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        scope = {"json": json, "re": re, "time": time, "Path": Path,
                 "_root": lambda: self.root}
        exec(HELPERS + stage.PER_TURN, scope)
        self.read = scope["_per_turn"]

    def write(self, name, text):
        (self.root / name).write_text(text, encoding="utf-8")

    def test_global_pack_never_reaches_a_session(self):
        self.write(".next-turn-pack.cached.md", "prior-session")
        state = ".next-turn-pack.state.json"
        for body in (None, "{", "[1]", '{"session_id":""}', '{"session_id":"session-A"}',
                     '{"session_id":"session-B"}'):
            with self.subTest(state=body):
                if body is None:
                    (self.root / state).unlink(missing_ok=True)
                else:
                    self.write(state, body)
                self.assertNotIn("prior-session", self.read("session-B"))

    def test_own_pack_requires_exact_owned_state(self):
        self.write(".next-turn-pack.session-B.cached.md", "current")
        state = ".next-turn-pack.session-B.state.json"
        self.assertEqual(self.read("session-B"), "")
        for body in ("{", "[1]", "{}", '{"session_id":"session-A"}', '{"session_id":"session.B"}'):
            with self.subTest(state=body):
                self.write(state, body)
                self.assertEqual(self.read("session-B"), "")
        self.write(state, '{"session_id":"session-B","served":{}}')
        self.assertEqual(self.read("session-B"),
                         "<iai-mcp-foresight>\ncurrent\n</iai-mcp-foresight>")

    def test_sanitized_collision_does_not_share_a_pack(self):
        # "session.B" and "session-B" differ; "sessionB" shares the sanitized file of "session.B".
        self.write(".next-turn-pack.sessionB.cached.md", "other")
        self.write(".next-turn-pack.sessionB.state.json", '{"session_id":"sessionB"}')
        self.assertEqual(self.read("session.B"), "")
        self.assertIn("other", self.read("sessionB"))

    def test_idless_turns_keep_the_global_pack(self):
        self.write(".next-turn-pack.cached.md", "global")
        self.write(".next-turn-pack.state.json", '{"session_id":"session-A"}')
        for session_id in ("-", ""):
            with self.subTest(session_id=session_id):
                self.assertIn("global", self.read(session_id))

    def test_working_tier_unchanged(self):
        self.write(".working-tier.session-B.cached.md", "task")
        self.write(".working-tier.-.cached.md", "idless task")
        self.assertEqual(self.read("session-B"),
                         "<iai-mcp-working-tier>\ntask\n</iai-mcp-working-tier>")
        self.assertIn("idless task", self.read("-"))

    def test_stale_pack_is_ignored(self):
        self.write(".next-turn-pack.session-B.cached.md", "current")
        self.write(".next-turn-pack.session-B.state.json", '{"session_id":"session-B"}')
        old = time.time() - 3600
        import os
        os.utime(self.root / ".next-turn-pack.session-B.cached.md", (old, old))
        self.assertEqual(self.read("session-B"), "")

    def test_no_staging_over_an_unknown_hook(self):
        with self.assertRaises(ValueError):
            stage.candidate(SYNTHETIC)

    def test_replaces_only_per_turn_and_keeps_line_endings(self):
        for sep in (b"\n", b"\r\n"):
            source = SYNTHETIC.replace(b"\n", sep)
            with self.subTest(sep=sep), patch.object(stage, "INSTALLED_HASH",
                                                     sha256(source).hexdigest()):
                out = stage.candidate(source)
                self.assertTrue(out.startswith(b"import json" + sep))
                self.assertIn(stage.END + sep + b"    return cached" + sep, out)
                self.assertEqual(out.count(b"def _per_turn("), 1)
                self.assertIn(b"def _owned_state(", out)
                if sep == b"\r\n":
                    self.assertNotIn(b"\r\r", out)
                    self.assertEqual(out.count(b"\n"), out.count(b"\r\n"))

    def test_staged_copy_is_exclusive_and_outside_profile(self):
        source = SYNTHETIC
        with TemporaryDirectory() as tmp, \
                patch.object(stage, "INSTALLED_HASH", sha256(source).hexdigest()):
            profile = Path(tmp) / "profile"
            (profile / "agent-hooks").mkdir(parents=True)
            (profile / "agent-hooks" / stage.HOOK).write_bytes(source)
            expected = sha256(stage.candidate(source)).hexdigest()
            with patch.object(stage, "STAGED_HASH", expected):
                with self.assertRaises(ValueError):
                    stage.stage(profile, profile / "staged.py")
                out = Path(tmp) / "staged.py"
                self.assertEqual(stage.stage(profile, out), expected)
                with self.assertRaises(FileExistsError):
                    stage.stage(profile, out)
            self.assertEqual((profile / "agent-hooks" / stage.HOOK).read_bytes(), source)


if __name__ == "__main__":
    unittest.main()
