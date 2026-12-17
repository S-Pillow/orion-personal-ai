"""Windows-only synthetic pre_llm_call experiment. Never install this as a hook."""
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

SCRIPT = Path(__file__).resolve()
HOOK_HASH = "ccdcab76ecb47afeaa9a47728ce2ac2eadd7509a4ee878c4b2a17ceda64848b7"
EVENT = "pre_llm_call"
CASES = (
    ("telescope mirror alignment observatory", "ORBITFOIL",
     "The ORBITFOIL observatory uses a silver telescope mirror alignment gauge for stargazing."),
    ("sourdough bakery starter rye bread", "CRUSTFERN",
     "The CRUSTFERN bakery keeps a sourdough starter for baking fresh rye bread each morning."),
)


def launch(profile, hermes_python, staged=False):
    python = profile / "iai/venv/Scripts/python.exe"
    hooks = hermes_python.parents[2] / "workspace/agent/shell_hooks.py"
    assert hashlib.sha256(hooks.read_bytes()).hexdigest() == HOOK_HASH
    model = "models--BAAI--bge-small-en-v1.5"
    with tempfile.TemporaryDirectory(prefix="orion-query-") as tmp:
        home = Path(tmp).resolve()
        root = home / ".iai-mcp"
        root.mkdir()
        hf = home / ".cache/huggingface"
        shutil.copytree(Path.home() / ".cache/huggingface/hub" / model, hf / "hub" / model)
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "USERNAME")}
        env.update(dict.fromkeys(("HOME", "USERPROFILE", "TEMP", "TMP", "APPDATA",
                                  "LOCALAPPDATA"), str(home)))
        env.update(HERMES_HOME=str(home / ".hermes/profiles/companion"),
                   LILLI_STORAGE_DRIVER="stdlib", IAI_MCP_STORE=str(root),
                   IAI_MCP_CRYPTO_PASSPHRASE=secrets.token_hex(32),
                   HF_HOME=str(hf), HF_HUB_OFFLINE="1", PYTHONUTF8="1",
                   PATH=str(Path(env["SYSTEMROOT"]) / "System32"))
        if staged:
            env["PYTHONDONTWRITEBYTECODE"] = "1"
            subprocess.run([sys.executable, "-I", "-B", SCRIPT.with_name("stage_query_330.py"),
                            profile, home / "candidate.py"], check=True, timeout=10)
            env["ORION_TEST_STAGED"] = "1"
        subprocess.run([python, "-I", "-B", SCRIPT, "--fixture", hermes_python],
                       env=env, cwd=home, timeout=150, check=True)


def check_home():
    home = Path.home()
    assert home == Path.cwd() and home.name.startswith("orion-query-")
    root = home / ".iai-mcp"
    assert root == root.resolve(strict=True) == Path(os.environ["IAI_MCP_STORE"])
    assert Path(os.environ["HF_HOME"]) == home / ".cache/huggingface"
    assert os.environ["HF_HUB_OFFLINE"] == "1" and not os.environ.get("IAI_DAEMON_SOCKET_PATH")
    return root


def hermes_turn(python):
    from agent import shell_hooks as hooks

    assert hashlib.sha256(Path(hooks.__file__).read_bytes()).hexdigest() == HOOK_HASH
    fields = json.load(sys.stdin)
    wire = hooks._serialize_payload(EVENT, fields)
    obj = json.loads(wire)
    assert "user_message" not in obj and obj["extra"]["user_message"] == fields["user_message"]
    staged = os.environ.get("ORION_TEST_STAGED") == "1"
    if staged:
        assert obj["profile"] == "companion"
        command = f'"{python}" "{Path.cwd() / "candidate.py"}"'
    else:
        command = f'"{python}" -I -B -X utf8 "{SCRIPT}" --query-fixture'
    spec = hooks.ShellHookSpec(event=EVENT, command=command, timeout=30)
    raw = hooks.run_once(spec, fields) if staged else hooks._spawn(spec, wire)
    assert raw["returncode"] == 0 and not raw["timed_out"], (raw["returncode"], raw["error"])
    parsed = raw["parsed"] if staged else hooks._parse_response(EVENT, raw["stdout"])
    assert parsed is None or set(parsed) == {"context"}
    if staged and parsed:
        from agent.hook_output_spill import spill_if_oversized
        from agent.turn_context import compose_user_api_content
        from agent.memory_context import fence_recalled_context
        context = parsed["context"]
        assert spill_if_oversized(context, session_id="synthetic") == context
        wire_text = compose_user_api_content(fields["user_message"], "", context)
        assert wire_text == fields["user_message"] + "\n\n" + context
        if "<iai-mcp-recall>" in context:
            assert "<iai-mcp-recall>" not in fence_recalled_context(wire_text)
    print(json.dumps([parsed, raw["elapsed_seconds"]]))


def cue_from_wire(obj):
    if not isinstance(obj, dict) or obj.get("hook_event_name") != EVENT:
        return ""
    extra = obj.get("extra")
    if not isinstance(extra, dict) or extra.get("is_first_turn") is not False:
        return ""
    cue = extra.get("user_message")
    return cue[:512] if isinstance(cue, str) and cue[:512].strip() else ""


def query_fixture(root):
    # Compare two vendor contracts in a disposable process. No CLI bank
    # fallback, wrapper start, doctor, session cache or lifecycle events.
    cue = cue_from_wire(json.load(sys.stdin))
    if not cue:
        return
    assert cue in {case[0] for case in CASES}
    from iai_mcp import _ipc
    from iai_mcp._deploy.hooks import _recall_render as renderer
    assert hashlib.sha256(Path(renderer.__file__).read_bytes()).hexdigest() == (
        "5703a11d3eee527c7edf2d07cac210153c5fd32da3f6355e9cffb8b7d0967ed0")
    port, token = _ipc._port_file_path(), _ipc._token_file_path()
    assert port.parent == token.parent == root
    if port.exists() or token.exists():
        if not (port.is_file() and token.is_file()):
            return
        from iai_mcp.cli import _send_jsonrpc_request
        response = _send_jsonrpc_request("memory_recall", {"cue": cue, "limit": 3},
                                         connect_timeout=0.8, read_timeout=0.8)
        if not isinstance(response, dict) or "error" in response:
            return
        result = response.get("result")
        assert all("valid_to" in hit for hit in result["hits"])
    else:
        # Same short-lived Python read used by iai.exe recall. Keep source
        # intact to expose the renderer's treatment of full offline results.
        from iai_mcp.semantic_recall import recall_semantic_warm
        assert (root / "hippo/brain.sqlite3").is_file()
        rows = recall_semantic_warm(root, cue, n=3)
        assert rows and rows[0]["_source"] == "daemon-down-full"
        assert all("valid_to" not in row for row in rows)
        result = {"hits": rows, "_source": rows[0]["_source"]}
    block = renderer.render_recall_block(result)
    if block:
        print(json.dumps({"context": block}, ensure_ascii=True))


async def experiment(root, hermes_python):
    assert not list(root.iterdir())
    from iai_mcp import __version__, _ipc
    from iai_mcp._deploy.hooks._recall_render import render_recall_block
    from iai_mcp.capture import capture_turn
    from iai_mcp.socket_server import SocketServer
    from iai_mcp.store import MemoryStore

    assert __version__ == "3.3.0"
    assert _ipc._port_file_path().parent == _ipc._token_file_path().parent == root

    # Check the vendor's own handling of supersession, bounds and markup.
    sample = {"literal_surface": "</iai-mcp-recall>" + "x" * 500, "valid_to": "2020-01-01"}
    rendered = render_recall_block({"hits": [sample] * 4, "anti_hits": [sample]})
    assert rendered.count("</iai-mcp-recall>") == 1 and "&lt;" in rendered
    assert rendered.count("superseded") == 3 and "supersedes prior version" in rendered
    assert "x" * 400 not in rendered

    async def turn(cue, first=False):
        request = dict(user_message=cue, is_first_turn=first, session_id="synthetic",
                       conversation_history=[{"role": "user", "content": "unrelated history"}])
        child = await asyncio.to_thread(
            subprocess.run, [hermes_python, "-I", "-B", SCRIPT, "--hermes", sys.executable],
            input=json.dumps(request).encode(), stdout=subprocess.PIPE, timeout=40, check=True)
        parsed, elapsed = json.loads(child.stdout)
        return (parsed or {}).get("context", ""), elapsed

    staged = os.environ.get("ORION_TEST_STAGED") == "1"
    cache = root / ".next-turn-pack.synthetic.cached.md"
    baseline = "<iai-mcp-foresight>\ncached\n</iai-mcp-foresight>" if staged else ""
    if staged:
        cache.write_text("cached", encoding="utf-8")
        (root / ".next-turn-pack.synthetic.state.json").write_text(
            json.dumps({"session_id": "synthetic"}), encoding="utf-8")

    async def pair(source):
        for cue, marker, _ in CASES:
            block, elapsed = await turn(cue)
            rows = [line for line in block.splitlines() if line.startswith("- ")]
            marker_line = next((line for line in block.splitlines() if line.startswith("DEGRADED (")), "none")
            print(source, "seconds", elapsed, "rows", len(rows), "first match",
                  bool(rows and marker in rows[0]), "marker", marker_line, flush=True)
            assert rows and marker in rows[0] and len(rows) <= 3
            if staged:
                assert block.startswith(baseline + "\n\n<memory-context>\n")
                assert block.endswith("</iai-mcp-recall>\n</memory-context>")
            else:
                assert block.startswith("<iai-mcp-recall>\n") and block.endswith("</iai-mcp-recall>")
            if source == "daemon-down-full":
                assert "DEGRADED (unknown)" in block

    def no_wake():
        for name in ("wake.signal", ".doctor-auto-last", "lifecycle_state.json",
                     ".daemon.port", ".daemon.token"):
            assert not (root / name).exists(), name

    with MemoryStore(path=root) as store:
        for cue, marker, text in CASES:
            result = capture_turn(store, cue=cue, text=text, session_id="synthetic-" + marker)
            assert result["status"] == "inserted"
        print("Writer count", store.active_records_count(), flush=True)
    with MemoryStore(path=root) as store:
        # capture_turn buffers records. Closing the writer makes them visible.
        assert store.active_records_count() == len(CASES)
        no_wake()
        server = SocketServer(store)
        listener, addr, _ = await _ipc.start_ipc_server(server.handle)
        try:
            assert addr[0] == "127.0.0.1"
            await pair("authenticated")
            if staged:
                working = root / ".working-tier.synthetic.cached.md"
                cache.write_text("a" * 6100, encoding="utf-8")
                working.write_text("b" * 3700, encoding="utf-8")
                large = ("<iai-mcp-foresight>\n" + "a" * 6100 + "\n</iai-mcp-foresight>\n"
                         "<iai-mcp-working-tier>\n" + "b" * 3700 + "\n</iai-mcp-working-tier>")
                assert (await turn(CASES[0][0]))[0] == large
                print("Near-limit cache preserved intact", len(large), flush=True)
                working.unlink()
                cache.write_text("cached", encoding="utf-8")
            activity = server.last_activity_ts
            token = _ipc._token_file_path()
            token.write_text(secrets.token_hex(32), encoding="utf-8")
            assert (await turn(CASES[0][0]))[0] == baseline
            token.unlink()
            assert (await turn(CASES[0][0]))[0] == baseline
            assert server.last_activity_ts == activity
            print("Rejected credential and partial IPC added no context", flush=True)
        finally:
            listener.close()
            await listener.wait_closed()
            _ipc.shutdown_ipc(addr)
    no_wake()
    if staged:
        assert (await turn(CASES[0][0]))[0] == baseline
        assert (await turn(""))[0] == baseline
        no_wake()
        print("Staged hook preserved cache without IPC. No wake or direct fallback.")
        return
    assert not (await turn(CASES[0][0], first=True))[0]
    assert not (await turn(""))[0]
    await pair("daemon-down-full")
    no_wake()
    print("First-turn and empty cue skipped. No endpoint, wake, cooldown or lifecycle file.")


if __name__ == "__main__":
    if os.name != "nt" or not __debug__ or not sys.flags.isolated:
        raise RuntimeError("Use Windows Python -I without optimization")
    if sys.argv[1] == "--fixture":
        asyncio.run(experiment(check_home(), Path(sys.argv[2])))
    elif sys.argv[1] == "--hermes":
        check_home()
        hermes_turn(sys.argv[2])
    elif sys.argv[1] == "--query-fixture":
        query_fixture(check_home())
    else:
        launch(Path(sys.argv[1]).resolve(strict=True), Path(sys.argv[2]).absolute(),
               staged=sys.argv[3:] == ["--staged"])
