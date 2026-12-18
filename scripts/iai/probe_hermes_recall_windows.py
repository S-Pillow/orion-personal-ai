"""Observe the pinned iai 3.3.0 hook against synthetic Windows cache/IPC paths.

Pass the COMPANION home. No live port, model, task or store is required.
This describes the current behavior. It is not a desired-behavior contract.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def check_file(path, *expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() not in {v.lower() for v in expected}:
        raise ValueError("Unreviewed adapter or IPC implementation")


def main():
    if os.name != "nt" or not sys.flags.isolated or not __debug__:
        raise RuntimeError("Use Windows Python -I without optimization")
    profile = Path(sys.argv[1]).resolve(strict=True)
    hook = profile / "agent-hooks/iai-mcp-hermes-recall.py"
    venv = profile / "iai/venv"
    package = venv / "Lib/site-packages/iai_mcp"
    check_file(hook, "D3F862A0F975492D94BDAAFC859A2D5FE174E8E6EA7898C18C4053348DB6966D",
               "1F29187B1860D1D9E49559ADA4CD9AD06C9A5319962C3A8C70ABC38592F664A2")
    check_file(package / "_ipc.py", "3122E681BEB042A595F853674A6F8977B7FF88B226E33AF5BDBFCF9C554ADD80")
    check_file(package / "cli/_capture.py", "CA8F0D1C7B9C18D1427EBA6FB27359AE833B759A4ABAE7912825C938FA29DCBC")
    check_file(package / "cli/__init__.py", "03618E1EDA819BECD90F28DD2BFAC29970EDB322ABD984D87D0B752CF4CD50D8")
    with tempfile.TemporaryDirectory() as tmp:
        # Windows IPC reads <socket>.port. Isolate both that path and Path.home().
        root = Path(tmp).resolve()
        store = root / ".iai-mcp"
        store.mkdir()
        socket = store / "missing"
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "PATH")}
        env.update(dict.fromkeys(("USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA",
                                  "TEMP", "TMP"), str(root)))
        env.update(IAI_MCP_STORE=str(store), IAI_DAEMON_SOCKET_PATH=str(socket),
                   PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")

        def run(first, question):
            payload = {"hook_event_name": "pre_llm_call", "profile": "companion",
                       "session_id": "probe", "extra": {"is_first_turn": first,
                                                        "user_message": question}}
            result = subprocess.run(
                [str(venv / "Scripts/python.exe"), "-I", "-B", str(hook)],
                cwd=root, env=env, input=json.dumps(payload).encode(),
                capture_output=True, timeout=35, check=True,
            )
            assert not Path(str(socket) + ".port").exists()
            if not result.stdout.strip():
                return ""
            return json.loads(result.stdout)["context"]

        marker = "[iai-mcp memory: UNAVAILABLE]"
        assert run(True, "violet") == marker
        (store / ".session-start-payload.cached.md").write_text("synthetic", encoding="utf-8")
        assert run(True, "violet") == marker
        print("First turn without IPC: UNAVAILABLE with and without a session cache")
        assert not run(False, "violet")
        pack = store / ".next-turn-pack.probe.cached.md"
        pack.write_text("synthetic café", encoding="utf-8")
        answer = run(False, "violet")
        assert "synthetic café" in answer and answer == run(False, "indigo")
        (store / ".next-turn-pack.probe.state.json").write_text(
            json.dumps({"session_id": "other"}), encoding="utf-8")
        assert not run(False, "violet")
        print("Later turn: cache-only, unchanged across cues, rejected mismatched session")


if __name__ == "__main__":
    main()
