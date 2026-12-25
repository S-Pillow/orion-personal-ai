"""Start Orion's automatic import: small plans apply, unusual ones wait for the owner."""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "dc02"))
import orion_vault_start_import as auto  # noqa: E402


def planned(new=0, changed=0, deleted=0, pending="none"):
    names = lambda n: [f"n{i}.md" for i in range(n)]  # noqa: E731
    return {"status": "planned", "file_count": 9, "pending_status": pending,
            "plan": {"new": names(new), "changed": names(changed), "deleted": names(deleted)}}


APPLIED = {"status": "applied"}


class StartImportTests(unittest.TestCase):
    def run_import(self, *replies, **kwargs):
        self.calls = []

        def main(argv):
            self.calls.append(argv)
            reply = replies[len(self.calls) - 1]
            if isinstance(reply, Exception):
                raise reply
            print(json.dumps(reply, indent=2))

        with mock.patch.object(auto.ingest, "main", main), \
                mock.patch.object(auto, "_imported_vault", return_value="VAULT"):
            return auto.start_import(**kwargs)

    def test_nothing_to_do_never_applies(self):
        self.assertEqual(self.run_import(planned())["status"], "current")
        self.assertEqual(self.calls, [["--json", "--vault-root", "VAULT"]])

    def test_small_changes_apply_against_the_checked_file_count(self):
        result = self.run_import(planned(2, 1, 1), APPLIED)
        self.assertEqual([result[k] for k in ("status", "new", "changed", "removed")], ["imported", 2, 1, 1])
        self.assertEqual(self.calls[1], ["--json", "--vault-root", "VAULT", "--apply", "--expected-files", "9"])

    def test_an_interrupted_import_is_finished(self):
        self.assertEqual(self.run_import(planned(pending="active"), APPLIED)["status"], "imported")

    def test_limits_stop_before_applying_unless_allowed(self):
        self.assertEqual(self.run_import(planned(30, 10, 10), APPLIED)["status"], "imported")
        for plan in (planned(30, 11), planned(deleted=11)):
            self.assertEqual(self.run_import(plan)["status"], "review")
            self.assertEqual(len(self.calls), 1)
            self.assertEqual(self.run_import(plan, APPLIED, allow_large=True)["status"], "imported")

    def test_failures_are_reported_not_raised(self):
        held = {"status": "error", "error": "store_open_failed:HippoLockHeldError:held"}
        self.assertEqual(self.run_import(planned(1), held)["status"], "busy")
        for replies in (({"status": "error", "error": "vault_missing"},), (RuntimeError("boom"),),
                        (planned(1), {"status": "error", "error": "expected_file_count_mismatch:8!=9"})):
            result = self.run_import(*replies)
            self.assertEqual(result["status"], "error")
            self.assertTrue(result["error"])

    def test_uses_the_folder_of_the_last_import_not_a_default(self):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.dict("os.environ", {"IAI_MCP_STORE": tmp, "ORION_VAULT_ROOT": "elsewhere"}):
            self.assertIn("first import by hand", auto.start_import()["error"])
            state = Path(tmp) / "orion" / "vault-markdown-ingest-state.json"
            state.parent.mkdir()
            state.write_text(json.dumps({"vault_root": "the-imported-folder"}))
            self.assertEqual(auto._imported_vault(), "the-imported-folder")
            state.write_text("{}")
            self.assertEqual(auto.start_import()["status"], "error")

    def test_output_is_one_line_without_note_names(self):
        out = io.StringIO()
        with mock.patch.object(auto.ingest, "main", lambda argv: print(json.dumps(planned(41)))), \
                mock.patch.object(auto, "_imported_vault", return_value="VAULT"), \
                contextlib.redirect_stdout(out):
            self.assertEqual(auto.main([]), 1)
        self.assertEqual(len(out.getvalue().splitlines()), 1)
        self.assertNotIn(".md", out.getvalue())


if __name__ == "__main__":
    unittest.main()
