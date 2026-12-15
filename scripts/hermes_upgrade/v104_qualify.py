"""Exercise the pinned, patched Hermes source with synthetic data and no server.

Run with the candidate PM Python, -I -B, and the staged source path.
"""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch


PIN = "3158e0779add50282a6fa69e16e4eb2a26a9a623"
PATCH = Path(__file__).resolve().parents[2] / "compat/hermes/v1.0.4-orion.patch"


def verify_source(root):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(root), *args])

    if git("rev-parse", "HEAD").decode().strip() != PIN:
        raise ValueError("Wrong Hermes commit")
    # A reverse check alone can pass with unrelated local edits. Compare all
    # tracked changes plus the new classifier using an isolated temporary index.
    with tempfile.TemporaryDirectory() as tmp:
        with patch.dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index")):
            git("read-tree", "HEAD")
            git("add", "-N", "cron/error_classification.py")
            if git("diff", "--full-index", "--no-ext-diff") != PATCH.read_bytes():
                raise ValueError("Unexpected Hermes delta")
            if git("ls-files", "--others", "--exclude-standard"):
                raise ValueError("Untracked candidate files")
    print("Verified", PIN, hashlib.sha256(PATCH.read_bytes()).hexdigest())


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


def main():
    if not __debug__ or not sys.flags.isolated:
        raise RuntimeError("Use -I without optimization")
    root = Path(sys.argv[1]).resolve(strict=True)
    verify_source(root)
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
            from agent.shell_hooks import _parse_response
            from agent.turn_context import compose_user_api_content
            assert get_hermes_home().resolve() == home
            context = "[iai-mcp memory] café 漢字"
            reply = _parse_response("pre_llm_call", json.dumps({"context": context}))
            assert context in compose_user_api_content("probe", "", reply["context"])
            print("PASS synthetic UTF-8 hook composition")
            check_scheduler(home)
            asyncio.run(check_api(home))


if __name__ == "__main__":
    main()
