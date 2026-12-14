"""Offline regression tests; synthetic hooks only, never user memory."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/iai/mem_utf8_stage.py"
spec = importlib.util.spec_from_file_location("mem_utf8_stage", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

# First and subsequent turn branches are synthetic; actual adapter qualification
# must run on the hash-matched original source, outside this fixture test.
FIRST = "first: \ufffd \u2014 \u2022 \u4e2d \U0001f600"
LATER = "later: \ufffd \u4e2d \U0001f600"
FIXTURE = (
    "import json, sys\r\n"
    "payload = json.load(sys.stdin)\r\n"
    f"text = {FIRST!r} if payload['is_first_turn'] else {LATER!r}\r\n"
    + mod.OLD.decode("ascii") + "\r\n"
).encode("utf-8")


class MemUtf8Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.active = self.root / "active.py"
        self.template = self.root / "template.py"
        self.out = self.root / "staged.py"
        self.active.write_bytes(FIXTURE)
        self.template.write_bytes(FIXTURE)
        self.guard = patch.object(mod, "ORIGINAL_SHA256", mod.digest(FIXTURE))
        self.guard.start()
        self.addCleanup(self.guard.stop)

    def run_hook(self, path, encoding, first):
        env = dict(os.environ, PYTHONIOENCODING=encoding, PYTHONUTF8="0")
        return subprocess.run(
            [sys.executable, str(path)],
            input=json.dumps({"is_first_turn": first}).encode("ascii"),
            capture_output=True, env=env, timeout=10,
        )

    def test_original_reproduces_cp1252_failure(self):
        result = self.run_hook(self.active, "cp1252", True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, b"")
        self.assertIn(b"UnicodeEncodeError", result.stderr)

    def test_first_and_later_roundtrip_both_encodings(self):
        mod.stage(self.active, self.template, self.out)
        for encoding in ("cp1252", "utf-8"):
            for first, expected in ((True, FIRST), (False, LATER)):
                with self.subTest(encoding=encoding, first=first):
                    result = self.run_hook(self.out, encoding, first)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(result.stderr, b"")
                    self.assertTrue(result.stdout.isascii())
                    self.assertEqual(json.loads(result.stdout)["context"], expected)

    def test_exact_byte_delta_and_originals_unchanged(self):
        sha = mod.stage(self.active, self.template, self.out)
        self.assertEqual(self.out.read_bytes(), FIXTURE.replace(mod.OLD, mod.NEW))
        self.assertEqual(sha, mod.digest(self.out.read_bytes()))
        self.assertEqual(self.active.read_bytes(), FIXTURE)
        self.assertEqual(self.template.read_bytes(), FIXTURE)

    def test_production_guard_rejects_fixture(self):
        with patch.object(mod, "ORIGINAL_SHA256", "b5f5542374d2bfcd7f07dcc108a83ab3bc81626ff54c633349aeb577c04115b6"):
            with self.assertRaises(ValueError):
                mod.stage(self.active, self.template, self.out)
        self.assertFalse(self.out.exists())

    def test_different_originals_refused(self):
        self.template.write_bytes(FIXTURE + b"# changed")
        with self.assertRaises(ValueError):
            mod.stage(self.active, self.template, self.out)
        self.assertFalse(self.out.exists())

    def test_same_path_refused(self):
        with self.assertRaises(ValueError):
            mod.stage(self.active, self.active, self.out)
        self.assertFalse(self.out.exists())

    def test_existing_output_never_overwritten(self):
        self.out.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            mod.stage(self.active, self.template, self.out)
        self.assertEqual(self.out.read_bytes(), b"existing")
        with self.assertRaises(FileExistsError):
            mod.stage(self.active, self.template, self.active)
        self.assertEqual(self.active.read_bytes(), FIXTURE)

    def test_missing_or_multiple_statement_refused(self):
        for bad in (b"# absent", FIXTURE + mod.OLD, FIXTURE + mod.NEW):
            with self.subTest(bad=bad[:20]):
                with patch.object(mod, "ORIGINAL_SHA256", mod.digest(bad)):
                    with self.assertRaises(ValueError):
                        mod.corrected_bytes(bad, bad)

    def test_cli_rejects_unqualified_artifacts(self):
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--active", str(self.active),
             "--template", str(self.template), "--output", str(self.out)],
            capture_output=True, timeout=10,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"SHA256", result.stderr)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
