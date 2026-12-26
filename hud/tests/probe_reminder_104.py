"""Exercise installed Hermes job handlers in a disposable, network-denied home."""
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock


def exercise():
    home = Path.cwd()
    if not (home.name.startswith("orion-hud-rem-") and Path.home() == home
            and Path(os.environ["HERMES_HOME"]).resolve() == home and not any(home.iterdir())):
        raise RuntimeError("fresh disposable home required")

    def deny_network(event, args):
        if event in {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto"}:
            raise RuntimeError("network forbidden")

    import asyncio
    # Windows creates an internal socket pair for the loop. Establish it
    # before denying all network calls and before importing any Hermes code.
    loop = asyncio.new_event_loop()
    sys.addaudithook(deny_network)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from reminder_adapter import CompanionJobs, ReminderAdapter, ReminderNotFound
    from gateway.platforms.api_server import APIServerAdapter
    from cron import jobs, executions

    assert jobs._current_cron_store().jobs_file.resolve() == home / "cron/jobs.json"
    assert executions.get_hermes_home().resolve() == home and not executions.EXECUTIONS_FILE
    api = object.__new__(APIServerAdapter)
    api._api_key = secrets.token_hex(32)

    def request(method, path, *, body):
        parts = path.split("?")[0].split("/")
        assert parts[1:3] == ["api", "jobs"]
        operation = {"GET": "list_jobs", "DELETE": "delete_job",
                     "POST": parts[-1] + "_job" if len(parts) == 5 else "create_job"}[method]
        assert operation in {"list_jobs", "create_job", "pause_job", "resume_job", "delete_job"}
        req = SimpleNamespace(
            method=method, path_qs=path, headers={"Authorization": "Bearer " + api._api_key},
            match_info={"job_id": parts[3]} if len(parts) > 3 else {},
            query={"include_disabled": "true"} if path.endswith("?include_disabled=true") else {},
            json=AsyncMock(return_value=body),
        )
        response = loop.run_until_complete(getattr(api, "_handle_" + operation)(req))
        assert response.status == 200, (operation, response.status)
        return response.status, response.content_type, response.body

    def reconnect():
        client = CompanionJobs(request, home, "100000000000000001")
        return ReminderAdapter(cronjob_fn=client, latest_executions_fn=client.latest,
                               list_executions_fn=client.history, cron_output_dir_fn=jobs.get_cron_output_dir,
                               hermes_head="3158e0779add50282a6fa69e16e4eb2a26a9a623", hermes_version="1.0.4")

    adapter = reconnect()
    spec = {"title": "Synthetic", "message": "Fixture only", "schedule": "30m"}
    once = adapter.create_reminder(spec)["id"]
    recurring = adapter.create_reminder(dict(spec, schedule="every 30m"))["id"]
    assert jobs.get_job(once)["schedule"]["kind"] == "once"
    assert jobs.get_job(recurring)["schedule"]["kind"] == "interval"
    assert not adapter.pause_reminder(recurring)["enabled"]
    assert not reconnect().get_reminder(recurring)["enabled"]
    assert adapter.resume_reminder(recurring)["enabled"]
    attempt = executions.create_execution(recurring, source="synthetic",
                                          scheduled_instant=jobs.get_job(recurring)["next_run_at"])
    executions.mark_execution_running(attempt["id"])
    executions.finish_execution(attempt["id"], success=True, delivery_outcome="failed")
    assert reconnect().get_reminder(recurring)["attention"] == "delivery_failed"
    assert adapter.cancel_reminder(recurring)["state"] == "cancelled"
    rows = jobs.load_jobs()
    assert len(rows) == 1 and rows[0]["id"] == once
    past = (datetime.now(timezone.utc) - timedelta(minutes=20)).isoformat()
    rows[0]["catch_up"] = False
    rows[0]["next_run_at"] = rows[0]["schedule"]["run_at"] = past
    jobs.save_jobs(rows)
    assert not jobs.get_due_jobs()
    restored = reconnect()
    data = restored.list_reminders()
    assert data["count"] == 1 and data["reminders"][0]["mutable"] is False
    run = restored.reminder_runs(once)["runs"][0]
    assert run["id"] == executions.latest_execution(once)["id"]
    assert run["scheduled_at"] and run["status"] == "missed" and run["missed_count"] == 1
    try:
        restored.resume_reminder(once)
    except ReminderNotFound:
        pass
    else:
        raise AssertionError("retired reminder became mutable")
    loop.close()
    print("Native CRUD, schedule kinds, delivery failure and retired run recovery passed")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("assertions required")
    if sys.argv[1:] == ["--child"]:
        exercise()
    else:
        python = Path(sys.argv[1]).resolve(strict=True)
        with TemporaryDirectory(prefix="orion-hud-rem-") as tmp:
            env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "USERNAME")}
            env.update(dict.fromkeys(("HOME", "USERPROFILE", "TEMP", "TMP", "APPDATA",
                                      "LOCALAPPDATA", "HERMES_HOME"), str(Path(tmp).resolve())))
            env["PATH"] = str(Path(env["SYSTEMROOT"]) / "System32")
            subprocess.run([python, "-I", "-B", Path(__file__).resolve(), "--child"],
                           check=True, env=env, cwd=tmp, timeout=60)
