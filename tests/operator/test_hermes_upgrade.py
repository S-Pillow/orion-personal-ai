"""Offline checks for the Hermes upgrade script. The real run is in hermes-upgrade.yml."""
import importlib.util
from hashlib import sha256
from pathlib import Path
import re
import sys
from types import ModuleType
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "scripts/hermes_upgrade"
SCRIPT = (FOLDER / "Upgrade-Hermes-111.ps1").read_bytes().decode("ascii")

fake = ModuleType("ruamel.yaml")
fake.YAML = object
with mock.patch.dict(sys.modules, {"ruamel": ModuleType("ruamel"), "ruamel.yaml": fake}):
    spec = importlib.util.spec_from_file_location("check_settings_kept", FOLDER / "check_settings_kept.py")
    settings = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(settings)


class HermesUpgradeTests(unittest.TestCase):
    def test_pins_match_the_reviewed_patch_and_the_hud(self):
        patch = (ROOT / "compat/hermes/v1.1.1-orion.patch").read_bytes()
        self.assertIn(sha256(patch).hexdigest(), SCRIPT)
        hud = (ROOT / "hud/reminder_adapter.py").read_text(encoding="utf-8")
        for commit in re.findall(r'Commit = "([0-9a-f]{40})"', SCRIPT):
            self.assertIn(commit, hud)

    def test_it_never_updates_hermes_or_controls_orion_and_iai(self):
        code = "\n".join(line for line in SCRIPT.splitlines() if not line.lstrip().startswith("#"))
        for forbidden in ("hermes update", "daemon stop", "gateway stop", "Stop-Process", "taskkill",
                          "Start-ScheduledTask", "Set-ScheduledTask"):
            self.assertNotIn(forbidden, code)
        # The only deletions are its own download and test build.
        self.assertEqual(set(re.findall(r"Remove-Item -LiteralPath (\S+)", code)), {"$Source", "$test"})

    def test_settings_may_be_added_but_not_lost_or_changed(self):
        before = {"_config_version": 59, "hooks": {"pre_llm_call": [{"command": "x"}]}, "plugins": {"auto_apply": False}}
        after = {**before, "_config_version": 61, "plugins": {"auto_apply": False, "new": 1}, "extra": True}
        self.assertEqual(list(settings.lost(before, after)), [])
        self.assertEqual(list(settings.lost(before, {**after, "plugins": {"auto_apply": True}})), ["plugins.auto_apply"])
        self.assertEqual(list(settings.lost(before, {"plugins": before["plugins"]})), ["hooks"])


if __name__ == "__main__":
    unittest.main()
