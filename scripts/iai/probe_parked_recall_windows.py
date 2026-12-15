"""Independent Windows parked recall check. Synthetic temporary encrypted store only."""
import asyncio
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile


def launch(profile):
    python = profile / "iai/venv/Scripts/python.exe"
    model = "models--BAAI--bge-small-en-v1.5"
    cache = Path.home() / ".cache/huggingface/hub" / model
    assert cache.is_dir()
    with tempfile.TemporaryDirectory(prefix="orion-parked-") as tmp:
        home = Path(tmp).resolve()
        root = home / ".iai-mcp"
        root.mkdir()
        hf = home / ".cache/huggingface"
        shutil.copytree(cache, hf / "hub" / model)
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "USERNAME")}
        env.update(dict.fromkeys(("HOME", "USERPROFILE", "TEMP", "TMP",
                                  "LOCALAPPDATA", "APPDATA"), str(home)))
        # Match the existing SQLite storage format. No personal key or data.
        env.update(LILLI_STORAGE_DRIVER="stdlib", IAI_MCP_STORE=str(root),
                   IAI_MCP_CRYPTO_PASSPHRASE=secrets.token_hex(32),
                   HF_HOME=str(hf), HF_HUB_OFFLINE="1", PYTHONUTF8="1",
                   PYTHONDONTWRITEBYTECODE="1", PATH=str(Path(env["SYSTEMROOT"]) / "System32"))
        subprocess.run([str(python), "-I", "-B", str(Path(__file__).resolve()),
                        "--fixture", str(home)], env=env, cwd=home, timeout=100, check=True)


async def run(home):
    root = home / ".iai-mcp"
    assert home.name.startswith("orion-parked-") and Path.home() == Path.cwd() == home
    assert root == Path(os.environ["IAI_MCP_STORE"]) and not list(root.iterdir())
    from iai_mcp import _ipc, __version__
    from iai_mcp.capture import capture_turn
    from iai_mcp.store import MemoryStore
    from iai_mcp.lifecycle import LifecycleEvent as Event, LifecycleStateMachine
    from iai_mcp.lifecycle_state import LifecycleState as State, lifecycle_state_path
    from iai_mcp.s2_coordinator import S2Coordinator
    assert __version__ == "3.3.0" and lifecycle_state_path().parent == root
    assert _ipc._port_file_path().parent == _ipc._token_file_path().parent == root
    cases = [
        ("telescope mirror alignment observatory", "ORBITFOIL",
         "The ORBITFOIL observatory uses a silver telescope mirror alignment gauge for stargazing."),
        ("sourdough bakery starter rye bread", "CRUSTFERN",
         "The CRUSTFERN bakery keeps a sourdough starter for baking fresh rye bread each morning."),
    ]
    with MemoryStore(path=root) as store:
        for cue, marker, text in cases:
            result = capture_turn(store, cue=cue, text=text, session_id="synthetic-" + marker)
            assert result["status"] == "inserted"
        fsm = LifecycleStateMachine(coordinator=S2Coordinator(store=store))
        assert await fsm.dispatch(Event.IDLE_5MIN) == State.DROWSY
        assert await fsm.dispatch(Event.IDLE_30MIN, sleep_eligible=True) == State.SLEEP
        assert await fsm.dispatch(Event.SLEEP_CYCLE_DONE, still_idle=True) == State.HIBERNATION
    print("Two synthetic records, independent HIBERNATION", flush=True)
    with (root / "hippo/brain.sqlite3").open("rb") as db:
        assert db.read(16) == b"SQLite format 3\0"
    before = lifecycle_state_path().read_bytes()
    for cue, marker, _ in cases:
        probe = subprocess.run([str(Path(sys.executable).with_name("iai.exe")),
                                "recall", cue, "--limit", "2", "--json"],
                               capture_output=True, timeout=25, check=True)
        result = json.loads(probe.stdout)
        rows = result["hits"]
        source = result["_source"]
        first = bool(rows) and marker in rows[0]["literal_surface"]
        print("Recall", source, "hits", len(rows), "expected first", first, flush=True)
        assert fsm.current_state == State.HIBERNATION
        assert lifecycle_state_path().read_bytes() == before
        assert not any((root / name).exists() for name in (".daemon.port", ".daemon.token", "wake.signal"))
        assert first and source == "daemon-down-full"


if __name__ == "__main__":
    if os.name != "nt" or not __debug__ or not sys.flags.isolated:
        raise RuntimeError("Use Windows Python -I without optimization")
    if sys.argv[1] == "--fixture":
        asyncio.run(run(Path(sys.argv[2])))
    else:
        launch(Path(sys.argv[1]).resolve(strict=True))
