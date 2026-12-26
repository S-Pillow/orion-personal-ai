"""Exercise the pinned, patched Hermes source with synthetic data and no server.

Run with the candidate PM Python, -I -B, and the staged source path.
"""
import asyncio
import hashlib
import json
import os
import re
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch


# Hermes release commit -> Orion's reviewed patch for it.
PATCHES = {
    "3158e0779add50282a6fa69e16e4eb2a26a9a623": "v1.0.4-orion.patch",
    "4f19896848cf7d09d934ec99c12f1c2e6c7de6ec": "v1.1.1-orion.patch",
}


def verify_source(root):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args])

    pin = git("rev-parse", "HEAD").decode().strip()
    if pin not in PATCHES:
        raise ValueError("Wrong Hermes commit")
    expected = Path(__file__).resolve().with_name(PATCHES[pin]).read_bytes()
    # A reverse check alone can pass with unrelated local edits. Compare all
    # tracked changes plus the new classifier using an isolated temporary index.
    with tempfile.TemporaryDirectory() as tmp:
        with patch.dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index")):
            git("read-tree", "HEAD")
            git("add", "-N", "cron/error_classification.py")
            if git("diff", "--full-index", "--no-ext-diff") != expected:
                raise ValueError("Unexpected Hermes delta")
            if git("ls-files", "--others", "--exclude-standard"):
                raise ValueError("Untracked candidate files")
    print("Verified", pin, hashlib.sha256(expected).hexdigest())
    return pin


def check_scheduler(home):
    from cron import executions, jobs
    from agent.monitoring.cron_health import classify_cron_error

    path = home / "cron/jobs.json"
    assert jobs._current_cron_store().jobs_file == path
    path.parent.mkdir(exist_ok=True)
    original = b'\xef\xbb\xbf[\r\n]\r\n'
    path.write_bytes(original)
    with patch.object(jobs, "_preserve_jobs_bytes_before_repair", side_effect=OSError), \
            patch.object(jobs, "save_jobs") as save:
        jobs.load_jobs()
        save.assert_not_called()
    assert path.read_bytes() == original
    assert jobs.load_jobs() == []
    backup, = (path.parent / "recovery").glob("*.original")
    assert backup.read_bytes() == original
    assert json.loads(path.read_bytes())["jobs"] == []
    assert classify_cron_error("HTTP 4015") == "unknown"

    def claim():
        return executions.create_execution("probe", source="direct")["id"]

    db = path.parent / "executions.db"
    executions.EXECUTIONS_FILE = db
    failed, ok, unknown = claim(), claim(), claim()
    executions.finish_execution(failed, success=False, error="network timeout")
    executions.finish_execution(ok, success=True)
    assert executions.give_up_execution(unknown, reason="owner exited")
    dead, swept = claim(), claim()
    with closing(sqlite3.connect(db)) as conn:
        def result(key):
            return conn.execute("SELECT status,error_class FROM executions WHERE id=?", (key,)).fetchone()
        assert result(failed) == ("failed", "timeout")
        assert result(ok) == ("completed", None)
        conn.execute("UPDATE executions SET process_id='old' WHERE id IN (?, ?)", (dead, swept))
        conn.commit()
        with patch.object(executions, "_owner_is_live", return_value=False):
            assert executions.terminalize_dead_owner(dead, reason="owner exited")
            assert executions.recover_interrupted_executions() == 1
        assert result(dead) == result(swept) == ("unknown", "interrupted")
        assert result(unknown) == ("unknown", "interrupted")
        executions.recover_receipted_execution(unknown, "probe", success=False, error="HTTP 429")
        assert result(unknown) == ("failed", "rate_limited")
        assert executions.finish_execution(ok, success=False, error="HTTP 401") is None
        assert result(ok) == ("completed", None)
    print("PASS scheduler preservation, failed backup, terminal evidence and receipt")


async def check_api(home):
    from aiohttp.test_utils import make_mocked_request
    from gateway.platforms import api_server as api
    from gateway.config import PlatformConfig
    from speech.voice import mode
    from tools import tts_tool

    primary, companion = secrets.token_hex(32), secrets.token_hex(32)
    profile = home / "profiles/companion"
    profile.mkdir(parents=True, exist_ok=True)
    (profile / ".env").write_text("API_SERVER_KEY=" + companion + "\n")
    adapter = api.APIServerAdapter(PlatformConfig(enabled=True, extra={"key": primary}))
    try:
        await check_routes(home, adapter, primary, companion, make_mocked_request, mode, tts_tool)
    finally:
        await adapter.disconnect()


async def check_routes(home, adapter, primary, companion, make_mocked_request, mode, tts_tool):
    adapter.gateway_runner = SimpleNamespace(config=SimpleNamespace(multiplex_profiles=True))
    middleware = adapter._make_profile_prefix_middleware()
    routes = {(m, p): fn for m, p, fn in adapter._http_route_table()}

    async def request(route, key, body, name="companion"):
        path = "/api/audio/" + route
        req = make_mocked_request("POST", f"/p/{name}" + path if name else path,
                                  match_info={"profile": name} if name else {},
                                  headers={"Authorization": "Bearer " + key})
        req.json = AsyncMock(return_value=body)
        return await middleware(req, routes["POST", path])

    sample = {"data_url": "data:audio/wav;base64,YWJj"}
    audio = home / "sample.wav"
    audio.write_bytes(b"abc")
    with patch.object(mode, "transcribe_recording", return_value={"success": True, "transcript": "ok"}) as stt, \
            patch.object(tts_tool, "text_to_speech_tool", return_value={"success": True, "file_path": str(audio)}) as tts:
        assert (await request("transcribe", primary, sample)).status == 401
        assert (await request("transcribe", companion, sample, "")).status == 401
        assert (await request("speak", companion, {"text": "ok"}, "missing")).status == 404
        assert (await request("speak", primary, {"text": "ok"})).status == 401
        assert (await request("speak", companion, {"text": "a" * 4001})).status == 413
        assert (await request("transcribe", companion, {"data_url": "data:audio/wav;base64,!"})).status == 400
        stt.assert_not_called()
        tts.assert_not_called()
        response = await request("transcribe", companion, sample)
        assert response.status == 200 and json.loads(response.body)["transcript"] == "ok"
        stt.assert_called_once()
        assert not Path(stt.call_args.args[0]).exists()
        response = await request("speak", companion, {"text": "ok"})
        assert response.status == 200 and json.loads(response.body)["data_url"] == sample["data_url"]
        tts.assert_called_once_with(text="ok")
    print("PASS profile routing, distinct keys, bounded relay with stubbed speech")


async def check_reminders(home, root, head):
    """Drive the HUD's reminder adapter through this Hermes version's own job routes."""
    from datetime import datetime, timedelta, timezone
    from aiohttp.test_utils import make_mocked_request
    from cron import executions, jobs
    from gateway.config import PlatformConfig
    from gateway.platforms import api_server as api
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "hud"))
    import reminder_adapter as hud

    # The HUD must accept exactly this patched source and nothing else.
    for relative, digest in hud.QUALIFIED_RELEASES[head]["sources"].items():
        assert hashlib.sha256((root / relative).read_bytes()).hexdigest() == digest, relative
    executions.EXECUTIONS_FILE = None
    key = secrets.token_hex(32)
    server = api.APIServerAdapter(PlatformConfig(enabled=True, extra={"key": key}))
    routes = [(m, re.compile(re.sub(r"\\{(\w+)\\}", r"(?P<\1>[^/]+)", re.escape(p)) + "$"), fn)
              for m, p, fn in server._http_route_table()]
    loop = asyncio.get_running_loop()

    async def send(method, path, body):
        for verb, pattern, handler in routes:
            match = pattern.match(path.split("?")[0])
            if verb == method and match:
                req = make_mocked_request(method, path, match_info=match.groupdict(),
                                          headers={"Authorization": "Bearer " + key})
                req.json = AsyncMock(return_value=body)
                reply = await handler(req)
                return reply.status, reply.content_type, reply.body
        raise AssertionError("no route: " + path)

    def request(method, path, body=None):
        return asyncio.run_coroutine_threadsafe(send(method, path, body), loop).result(30)

    def exercise():
        client = hud.CompanionJobs(request, home, "123456789012345678")
        adapter = hud.ReminderAdapter(
            cronjob_fn=client, latest_executions_fn=client.latest, list_executions_fn=client.history,
            cron_output_dir_fn=lambda: home / "cron/output",
            hermes_head=head, hermes_version=hud.QUALIFIED_RELEASES[head]["version"])

        def create(title, schedule):
            return adapter.create_reminder({"title": title, "message": "synthetic", "schedule": schedule})["id"]

        def shown():
            return {r["title"]: r for r in adapter.list_reminders()["reminders"]}

        assert shown() == {}
        repeat, late, done = create("repeat", "every 30m"), create("late", "in 30m"), create("done", "in 30m")
        assert set(shown()) == {"repeat", "late", "done"}
        assert adapter.pause_reminder(repeat)["state"] == "paused"
        assert adapter.resume_reminder(repeat)["state"] == "scheduled"

        # One that came due while Orion was off, and one that ran.
        rows = jobs.load_jobs()
        past = (datetime.now(timezone.utc) - timedelta(minutes=15)).isoformat()
        for row in rows:
            if row["id"] == late:
                row["next_run_at"] = row["schedule"]["run_at"] = past
        jobs.save_jobs(rows)
        assert not jobs.get_due_jobs()
        run = executions.create_execution(done, source="scheduled")["id"]
        executions.mark_execution_running(run)
        executions.finish_execution(run, success=True, delivery_outcome="delivered")
        jobs.mark_job_run(done, True, execution_id=run)

        view = shown()
        assert view["late"]["attention"] == "missed" and not view["late"]["mutable"], view
        assert view["done"]["state"] == "completed" and not view["done"]["mutable"], view
        assert view["done"]["last_run_outcome"] == "completed", view
        assert adapter.reminder_runs(late)["runs"][0]["status"] == "missed"
        assert adapter.reminder_runs(done)["runs"][0]["delivery_outcome"] == "delivered"
        assert adapter.cancel_reminder(repeat)["state"] == "cancelled"
        assert "repeat" not in shown()

    try:
        await asyncio.to_thread(exercise)
    finally:
        await server.disconnect()
    print("PASS HUD reminders: create, pause, resume, missed, completed, history, cancel")


def main():
    if not __debug__ or not sys.flags.isolated:
        raise RuntimeError("Use -I without optimization")
    root = Path(sys.argv[1]).resolve(strict=True)
    head = verify_source(root)
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        keep = {"SYSTEMROOT", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "SYSTEMDRIVE"}
        env = {k: v for k, v in os.environ.items() if k.upper() in keep}
        env.update(dict.fromkeys(("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA",
                                  "HERMES_HOME", "TEMP", "TMP"), str(home)))
        env.update(HERMES_DISABLE_LAZY_INSTALLS="1", HF_HUB_OFFLINE="1")
        with patch.dict(os.environ, env, clear=True):
            sys.path.insert(0, str(root))
            from hermes_constants import get_hermes_home
            from agent import shell_hooks
            from agent.turn_context import compose_user_api_content
            assert get_hermes_home().resolve() == home
            context = "[iai-mcp memory] café 漢字"
            hook = home / "hook.py"
            hook.write_text(
                "import json, sys\n"
                "p = json.load(sys.stdin)\n"
                "ok = (p['hook_event_name'], p['session_id'], p['extra']['is_first_turn'],\n"
                "      p['extra']['user_message']) == ('pre_llm_call', 's1', True, 'probe') and p['profile']\n"
                f"print(json.dumps({{'context': {ascii(context)} if ok else 'wrong payload'}}))\n",
                encoding="utf-8")
            command = subprocess.list2cmdline([sys.executable, str(hook)])
            spec, = shell_hooks.iter_configured_hooks({"hooks": {"pre_llm_call": [{"command": command}]}})
            reply = shell_hooks.run_once(spec, {"session_id": "s1", "is_first_turn": True, "user_message": "probe"})
            assert context in compose_user_api_content("probe", "", reply["parsed"]["context"]), reply
            # The approval file the live 1.0.4 profile already has must carry over.
            (home / shell_hooks.ALLOWLIST_FILENAME).write_text(json.dumps({"approvals": [
                {"event": "pre_llm_call", "command": command, "approved_at": "2026-12-18T00:00:00Z",
                 "script_mtime_at_approval": None}]}), encoding="utf-8")
            assert ("pre_llm_call", command) in shell_hooks.allowlisted_pairs()
            print("PASS hook payload, UTF-8 context and approval")
            check_scheduler(home)
            asyncio.run(check_api(home))
            asyncio.run(check_reminders(home, root, head))


if __name__ == "__main__":
    main()
