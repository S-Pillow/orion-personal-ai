"""Independent Windows parked recall check. Synthetic temporary encrypted store only."""
import asyncio
import hashlib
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
    hook = profile / "agent-hooks/iai-mcp-hermes-recall.py"
    assert hashlib.sha256(hook.read_bytes()).hexdigest().upper() in {
        "D3F862A0F975492D94BDAAFC859A2D5FE174E8E6EA7898C18C4053348DB6966D",
        "1F29187B1860D1D9E49559ADA4CD9AD06C9A5319962C3A8C70ABC38592F664A2",
    }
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
                        "--fixture", str(home), str(hook)], env=env, cwd=home, timeout=100, check=True)


async def run(home, hook):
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

    def delivered(cue, first):
        payload = {"hook_event_name": "pre_llm_call", "profile": "companion",
                   "session_id": "unseen", "extra": {"user_message": cue, "is_first_turn": first}}
        child = subprocess.run([sys.executable, "-I", "-B", str(hook)],
                               input=json.dumps(payload).encode(), capture_output=True,
                               timeout=32, check=True)
        return json.loads(child.stdout)["context"] if child.stdout.strip() else ""

    # Test only the installed wrapper's native fallback function. No MCP
    # startup, auto-heal or heartbeat is allowed in this independent cycle.
    pkg = Path(sys.prefix) / "Lib/site-packages/iai_mcp"
    wrapper = (pkg / "_wrapper/index.js").read_bytes()
    assert hashlib.sha256(wrapper).hexdigest() in {
        "9c0bc17a4ddc9b4a9c406cd79d31c355f052a05a6c1e54d31ff9f20db113c720",
        "68894bb3255fa3408706c96595e57910056242cae4e156ff86c6651a8522b4cc",
    }
    source = wrapper.decode()
    start = source.index("async function runDirectRecall(")
    direct = source[start:source.index("\n}", start) + 2]
    program = """
import {spawn} from 'node:child_process';
import {homedir} from 'node:os';
if (homedir() !== process.cwd()) throw Error('home mismatch');
const ERR_EMBEDDER_REFUSAL = -32011;
""" + direct + """
const result = await runDirectRecall({cue: process.argv[2], limit: 2});
console.log(JSON.stringify(result));
"""
    node = hook.parents[3] / "node/node.exe"
    env = dict(os.environ, IAI_MCP_CLI=str(Path(sys.executable).with_name("iai.exe")))
    later = []
    for cue, marker, _ in cases:
        probe = subprocess.run([str(Path(sys.executable).with_name("iai.exe")),
                                "recall", cue, "--limit", "2", "--json"],
                               capture_output=True, timeout=25, check=True)
        result = json.loads(probe.stdout)
        rows = result["hits"]
        source = result["_source"]
        first = bool(rows) and marker in rows[0]["literal_surface"]
        print("Recall", source, "hits", len(rows), "expected first", first, flush=True)
        child = subprocess.run([str(node), "--input-type=module", "-", cue],
                               input=program.encode(), env=env, capture_output=True,
                               timeout=14, check=True)
        fallback = json.loads(child.stdout)
        assert fallback and marker in fallback["hits"][0]["literal_surface"]
        print("Wrapper fallback", fallback["_source"], "expected first True", flush=True)
        assert delivered(cue, True) == "[iai-mcp memory: UNAVAILABLE]"
        later.append(delivered(cue, False))
        assert fsm.current_state == State.HIBERNATION
        assert lifecycle_state_path().read_bytes() == before
        assert not any((root / name).exists() for name in (".daemon.port", ".daemon.token", "wake.signal"))
        assert first and source == "daemon-down-full"
    assert later[0] == later[1]
    print("Same cues via installed hook: first unavailable, later identical. Lifecycle unchanged.")


if __name__ == "__main__":
    if os.name != "nt" or not __debug__ or not sys.flags.isolated:
        raise RuntimeError("Use Windows Python -I without optimization")
    if sys.argv[1] == "--fixture":
        asyncio.run(run(Path(sys.argv[2]), Path(sys.argv[3])))
    else:
        launch(Path(sys.argv[1]).resolve(strict=True))
