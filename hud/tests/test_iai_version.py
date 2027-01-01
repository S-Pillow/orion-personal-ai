from __future__ import annotations

import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

HUD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HUD))
import iai_version  # noqa: E402


class IaiVersionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.packages, self.store = Path(folder.name) / "packages", Path(folder.name) / "store"
        self.packages.mkdir()
        self.store.mkdir()

    def read(self, latest=None, *, installed=("3.3.0",), raw=None):
        for version in installed:
            (self.packages / f"iai_pme-{version}.dist-info").mkdir(exist_ok=True)
        if raw is None:
            raw = json.dumps({"checked_at": 1, "latest": latest, "current": "3.3.0"}).encode()
        (self.store / ".version-check.json").write_bytes(raw)
        return iai_version.memory_version(self.packages, self.store)

    def test_newer_release_is_reported(self):
        self.assertEqual(self.read("3.3.1"), {"installed": "3.3.0", "available": "3.3.1"})
        self.assertEqual(self.read("3.10.0")["available"], "3.10.0")

    def test_same_older_or_odd_release_is_not(self):
        for latest in ("3.3.0", "3.3.0.0", "3.2.9", "3.4.0rc1", "<b>9.9.9</b>", "9" * 5000, "", None, 4, ["3.3.1"]):
            with self.subTest(latest=str(latest)[:20]):
                self.assertEqual(self.read(latest), {"installed": "3.3.0", "available": None})

    def test_unreadable_cache_is_quiet(self):
        for raw in (b"", b"{", b"[]", b"\xff\xfe", b" " * 5000 + b'{"latest": "3.3.1"}'):
            with self.subTest(raw=raw[:5]):
                self.assertIsNone(self.read(raw=raw)["available"])

    def test_missing_or_unclear_install_is_not_guessed(self):
        nothing = {"installed": None, "available": None}
        self.assertEqual(iai_version.memory_version(self.packages / "none", self.store), nothing)
        self.assertEqual(self.read("3.3.1", installed=("3.3.0", "3.3.1")), nothing)

    def test_module_only_reads(self):
        source = (HUD / "iai_version.py").read_text(encoding="utf-8")
        for token in ("subprocess", "urllib", "http", "socket", "write", "os.system"):
            self.assertNotIn(token, source)


if __name__ == "__main__":
    unittest.main()
