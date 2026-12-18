"""Unit tests for measurement boundaries. No iai import or real store."""
import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/iai/probe_mem_rank_windows.py"
spec = importlib.util.spec_from_file_location("rank_probe", SCRIPT)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class MeasurementTests(unittest.TestCase):
    def result(self, *texts):
        return dict(hits=[{"literal_surface": text} for text in texts],
                    budget_used=200, cue_mode="concept", exact_authority_used=False)

    def test_multiline_is_one_hit_and_all_matches_are_counted(self):
        reply = self.result("hello\n- another line", "no", "target", "target")
        data = probe.measure(reply, lambda _: "target", "target")
        self.assertEqual(data["positions"], [3, 4])
        self.assertTrue(data["in_first_three"])
        self.assertTrue(data["rendered"])

    def test_selection_and_rendering_are_distinct(self):
        reply = self.result("x" * 400 + "target")
        data = probe.measure(reply, lambda _: "x" * 400, "target")
        self.assertTrue(data["in_first_three"])
        self.assertFalse(data["rendered"])

    def test_quality_and_out_of_window_target(self):
        reply = self.result("one", "two", "three", "target")
        reply["_source"] = "cold-structural-degrade"
        data = probe.measure(reply, lambda _: "DEGRADED (cold structural)", "target")
        self.assertTrue(data["degraded"])
        self.assertEqual(data["source"], reply["_source"])
        self.assertFalse(data["in_first_three"])
        self.assertFalse(data["rendered"])

    def test_missing_target_and_failed_call_are_distinct(self):
        data = probe.measure(self.result("unrelated"), lambda _: "", "target")
        self.assertEqual(data["positions"], [])
        for reply in (self.result(), dict(self.result("target"), _degraded=True)):
            with self.assertRaises(ValueError):
                probe.measure(reply, lambda _: "", "target")

    def test_one_record_per_target_and_untruncated_cues(self):
        self.assertEqual(probe.CASES.keys(), probe.TARGETS.keys())
        self.assertEqual(len(probe.NEUTRAL), len(probe.RECORDS))
        for records in (probe.RECORDS, probe.NEUTRAL):
            for name, target in probe.TARGETS.items():
                self.assertEqual(sum(target in text for _, text in records), 1)
                self.assertLessEqual(len(probe.CASES[name]), 512)
        for name in ("bare", "full"):
            self.assertEqual(probe.CASES[name], probe.CASES[name + "_no_limit"])

    def test_follow_up_and_control_groups(self):
        self.assertEqual(len(probe.STYLE), len(probe.LONG))
        for corpus, expected in (("overlap", 27), ("neutral", 12), ("held_out", 16)):
            pairs = probe.cases_for(corpus)
            self.assertEqual(len(pairs), expected)
            for name, (cue, target) in pairs.items():
                self.assertEqual(sum(target in t for _, t in probe.CORPORA[corpus]), 1)
                self.assertLessEqual(len(cue), 512)
                if corpus != "held_out":
                    self.assertEqual((cue, target), (probe.CASES[name], probe.TARGETS[name]))

    def test_marker_stress_pairs(self):
        self.assertEqual(probe.cases_for("compact"), probe.cases_for("embedded"))
        self.assertEqual(probe.CORPORA["compact"][1:], probe.CORPORA["embedded"][1:])
        for name in ("compact", "embedded"):
            records = probe.CORPORA[name]
            self.assertEqual(len(records), 30)
            self.assertEqual(sum(probe.MARKER in t for _, t in records), 1)
            self.assertIn(probe.MARKER, records[0][1][:400])
            self.assertEqual(len(probe.cases_for(name)), 6)
