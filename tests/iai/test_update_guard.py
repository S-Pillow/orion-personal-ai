"""Synthetic, offline checks: Orion never receives or runs an update instruction."""
from fnmatch import fnmatchcase
from hashlib import sha256
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/iai/update_guard.py"
spec = importlib.util.spec_from_file_location("update_guard", SCRIPT)
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

SOURCE = guard.ANCHOR + b"\n" + guard.RETURN + b"\n"
GUARDED = SOURCE.replace(guard.ANCHOR, guard.FILTER.encode() + guard.ANCHOR).replace(
    guard.RETURN, guard.NEW_RETURN)
# The wording iai 3.3.0 and 3.3.1 both use (session.py, version_check.py).
NOTICE = ("_iai-pme 9.9.9 is available (installed 3.3.0) \u2014 "
          "run `iai-mcp self-update` to upgrade AND restart the engine_")


class FakeHermes:
    def __init__(self, config, rules=None, blocks=True, saves=True):
        self.path, self.rules, self.blocks, self.saves = config, rules or [], blocks, saves

    def config(self):
        return self.path

    def deny(self):
        return self.rules

    def set_deny(self, rules):
        self.path.write_bytes(b"changed by Hermes")
        if not self.saves:
            raise RuntimeError("Hermes did not save approvals.deny")
        self.rules = rules

    def verdict(self, command):
        hit = self.blocks and any(fnmatchcase(command.lower(), rule.lower()) for rule in self.rules)
        return "user-deny" if hit else "allow"


class UpdateGuardTests(unittest.TestCase):
    def setUp(self):
        scope = {}
        exec(guard.FILTER, scope)
        self.filter = scope["_without_update_notice"]
        for name, value in (("INSTALLED_HASH", SOURCE), ("GUARDED_HASH", GUARDED)):
            patcher = patch.object(guard, name, sha256(value).hexdigest())
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_only_the_notice_is_dropped(self):
        kept = ["## Identity\nsample owner", "## Critical facts\n- iai-pme is the memory engine",
                "_ages mark staleness_", "[iai-mcp available]"]
        for place in range(len(kept) + 1):
            text = "\n\n".join([*kept[:place], NOTICE, *kept[place:]])
            self.assertEqual(self.filter(text), "\n\n".join(kept))
            self.assertNotIn("self-update", self.filter(text.replace("\n", "\r\n")))
        # iai cuts long text from the end, so the notice can arrive shortened.
        self.assertEqual(self.filter(kept[0] + "\n\n" + NOTICE[:20]), kept[0])
        self.assertEqual(self.filter("\n\n".join(kept)), "\n\n".join(kept))
        self.assertEqual(self.filter(""), "")

    def test_rules_block_updates_and_leave_ordinary_commands(self):
        def blocked(command):
            return any(fnmatchcase(command.lower(), rule.lower()) for rule in guard.RULES)
        for command in ("iai-mcp self-update", "C:/x/iai/venv/Scripts/iai-mcp.exe self-update --yes",
                        "python -m iai_mcp.cli self-update", "pip install -U iai-pme", "uv tool upgrade iai-pme",
                        "pip uninstall iai-pme", "hermes update", "C:/x/hermes.exe update",
                        "hermes -p companion update", "python -m hermes_cli.main update", *guard.MUST_BLOCK):
            self.assertTrue(blocked(command), command)
        for command in ("iai-mcp --version", "iai-mcp doctor", "which iai-mcp", "pip show iai-pme",
                        "pip install requests", "hermes -p companion cron list", "cat notes/update.md",
                        *guard.MUST_NOT_BLOCK):
            self.assertFalse(blocked(command), command)

    def test_owner_rules_are_kept_first_and_ours_are_added_once(self):
        once = guard.merged(["git push --force*", guard.RULES[0]])
        self.assertEqual(once[:2], ["git push --force*", guard.RULES[0]])
        self.assertEqual(sorted(once), sorted({"git push --force*", *guard.RULES}))
        self.assertEqual(guard.merged(once), once)
        self.assertEqual(guard.merged(None), list(guard.RULES))
        for bad in ("rm *", {"a": 1}, [1]):
            with self.assertRaisesRegex(ValueError, "not a list"):
                guard.merged(bad)

    def test_hook_is_recognised_or_refused(self):
        self.assertEqual(guard.guarded(SOURCE), GUARDED)
        self.assertEqual(guard.guarded(GUARDED), GUARDED)
        with self.assertRaisesRegex(ValueError, "Unrecognised"):
            guard.guarded(SOURCE + b"# edited\n")

    def install(self, root, hook=SOURCE, **options):
        profile = Path(root) / "companion"
        (profile / "agent-hooks").mkdir(parents=True)
        files = profile / "agent-hooks" / guard.HOOK, profile / "config.yaml"
        files[0].write_bytes(hook)
        files[1].write_bytes(b"original config")
        return files, lambda: guard.install(profile, Path(root) / "backups", FakeHermes(files[1], **options))

    def test_install_backs_up_then_changes_both(self):
        with TemporaryDirectory() as root:
            (hook, config), run = self.install(root)
            backup = run()
            self.assertEqual(hook.read_bytes(), GUARDED)
            self.assertEqual((backup / guard.HOOK).read_bytes(), SOURCE)
            self.assertEqual((backup / "config.yaml").read_bytes(), b"original config")

    def test_a_failed_step_or_check_puts_both_back(self):
        for options in ({"saves": False}, {"blocks": False}, {"rules": ["*pip*"]}):
            with self.subTest(options), TemporaryDirectory() as root:
                (hook, config), run = self.install(root, **options)
                with self.assertRaises(RuntimeError):
                    run()
                self.assertEqual((hook.read_bytes(), config.read_bytes()), (SOURCE, b"original config"))

    def test_an_unknown_hook_changes_nothing(self):
        with TemporaryDirectory() as root:
            (hook, config), run = self.install(root, hook=b"something else")
            with self.assertRaisesRegex(ValueError, "Unrecognised"):
                run()
            self.assertFalse((Path(root) / "backups").exists())
            self.assertEqual(config.read_bytes(), b"original config")

    def test_another_profile_is_refused_before_any_change(self):
        with TemporaryDirectory() as root, TemporaryDirectory() as other:
            (hook, _), _ = self.install(root)
            (_, elsewhere), _ = self.install(other)
            with self.assertRaisesRegex(ValueError, "different COMPANION"):
                guard.install(hook.parents[1], Path(root) / "backups", FakeHermes(elsewhere))
            self.assertEqual((hook.read_bytes(), elsewhere.read_bytes()), (SOURCE, b"original config"))


if __name__ == "__main__":
    unittest.main()
