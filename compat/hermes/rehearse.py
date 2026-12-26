"""Rehearse a Hermes upgrade end to end with synthetic data, through Orion's HUD.

    python3 rehearse.py 1.0.4=<source>=<python> 1.1.1=<source>=<python>

Each source is a patched Hermes checkout (see qualify.py) and each python has that
version's locked dependencies plus the mcp extra. The versions run in order on one
throwaway home: start, upgrade, go back as is, then go back from the backup taken
before the upgrade. A stub model records what Hermes sends it and a stub iai server
answers recall. Needs ports 8642 and 18999 free, so never run it beside a live Orion.
"""
import http.client
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

REPO = Path(__file__).resolve().parents[2]
REQUESTS, FAILURES = [], []
PLUGINS = ("orion-vault-actions", "orion-vault-recall-injector")
IAI = '''
import json
from mcp.server.mcpserver import MCPServer
server = MCPServer("iai-mcp")
@server.tool()
def memory_recall(cue: str = "", limit: int = 5) -> str:
    hit = {"record_id": "t1", "score": 0.9, "session_id": "vault-study",
           "literal_surface": "Tide clocks are set by the lunar day, not by noon."}
    return json.dumps({"hits": [hit] if "tide" in cue.lower() else [], "_source": "daemon"})
server.run()
'''
HOOK = '''
import json, sys
p = json.load(sys.stdin)
print(json.dumps({"context": "HOOK first=%s profile=%s" % (p["extra"].get("is_first_turn"), p["profile"])}))
'''


class Model(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, data, kind="application/json"):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply(json.dumps({"object": "list", "data": [{"id": "stub", "object": "model"}]}).encode())

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        REQUESTS.append(body)
        base = {"id": "c1", "created": 1, "model": "stub"}
        usage = {"prompt_tokens": 9, "completion_tokens": 2, "total_tokens": 11}
        if not body.get("stream"):
            message = {"role": "assistant", "content": "STUB REPLY"}
            return self.reply(json.dumps({**base, "object": "chat.completion", "usage": usage, "choices": [
                {"index": 0, "message": message, "finish_reason": "stop"}]}).encode())
        chunks = [{**base, "object": "chat.completion.chunk", "choices": [
            {"index": 0, "delta": delta, "finish_reason": end}]} for delta, end in (
                ({"role": "assistant", "content": "STUB "}, None), ({"content": "REPLY"}, None), ({}, "stop"))]
        chunks[-1]["usage"] = usage
        self.reply(("".join(f"data: {json.dumps(c)}\n\n" for c in chunks) + "data: [DONE]\n\n").encode(),
                   "text/event-stream")


def check(name, passed, detail=""):
    print("PASS" if passed else "FAIL", name, "" if passed else str(detail)[:600])
    if not passed:
        FAILURES.append(name)


def build_home(base, python):
    root = base / "hermes"
    companion = root / "profiles/companion"
    (companion / "plugins").mkdir(parents=True)
    vault = base / "vault"
    vault.mkdir()
    (vault / "Harbor in Autumn.md").write_text("A walking route that links the old piers with quiet cafes.\n")
    (vault / "Lunar.md").write_text("Tide clocks are set by the lunar day, not by noon.\n")
    for name in PLUGINS:
        shutil.copytree(REPO / "hermes_plugins" / name, companion / "plugins" / name,
                        ignore=shutil.ignore_patterns("tests", "__pycache__"))
    (base / "iai.py").write_text(IAI)
    (base / "hook.py").write_text(HOOK)
    hook = subprocess.list2cmdline([sys.executable, str(base / "hook.py")])
    model = {"model": {"default": "stub", "provider": "custom", "api_key": "x", "context_length": 131072,
                       "base_url": "http://127.0.0.1:18999/v1"}, "_config_version": 59}
    (root / "config.yaml").write_text(json.dumps({**model, "gateway": {"multiplex_profiles": True}}))
    (companion / "config.yaml").write_text(json.dumps({
        **model, "hooks": {"pre_llm_call": [{"command": hook, "timeout": 30}]},
        "plugins": {"enabled": list(PLUGINS), "entries": {p: {"mcp_allowlist": ["iai-mcp"]} for p in PLUGINS}},
        "mcp_servers": {"iai-mcp": {"command": python, "args": [str(base / "iai.py")]}}}))
    # Consent recorded before the upgrade must still count after it.
    (companion / "shell-hooks-allowlist.json").write_text(json.dumps({"approvals": [
        {"event": "pre_llm_call", "command": hook, "approved_at": "2026-12-18T00:00:00Z",
         "script_mtime_at_approval": None}]}))
    (root / ".env").write_text("API_SERVER_ENABLED=true\nAPI_SERVER_PORT=8642\nAPI_SERVER_HOST=127.0.0.1\n"
                               f"API_SERVER_KEY={'a' * 64}\n")
    (companion / ".env").write_text(f"API_SERVER_KEY={'b' * 64}\n")
    channel = base / "Orion/operator/reminder-discord-channel.txt"
    channel.parent.mkdir(parents=True)
    channel.write_text("123456789012345678")


def wait_for(port, seconds=90):
    for _ in range(seconds * 2):
        try:
            socket.create_connection(("127.0.0.1", port), 1).close()
            return
        except OSError:
            time.sleep(0.5)
    raise RuntimeError(f"port {port} did not open")


class Hud:
    def __init__(self, port):
        self.port, self.cookie = port, ""
        self.cookie = self.call("GET", "/")[2].split(";")[0]

    def call(self, method, path, body=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=120)
        conn.request(method, path, None if body is None else json.dumps(body), {
            "Origin": f"http://127.0.0.1:{self.port}", "Content-Type": "application/json", "Cookie": self.cookie})
        reply = conn.getresponse()
        return reply.status, reply.read().decode(), reply.getheader("Set-Cookie", "")

    def session(self):
        data = json.loads(self.call("POST", "/api/orion/sessions", {"title": f"t{time.time()}"})[1])
        return (data.get("session") or data)["id"]

    def chat(self, session, text):
        """Send one turn. Returns the HUD's answer and the user turn the model received."""
        start = len(REQUESTS)
        status, stream, _ = self.call("POST", f"/api/orion/sessions/{session}/chat/stream", {"input": text})
        sent = [json.dumps(m, ensure_ascii=False) for r in REQUESTS[start:] for m in r["messages"][-1:]]
        return status == 200 and "REPLY" in stream, "\n".join(s for s in sent if text in s)


def exercise(hud, kept):
    check("voice advertised", '"audio_api":true' in hud.call("GET", "/api/orion/capabilities")[1].replace(" ", ""))
    session = hud.session()
    ok, sent = hud.chat(session, "What do you know about Harbor in Autumn?")
    check("chat replies", ok)
    check("note found by title", "links the old piers" in sent, sent)
    check("hook ran on the first turn as companion", "HOOK first=True profile=companion" in sent, sent)
    ok, sent = hud.chat(session, "How are tide clocks set in my notes?")
    check("note found through iai on a later turn", ok and "lunar day" in sent and "Lunar.md" in sent, sent)
    check("hook ran on a later turn", "HOOK first=False" in sent, sent)
    check("missing note is reported", "no_relevant" in hud.chat(hud.session(), "What do you know about zebra crossings?")[1])
    check("history reloads", "Harbor" in hud.call("GET", f"/api/orion/sessions/{session}/messages")[1])

    status, data, _ = hud.call("POST", "/api/orion/reminders",
                               {"title": "Cycle", "message": "synthetic", "schedule": "in 30m"})
    check("reminder created", status in (200, 201), data)
    if status in (200, 201):
        reminder = json.loads(data)
        path = "/api/orion/reminders/" + (reminder.get("reminder") or reminder)["id"]
        check("reminder paused, resumed, cancelled", [
            hud.call("POST", path + "/pause", {})[0], hud.call("POST", path + "/resume", {})[0],
            hud.call("DELETE", path)[0]] == [200, 200, 200])

    if not kept:
        kept["session"] = session
        hud.call("POST", "/api/orion/reminders", {"title": "Kept", "message": "synthetic", "schedule": "every 60m"})
        return
    check("earlier chat survives", "Harbor" in hud.call("GET", f"/api/orion/sessions/{kept['session']}/messages")[1])
    ok, sent = hud.chat(kept["session"], "How are tide clocks set in my notes?")
    check("earlier chat continues", ok and "lunar day" in sent, sent)
    check("earlier reminder survives", '"Kept"' in hud.call("GET", "/api/orion/reminders")[1])


def run(base, version, source, python, hud_port, kept):
    link, stamp = base / "hermes/hermes-agent", source / "install-stamp.json"
    link.unlink(missing_ok=True)
    link.symlink_to(source)
    head = subprocess.check_output(["git", "-C", str(source), "rev-parse", "HEAD"], text=True).strip()
    stamp.write_text(json.dumps({"baseVersion": version, "commit": head}))
    env = {"PATH": os.environ["PATH"], "HOME": str(base), "HERMES_HOME": str(base / "hermes"),
           "ORION_VAULT_ROOT": str(base / "vault"), "HERMES_DISABLE_LAZY_INSTALLS": "1", "PYTHONPATH": str(source)}
    processes = []
    try:
        with open(base / f"gateway-{hud_port}.log", "w") as log:
            processes.append(subprocess.Popen([python, "-m", "hermes_cli.main", "gateway", "run"],
                                              cwd=source, env=env, stdout=log, stderr=log))
            wait_for(8642)
            time.sleep(8)  # profiles and MCP servers finish loading after the port opens
            processes.append(subprocess.Popen(
                [sys.executable, "hud/orion_phase4_voice_bridge.py", "--port", str(hud_port)], cwd=REPO,
                env={**os.environ, "LOCALAPPDATA": str(base)}, stdout=log, stderr=log))
            wait_for(hud_port)
            exercise(Hud(hud_port), kept)
    finally:
        for process in reversed(processes):
            process.terminate()
            process.wait(60)
        stamp.unlink(missing_ok=True)


def main():
    versions = [arg.split("=") for arg in sys.argv[1:]]
    if len(versions) != 2 or any(len(v) != 3 for v in versions):
        sys.exit(__doc__)
    old, new = [(v, Path(s).resolve(strict=True), str(Path(p).absolute())) for v, s, p in versions]
    for _, source, _ in (old, new):
        # The stamp is written and removed here. Never touch a real install's own.
        if (source / "install-stamp.json").exists():
            sys.exit(f"{source} is an installed Hermes. Use a separate checkout.")
    with socket.socket() as probe:
        if probe.connect_ex(("127.0.0.1", 8642)) == 0:
            sys.exit("Port 8642 is in use. Refusing to run beside a live Hermes.")
    model = ThreadingHTTPServer(("127.0.0.1", 18999), Model)
    threading.Thread(target=model.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(prefix="orion-rehearsal-") as tmp:
        base, kept = Path(tmp).resolve(), {}
        build_home(base, old[2])
        print(f"== {old[0]}")
        run(base, *old, 18811, kept)
        shutil.copytree(base / "hermes", base / "backup", symlinks=True)
        print(f"== upgrade to {new[0]}")
        run(base, *new, 18812, kept)
        print(f"== back to {old[0]} as is")
        run(base, *old, 18813, kept)
        shutil.rmtree(base / "hermes")
        shutil.copytree(base / "backup", base / "hermes", symlinks=True)
        print(f"== back to {old[0]} from the backup")
        run(base, *old, 18814, kept)
    sys.exit(f"{len(FAILURES)} failed" if FAILURES else 0)


if __name__ == "__main__":
    main()
