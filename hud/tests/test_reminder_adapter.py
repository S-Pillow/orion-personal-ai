from __future__ import annotations

import hashlib
import sqlite3
import json
import sys
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory


HUD_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HUD_ROOT))

from reminder_adapter import (  # noqa: E402
    REMINDER_DELIVERY_TARGET,
    ReminderAdapter,
    ReminderAdapterUnavailable,
    ReminderContractError,
    ReminderInputError,
    ReminderNotFound,
    CompanionJobs,
    configured_channel,
    QUALIFIED_RELEASES,
    read_git_head,
    validate_hermes_compatibility,
)

EXPECTED_HERMES_HEAD = "4f19896848cf7d09d934ec99c12f1c2e6c7de6ec"
EXPECTED_HERMES_VERSION = "1.1.1"
from reminder_projection import (  # noqa: E402
    ORION_REMINDER_PREFIX,
    ReminderProjectionError,
)


class FakeCron:
    def __init__(self):
        self.calls = []
        self.jobs = {
            "foreign": {
                "job_id": "foreign",
                "name": "Foreign Hermes job",
                "schedule": "every 1h",
                "next_run_at": "2026-10-05T13:00:00+00:00",
                "last_run_at": None,
                "last_status": None,
                "enabled": True,
                "state": "scheduled",
            }
        }
        self.counter = 0

    def __call__(self, *, action, **kwargs):
        self.calls.append((action, dict(kwargs)))

        if action == "list":
            return json.dumps({
                "success": True,
                "gateway_running": True,
                "count": len(self.jobs),
                "jobs": list(self.jobs.values()),
            })

        if action == "create":
            self.counter += 1
            job_id = f"orion_{self.counter}"
            job = {
                "job_id": job_id,
                "name": kwargs["name"],
                "prompt_preview": kwargs["prompt"][:100],
                "schedule": kwargs["schedule"],
                "deliver": kwargs["deliver"],
                "next_run_at": "2026-10-05T14:00:00+00:00",
                "last_run_at": None,
                "last_status": None,
                "enabled": True,
                "state": "scheduled",
            }
            self.jobs[job_id] = job
            return json.dumps({
                "success": True,
                "job_id": job_id,
                "job": job,
            })

        job_id = kwargs.get("job_id")
        job = self.jobs.get(job_id)
        if not job:
            return json.dumps({
                "success": False,
                "error": f"Job with ID or name '{job_id}' not found.",
            })

        if action == "pause":
            job["enabled"] = False
            job["state"] = "paused"
            return json.dumps({"success": True, "job": dict(job)})

        if action == "resume":
            job["enabled"] = True
            job["state"] = "scheduled"
            return json.dumps({"success": True, "job": dict(job)})

        if action == "remove":
            removed = self.jobs.pop(job_id)
            return json.dumps({
                "success": True,
                "removed_job": {
                    "id": job_id,
                    "name": removed["name"],
                    "schedule": removed["schedule"],
                },
            })

        raise AssertionError(f"unexpected fake action: {action}")


class ReminderAdapterTests(unittest.TestCase):
    def setUp(self):
        self.cron = FakeCron()
        self.output_tmp = TemporaryDirectory()
        self.addCleanup(self.output_tmp.cleanup)
        self.output_root = Path(self.output_tmp.name) / "cron-output"
        self.output_root.mkdir(parents=True)
        self.execution_rows = {
            "orion_1": [{
                "id": "exec_1",
                "job_id": "orion_1",
                "status": "completed",
                "scheduled_at": "2026-10-05T14:00:00+00:00",
                "claimed_at": "2026-10-05T14:00:01+00:00",
                "started_at": "2026-10-05T14:00:02+00:00",
                "finished_at": "2026-10-05T14:00:03+00:00",
                "delivery_outcome": "delivered",
                "error_class": None,
            }]
        }

        def latest(ids):
            result = {}
            for job_id in ids:
                rows = self.execution_rows.get(job_id, [])
                if rows:
                    result[job_id] = rows[0]
            return result

        def history(*, job_id=None, limit=50, **_kwargs):
            return list(self.execution_rows.get(job_id, []))[:limit]

        self.adapter = ReminderAdapter(
            cronjob_fn=self.cron,
            latest_executions_fn=latest,
            list_executions_fn=history,
            cron_output_dir_fn=lambda: self.output_root,
            hermes_head=EXPECTED_HERMES_HEAD,
            hermes_version=EXPECTED_HERMES_VERSION,
        )

    def create(self):
        return self.adapter.create_reminder({
            "title": "Water plants",
            "message": "Please remind me to water the plants.",
            "schedule": "30m",
        })

    def write_missed_diagnostic(
        self,
        *,
        job_id="retired_1",
        title="Missed dentist",
        scheduled_at="2026-10-05T14:00:00+00:00",
        removed_at="2026-10-05T14:03:00+00:00",
    ):
        directory = self.output_root / job_id
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "2026-10-05_14-03-00.md"
        path.write_text(
            "# Cron job removed before firing (run time outside grace window)\n\n"
            f"- job id: {job_id}\n"
            f"- name: {ORION_REMINDER_PREFIX}{title}\n"
            f"- scheduled run time: {scheduled_at}\n"
            "- grace window: 120s\n"
            f"- removed at: {removed_at}\n\n"
            "This one-shot was retired without firing.\n",
            encoding="utf-8",
        )
        return path

    def test_list_hides_unrelated_hermes_jobs(self):
        result = self.adapter.list_reminders()
        self.assertEqual(result["count"], 0)

    def test_retired_missed_oneshot_reconstructed_in_list(self):
        self.write_missed_diagnostic()

        result = self.adapter.list_reminders()

        self.assertEqual(result["count"], 1)
        reminder = result["reminders"][0]
        self.assertEqual(reminder["id"], "retired_1")
        self.assertEqual(reminder["title"], "Missed dentist")
        self.assertEqual(reminder["state"], "missed")
        self.assertEqual(reminder["attention"], "missed")
        self.assertFalse(reminder["enabled"])
        self.assertFalse(reminder["mutable"])
        self.assertEqual(
            reminder["retired_at"],
            "2026-10-05T14:03:00+00:00",
        )

    def test_retired_missed_oneshot_get_is_read_only(self):
        self.write_missed_diagnostic(job_id="retired_2")

        reminder = self.adapter.get_reminder("retired_2")
        self.assertEqual(reminder["state"], "missed")
        self.assertFalse(reminder["mutable"])

        with self.assertRaises(ReminderNotFound):
            self.adapter.pause_reminder("retired_2")
        self.assertNotIn(
            "pause",
            [action for action, _kwargs in self.cron.calls],
        )

    def test_retired_missed_oneshot_history_projects_durable_miss(self):
        self.write_missed_diagnostic(job_id="retired_3")

        history = self.adapter.reminder_runs("retired_3")

        self.assertEqual(history["count"], 1)
        run = history["runs"][0]
        self.assertEqual(run["job_id"], "retired_3")
        self.assertEqual(run["status"], "missed")
        self.assertEqual(run["error_class"], "missed_schedule")
        self.assertEqual(
            run["scheduled_at"],
            "2026-10-05T14:00:00+00:00",
        )
        self.assertEqual(
            run["finished_at"],
            "2026-10-05T14:03:00+00:00",
        )

    def test_active_job_wins_over_retired_diagnostic_duplicate(self):
        created = self.create()
        self.write_missed_diagnostic(
            job_id=created["id"],
            title="Old retired copy",
        )

        result = self.adapter.list_reminders()

        self.assertEqual(result["count"], 1)
        reminder = result["reminders"][0]
        self.assertEqual(reminder["id"], created["id"])
        self.assertEqual(reminder["title"], "Water plants")
        self.assertEqual(reminder["state"], "scheduled")
        self.assertNotEqual(reminder.get("mutable"), False)

    def test_create_uses_narrow_native_shape(self):
        reminder = self.create()
        self.assertEqual(reminder["title"], "Water plants")

        action, kwargs = self.cron.calls[-1]
        self.assertEqual(action, "create")
        self.assertEqual(
            set(kwargs),
            {"name", "prompt", "schedule", "deliver"},
        )
        self.assertTrue(
            kwargs["name"].startswith(ORION_REMINDER_PREFIX)
        )
        self.assertNotIn("script", kwargs)
        self.assertNotIn("provider", kwargs)
        self.assertNotIn("base_url", kwargs)
        self.assertNotIn("workdir", kwargs)

    def test_mutations_do_not_depend_on_post_mutation_execution_lookup(self):
        def fail_latest(_ids):
            raise AssertionError(
                "mutation response must not depend on execution-history lookup"
            )

        adapter = ReminderAdapter(
            cronjob_fn=self.cron,
            latest_executions_fn=fail_latest,
            list_executions_fn=lambda **_kwargs: [],
            hermes_head=EXPECTED_HERMES_HEAD,
            hermes_version=EXPECTED_HERMES_VERSION,
        )

        created = adapter.create_reminder({
            "title": "Water plants",
            "message": "Please remind me to water the plants.",
            "schedule": "30m",
        })
        paused = adapter.pause_reminder(created["id"])
        resumed = adapter.resume_reminder(created["id"])

        self.assertEqual(created["state"], "scheduled")
        self.assertEqual(paused["state"], "paused")
        self.assertEqual(resumed["state"], "scheduled")

    def test_post_mutation_projection_failure_does_not_retry_create(self):
        with patch(
            "reminder_adapter.project_reminder",
            side_effect=ReminderProjectionError("projection drift"),
        ):
            with self.assertRaises(ReminderContractError):
                self.create()

        create_calls = [
            action
            for action, _kwargs in self.cron.calls
            if action == "create"
        ]
        self.assertEqual(create_calls, ["create"])

    def test_unknown_create_fields_fail_closed(self):
        with self.assertRaises(ReminderInputError):
            self.adapter.create_reminder({
                "title": "Unsafe",
                "message": "hello",
                "schedule": "30m",
                "script": "do-something.ps1",
            })

        self.assertFalse(
            any(action == "create" for action, _ in self.cron.calls)
        )

    def test_create_pause_resume_cancel_roundtrip(self):
        created = self.create()
        job_id = created["id"]

        paused = self.adapter.pause_reminder(job_id)
        self.assertEqual(paused["state"], "paused")
        self.assertFalse(paused["enabled"])

        resumed = self.adapter.resume_reminder(job_id)
        self.assertEqual(resumed["state"], "scheduled")
        self.assertTrue(resumed["enabled"])

        cancelled = self.adapter.cancel_reminder(job_id)
        self.assertEqual(cancelled["state"], "cancelled")

        with self.assertRaises(ReminderNotFound):
            self.adapter.get_reminder(job_id)

    def test_one_shot_and_recurrence_are_unambiguous(self):
        self.create()
        self.assertEqual(self.cron.calls[-1][1]["schedule"], "in 30m")
        for schedule in ("in 20m", "every 2h"):
            self.adapter.create_reminder({"title": "test", "message": "demo", "schedule": schedule})
            self.assertEqual(self.cron.calls[-1][1]["schedule"], schedule)
        for schedule in ("every", "0m", "1m 2m", "* * * * *"):
            with self.assertRaises(ReminderInputError):
                self.adapter.create_reminder({"title": "test", "message": "demo", "schedule": schedule})

    def test_missed_retirement_prefers_actual_execution_id(self):
        self.write_missed_diagnostic(job_id="gone")
        self.execution_rows["gone"] = [{
            "job_id": "gone", "id": "run1", "scheduled_instant": "2026-10-05T14:00:00Z",
            "status": "missed", "error": "missed \u00d71 (private detail)",
        }]
        history = self.adapter.reminder_runs("gone")
        self.assertEqual(history["count"], 1)
        self.assertEqual(history["runs"][0]["id"], "run1")
        self.assertNotIn("private detail", repr(history))

    def test_version_mismatch_fails_closed(self):
        with self.assertRaises(ReminderAdapterUnavailable):
            ReminderAdapter(
                cronjob_fn=self.cron,
                latest_executions_fn=lambda _ids: {},
                list_executions_fn=lambda **_kwargs: [],
                hermes_head=EXPECTED_HERMES_HEAD,
                hermes_version="0.20.5",
            )

    def test_adapter_never_invokes_run(self):
        created = self.create()
        self.adapter.pause_reminder(created["id"])
        self.adapter.resume_reminder(created["id"])
        self.adapter.cancel_reminder(created["id"])

        actions = [action for action, _ in self.cron.calls]
        self.assertNotIn("run", actions)
        self.assertNotIn("run_now", actions)
        self.assertNotIn("trigger", actions)

    def test_completed_reminder_rejects_every_mutation_before_hermes(self):
        created = self.create()
        job = self.cron.jobs[created["id"]]
        # Hermes 1.0.4 _complete_job_record retires a fired one-shot in place.
        job.update(enabled=False, state="completed", next_run_at=None)

        listed = self.adapter.get_reminder(created["id"])
        self.assertEqual(listed["state"], "completed")
        self.assertFalse(listed["mutable"])

        before = len(self.cron.calls)
        for operation in (
            self.adapter.pause_reminder,
            self.adapter.resume_reminder,
            self.adapter.cancel_reminder,
        ):
            with self.assertRaises(ReminderInputError):
                operation(created["id"])

        sent = [action for action, _ in self.cron.calls[before:]]
        self.assertEqual(set(sent), {"list"})
        self.assertIn(created["id"], self.cron.jobs)

    def test_paused_reminder_remains_mutable(self):
        created = self.create()
        paused = self.adapter.pause_reminder(created["id"])
        self.assertTrue(paused["mutable"])
        self.assertTrue(self.adapter.get_reminder(created["id"])["mutable"])

    def test_foreign_job_cannot_be_mutated(self):
        with self.assertRaises(ReminderNotFound):
            self.adapter.pause_reminder("foreign")

        actions = [action for action, _ in self.cron.calls]
        self.assertNotIn("pause", actions)

    def test_history_is_exactly_job_correlated(self):
        created = self.create()
        job_id = created["id"]

        result = self.adapter.reminder_runs(job_id)
        self.assertEqual(result["reminder_id"], job_id)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["runs"][0]["id"], "exec_1")
        self.assertEqual(
            result["runs"][0]["delivery_outcome"],
            "delivered",
        )


    def test_create_rejects_mismatched_native_job_ids(self):
        original = self.adapter._cronjob

        def mismatch(*, action, **kwargs):
            payload = json.loads(original(action=action, **kwargs))
            if action == "create":
                payload["job_id"] = "different_job"
            return json.dumps(payload)

        self.adapter._cronjob = mismatch
        with self.assertRaises(ReminderContractError):
            self.create()

    def test_pause_rejects_mismatched_returned_job_id(self):
        created = self.create()
        original = self.adapter._cronjob

        def mismatch(*, action, **kwargs):
            payload = json.loads(original(action=action, **kwargs))
            if action == "pause" and isinstance(payload.get("job"), dict):
                payload["job"]["job_id"] = "different_job"
            return json.dumps(payload)

        self.adapter._cronjob = mismatch
        with self.assertRaises(ReminderContractError):
            self.adapter.pause_reminder(created["id"])

    def test_resume_rejects_mismatched_returned_job_id(self):
        created = self.create()
        original = self.adapter._cronjob

        def mismatch(*, action, **kwargs):
            payload = json.loads(original(action=action, **kwargs))
            if action == "resume" and isinstance(payload.get("job"), dict):
                payload["job"]["job_id"] = "different_job"
            return json.dumps(payload)

        self.adapter._cronjob = mismatch
        with self.assertRaises(ReminderContractError):
            self.adapter.resume_reminder(created["id"])


class ReminderCompatibilityGateTests(unittest.TestCase):
    def test_source_gate_and_each_individual_drift(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / ".git").mkdir()
            (root / ".git/HEAD").write_text(EXPECTED_HERMES_HEAD)
            stamp = root / "install-stamp.json"
            stamp.write_text(json.dumps({"baseVersion": EXPECTED_HERMES_VERSION, "commit": EXPECTED_HERMES_HEAD}))
            sources = QUALIFIED_RELEASES[EXPECTED_HERMES_HEAD]["sources"]
            paths = list(sources)
            for rel in paths:
                source = root / rel
                source.parent.mkdir(exist_ok=True, parents=True)
                source.write_bytes(rel.encode())
            with patch.dict(sources, {p: hashlib.sha256(p.encode()).hexdigest() for p in paths}):
                validate_hermes_compatibility(root)
                for rel in paths:
                    with self.subTest(rel=rel):
                        (root / rel).write_bytes(b"drift")
                        with self.assertRaises(ReminderAdapterUnavailable):
                            validate_hermes_compatibility(root)
                        (root / rel).write_bytes(rel.encode())
                stamp.write_text('{"baseVersion":"0.20.6"}')
                with self.assertRaises(ReminderAdapterUnavailable):
                    validate_hermes_compatibility(root)

    def test_each_qualified_release_is_accepted_only_as_itself(self):
        self.assertEqual({r["version"] for r in QUALIFIED_RELEASES.values()}, {"1.0.4", "1.1.1"})
        first, second = QUALIFIED_RELEASES
        self.assertEqual(set(QUALIFIED_RELEASES[first]["sources"]), set(QUALIFIED_RELEASES[second]["sources"]))
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / ".git").mkdir()
            for head, release in QUALIFIED_RELEASES.items():
                (root / ".git/HEAD").write_text(head)
                with patch.dict(release["sources"], clear=True):
                    for version in ("1.0.4", "1.1.0", "1.1.1"):
                        (root / "install-stamp.json").write_text(json.dumps({"baseVersion": version, "commit": head}))
                        if version == release["version"]:
                            self.assertEqual(validate_hermes_compatibility(root), (head, version))
                        else:
                            with self.assertRaises(ReminderAdapterUnavailable):
                                validate_hermes_compatibility(root)

    def test_read_only_ledger_filters_orders_and_reports_corruption(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "cron").mkdir()
            jobs = CompanionJobs(None, root)
            db = root / "cron/executions.db"
            self.assertEqual(jobs.history(job_id="a", limit=1), [])
            self.assertFalse(db.exists())
            con = sqlite3.connect(db)
            con.execute("CREATE TABLE executions(id,job_id,status,scheduled_instant,claimed_at,"
                        "started_at,finished_at,delivery_outcome,error_class,error)")
            for key, job, when in (("new","a","2026-10-02T04:00:00-05:00"),
                                   ("old","a","2026-10-02T05:00:00+00:00"),
                                   ("alien","b","2026-10-03T04:00:00+00:00")):
                con.execute("INSERT INTO executions(id,job_id,status,claimed_at) VALUES(?,?,?,?)",
                            (key, job, "completed", when))
            con.commit()
            con.close()
            before = db.read_bytes()
            self.assertEqual(jobs.latest(["a"])["a"]["id"], "new")
            self.assertEqual(len(jobs.history(job_id="a", limit=100)), 2)
            self.assertEqual(db.read_bytes(), before)
            db.write_bytes(b"corrupt")
            with self.assertRaises(ReminderAdapterUnavailable):
                jobs.history(job_id="a", limit=1)
            self.assertEqual(db.read_bytes(), b"corrupt")

    def test_destination_is_local_bounded_and_explicit(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp).resolve() / "Orion/operator/reminder-discord-channel.txt"
            path.parent.mkdir(parents=True)
            root = str(Path(tmp).resolve())
            self.assertEqual(configured_channel(root), "")
            for bad in (b"default", b"123456789012345678,1", b"0" * 18, b"2" * 23, b"\xff"):
                path.write_bytes(bad)
                self.assertEqual(configured_channel(root), "")
            path.write_bytes(b"123456789012345678\r\n")
            self.assertEqual(configured_channel(root), "123456789012345678")

    def test_unconfigured_delivery_and_non_allowlisted_actions_send_nothing(self):
        def forbidden(*a, **kw):
            self.fail("unexpected upstream request")
        jobs = CompanionJobs(forbidden, Path("."), "invalid")
        for action in ("create", "run", "edit", "trigger"):
            with self.assertRaises(ReminderInputError):
                jobs(action=action, job_id="abc")

    def test_profile_client_shape_and_delivery_privacy(self):
        requests = []
        channel = "123456789012345678"
        def request(method, path, *, body):
            requests.append((method, path))
            raw = {"name": ORION_REMINDER_PREFIX + "check", "id": "abc", "enabled": True,
                   "schedule": {"display": "once in 30m", "kind": "once"}, "prompt": "hidden",
                   "deliver": "discord:" + channel}
            if path == "/api/jobs":
                self.assertEqual(body["deliver"], raw["deliver"])
                self.assertEqual(body["schedule"], "in 30m")
            data = ({"jobs": [raw, {"name": "foreign"}]} if method == "GET" else
                    {"ok": True} if method == "DELETE" else {"job": raw})
            return 200, "application/json", json.dumps(data).encode()
        jobs = CompanionJobs(request, Path("."), channel)
        adapter = ReminderAdapter(cronjob_fn=jobs, latest_executions_fn=lambda ids: {},
                                  list_executions_fn=lambda **kw: [],
                                  hermes_head=EXPECTED_HERMES_HEAD, hermes_version=EXPECTED_HERMES_VERSION)
        item = adapter.create_reminder({"title": "check", "message": "hidden", "schedule": "30m"})
        result = adapter.list_reminders()
        self.assertEqual(result["count"], 1)
        self.assertNotIn(channel, repr((item, result)))
        self.assertNotIn("hidden", repr((item, result)))
        adapter.pause_reminder("abc")
        adapter.resume_reminder("abc")
        adapter.cancel_reminder("abc")
        self.assertEqual([pair for pair in requests if pair[0] != "GET"], [
            ("POST", "/api/jobs"), ("POST", "/api/jobs/abc/pause"),
            ("POST", "/api/jobs/abc/resume"), ("DELETE", "/api/jobs/abc"),
        ])
        self.assertTrue(all(path == "/api/jobs?include_disabled=true"
                            for method, path in requests if method == "GET"))

    def test_git_metadata_read_error_is_adapter_unavailable(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            git_dir = root / ".git"
            git_dir.mkdir()
            (git_dir / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
            ref = git_dir / "refs" / "heads" / "main"
            ref.parent.mkdir(parents=True)
            ref.write_text(EXPECTED_HERMES_HEAD + "\n", encoding="utf-8")
            self.assertEqual(read_git_head(root), EXPECTED_HERMES_HEAD)
            original = Path.read_text

            def fail_ref(path, *args, **kwargs):
                # Windows runners can spell TEMP with its short directory alias.
                if path.samefile(ref):
                    raise OSError("denied")
                return original(path, *args, **kwargs)

            with patch.object(Path, "read_text", autospec=True, side_effect=fail_ref):
                with self.assertRaisesRegex(ReminderAdapterUnavailable, "symbolic HEAD") as caught:
                    read_git_head(root)
                self.assertEqual(str(caught.exception.__cause__), "denied")


if __name__ == "__main__":
    unittest.main(verbosity=2)
