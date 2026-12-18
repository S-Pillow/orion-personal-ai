"""Windows-only isolated iai 3.3.0 lifecycle integration probe.

Run with python -I -B and the COMPANION directory plus optional staged package. No installed daemon or
Scheduled Task is started. An ephemeral authenticated test endpoint serves
one synthetic session on loopback. No access to the operator's memory store.
"""
import asyncio
from contextlib import redirect_stderr, redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch


def verify(path, *digests):
    if hashlib.sha256(path.read_bytes()).hexdigest() not in {v.lower() for v in digests}:
        raise ValueError("Unreviewed source: " + path.name)


def launch(profile, candidate):
    hermes = profile.parents[1]
    python = profile / "iai/venv/Scripts/python.exe"
    node = hermes / "node/node.exe"
    hook = profile / "agent-hooks/iai-mcp-hermes-recall.py"
    pkg = profile / "iai/venv/Lib/site-packages/iai_mcp"
    if candidate is None and hashlib.sha256((pkg / "_wrapper/index.js").read_bytes()).hexdigest() == (
            "68894bb3255fa3408706c96595e57910056242cae4e156ff86c6651a8522b4cc"):
        candidate = pkg
    verify(hook, "D3F862A0F975492D94BDAAFC859A2D5FE174E8E6EA7898C18C4053348DB6966D",
           "1F29187B1860D1D9E49559ADA4CD9AD06C9A5319962C3A8C70ABC38592F664A2")
    for name, digest in {
        "_wrapper/index.js": "9C0BC17A4DDC9B4A9C406CD79D31C355F052A05A6C1E54D31FF9F20DB113C720",
        "_ipc.py": "3122E681BEB042A595F853674A6F8977B7FF88B226E33AF5BDBFCF9C554ADD80",
        "cli/_daemon.py": "2A1DF790CC41E011F847DABAA2A5FDC4AB782FDBDD763FA42E7CF1448BDBB46B",
        "doctor/__init__.py": "DE692AA90A1161C0CBE6B95E4AAB0AB7EF9455000D1A1A1CE1D94F470B01E340",
        "daemon/__init__.py": "46A180311FE3FDD09ACB4CA5AFC148C742A7FF0BE7BCC84AEED4CD2E27F81B90",
        "doctor/_lifecycle_checks.py": "AF2C83A1EECA1554D67C161F141F68B7E0FA2CAC01523B5E4811E6A44F13309C",
        "socket_server.py": "074B1B5206D69A13C1C8B1136A62FAB127211243295C1EAC2592B0E2D0A8AB6F",
        "wake_handler.py": "2517704DC54C5EE9058C23A98F0A02506244B83D04FDFDEE2182E683631DFCD8",
        "lifecycle.py": "F61351ABC0DF4509D22E47D3EE1FBC0C049AF4C4395A0BFB2372B4A5369D004B",
        "s2_coordinator.py": "8778BBC40CD8911A0E0EEBAC610A03E97AEFC86AD860C81EF3CF0C589F62B80F",
    }.items():
        if candidate and name in ("doctor/__init__.py", "_wrapper/index.js"):
            continue
        verify(pkg / name, digest)
    if candidate:
        verify(candidate / "doctor/__init__.py", "03d370dcec51cdd914599208a8ec528d94ece448a8fb5e7bda6711c478c26c19")
        verify(candidate / "_wrapper/index.js", "68894bb3255fa3408706c96595e57910056242cae4e156ff86c6651a8522b4cc")
    print("Testing", "corrected" if candidate else "original", "iai 3.3.0", flush=True)
    with tempfile.TemporaryDirectory(prefix="orion-wake-") as tmp:
        home = Path(tmp).resolve()
        store = home / ".iai-mcp"
        store.mkdir()
        env = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR", "COMSPEC", "USERNAME")}
        env.update(dict.fromkeys(("USERPROFILE", "HOME", "TEMP", "TMP", "LOCALAPPDATA",
                                  "APPDATA"), str(home)))
        env.update(IAI_MCP_STORE=str(store), PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1",
                   PATH=str(Path(env["SYSTEMROOT"]) / "System32"))
        subprocess.run([str(python), "-I", "-B", str(Path(__file__).resolve()),
                        "--fixture", str(home), str(pkg), str(node), str(hook), *([str(candidate)] if candidate else [])],
                       cwd=home, env=env, timeout=90, check=True)


def wrapper(pkg, node):
    # Run the exact lifecycle class in isolation. Inject only the OS process
    # boundary, so the real doctor and scheduler cannot run. Compress timers.
    source = (pkg / "_wrapper/index.js").read_text(encoding="utf-8")
    block = source.split("// src/lifecycle.ts\n", 1)[1].split("// src/tools.ts\n", 1)[0]
    ipc = source.split("// src/ipc.ts\n", 1)[1].split("// src/bridge.ts\n", 1)[0]
    test = """
import { strict as assert } from 'node:assert';
assert.equal(homedir2(), process.cwd());
const calls = [];
const lifecycle = new WrapperLifecycle({
  probeAttempts: 1, doctorAutoGraceMs: 5,
  spawnDoctorAuto: defaultSpawnDoctorAuto((program, args) => {
    calls.push([program, args]);
    return {on() {}, unref() {}};
  }),
  spawnKickstart: async () => { throw new Error('unexpected kickstart'); }
});
await lifecycle.registerHeartbeat();
try {
  const reachable = await lifecycle.probeAliveWithRetries();
  await lifecycle.ensureDaemonAlive();
  lifecycle.scheduleAutoHeal();
  await new Promise(r => setTimeout(r, 300));
  if (calls.length) assert.deepEqual(calls, [['iai-mcp', ['doctor', '--auto']]]);
  console.log(JSON.stringify({reachable, doctor: calls.length}));
} finally { await lifecycle.cleanupHeartbeat(); }
"""
    proc = subprocess.run([str(node), "--input-type=module", "-"], input=(ipc + block + test).encode(),
                          stdout=subprocess.PIPE, timeout=15, check=True)
    return json.loads(proc.stdout)


async def run(home, pkg, node, hook, candidate=None):
    root = home / ".iai-mcp"
    assert home.name.startswith("orion-wake-") and Path.home() == Path.cwd() == home
    assert root == Path(os.environ["IAI_MCP_STORE"]) and not list(root.iterdir())
    assert not os.getenv("IAI_DAEMON_SOCKET_PATH")
    if candidate is not None and candidate != pkg:
        import iai_mcp
        # Only the reviewed doctor package entry point is overlaid. Relative
        # imports continue to use the installed modules.
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "iai_mcp.doctor", candidate / "doctor/__init__.py",
            submodule_search_locations=[str(pkg / "doctor")])
        doctor = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = doctor
        iai_mcp.doctor = doctor
        spec.loader.exec_module(doctor)
    from iai_mcp import _ipc, cli, core, doctor, __version__
    assert __version__ == "3.3.0"
    from iai_mcp.doctor._lifecycle_checks import check_j_lifecycle_current_state
    from iai_mcp.lifecycle import LifecycleEvent as Event, LifecycleStateMachine
    from iai_mcp.lifecycle_event_log import LifecycleEventLog
    from iai_mcp.lifecycle_state import LifecycleState as State, lifecycle_state_path
    from iai_mcp.s2_coordinator import S2Coordinator
    from iai_mcp.wake_handler import WakeHandler, wake_signal_path
    assert Path(doctor.__file__).resolve() == (candidate or pkg) / "doctor/__init__.py"
    assert _ipc._token_file_path() == root / ".daemon.token"
    assert _ipc._port_file_path() == root / ".daemon.port"
    state = lifecycle_state_path()
    signal = wake_signal_path()
    assert state.parent == signal.parent == doctor._resolve_socket_path().parent == root
    log = LifecycleEventLog(log_dir=root / "logs")

    def machine():
        coordinator = S2Coordinator(store=None, state_path=state, legacy_path=root / "legacy.json")
        return LifecycleStateMachine(state_path=state, event_log=log, lock_path=root / "lock",
                                     coordinator=coordinator)

    fsm = machine()
    assert fsm.current_state == State.WAKE
    assert await fsm.dispatch(Event.IDLE_5MIN) == State.DROWSY
    assert await fsm.dispatch(Event.IDLE_30MIN, sleep_eligible=True) == State.SLEEP
    assert await fsm.dispatch(Event.SLEEP_CYCLE_DONE, still_idle=True) == State.HIBERNATION
    fsm = machine()
    assert fsm.current_state == State.HIBERNATION and not fsm.shadow_run
    assert not any(p.exists() for p in (signal, _ipc.PORT_FILE, _ipc.TOKEN_FILE))
    print("Persisted WAKE -> DROWSY -> SLEEP -> HIBERNATION, reopened parked", flush=True)
    result = await asyncio.to_thread(wrapper, candidate or pkg, node)
    assert result == {"reachable": False, "doctor": 1} and signal.is_file()
    diagnosis = check_j_lifecycle_current_state()
    assert not diagnosis.passed
    action, = doctor._plan_repair_actions([diagnosis])
    assert action.auto_safe and action.label == "wake_parked_engine"
    print("Cold wrapper signalled and requested doctor --auto, parked action selected", flush=True)
    from iai_mcp.socket_server import SocketServer
    from iai_mcp.daemon import _hibernation_demand_reason
    requests = []
    loop = asyncio.get_running_loop()
    endpoints = []

    async def boot_fixture():
        assert WakeHandler(signal).consume_wake_signal()
        assert await fsm.dispatch(Event.WAKE_SIGNAL, reason="wake_on_signal_consumed") == State.WAKE
        assert machine().current_state == State.WAKE
        responder = SocketServer(None, state={"fsm_state": fsm.current_state.value})
        boot = responder.last_activity_ts
        listener, addr, _ = await _ipc.start_ipc_server(responder.handle)
        endpoints.append((responder, boot, listener, addr))

    def fake_task(args, **kwargs):
        assert args == ["schtasks", "/Run", "/TN", "iai-mcp-daemon"]
        assert signal.exists()
        requests.append(1)
        asyncio.run_coroutine_threadsafe(boot_fixture(), loop).result(10)
        return SimpleNamespace(returncode=0)

    def attempt(task=fake_task, timeout=2.0):
        with patch.object(cli, "subprocess", SimpleNamespace(run=task)), \
                patch.object(doctor, "_PARKED_WAKE_BIND_TIMEOUT_SEC", timeout), \
                redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return action.execute()

    if candidate:
        def refused(*args, **kwargs):
            return SimpleNamespace(returncode=1, stderr="unavailable", stdout="")

        def accepted_only(*args, **kwargs):
            return SimpleNamespace(returncode=0)

        for task in (refused, accepted_only):
            ok, _, _ = await asyncio.to_thread(attempt, task, 0.2)
            assert not ok and not endpoints and signal.exists()
            assert machine().current_state == State.HIBERNATION
        print("Rejected failed and unbound task starts", flush=True)

    def automatic():
        # Limit diagnosis to the parked-state check. No unrelated auto-repairs
        # are admissible in this test. Use the real selector and cooldown.
        def diagnose(**kw):
            assert kw == {"fetch_update": False}
            return [check_j_lifecycle_current_state()]

        with patch.object(cli, "subprocess", SimpleNamespace(run=fake_task)), \
                patch.object(doctor, "run_diagnosis", side_effect=diagnose), \
                patch.object(doctor, "_PARKED_WAKE_BIND_TIMEOUT_SEC", 2.0), \
                redirect_stdout(io.StringIO()) as trace, redirect_stderr(io.StringIO()):
            assert not doctor._auto_recently_ran()
            code = doctor.cmd_doctor_auto()
            assert doctor._auto_recently_ran()
            count = len(requests)
            assert doctor.cmd_doctor_auto() == 0 and len(requests) == count
            return code == 0, trace.getvalue()

    ok, msg = await asyncio.to_thread(automatic)
    print("Existing signal: task requests", len(requests), "reported ready", ok,
          "write error", "write failed" in msg, flush=True)
    if candidate:
        assert ok and len(requests) == 1 and "authenticated status" in msg
        assert "cooldown active" in msg
    else:
        assert not ok and not requests and "write failed" in msg
        assert WakeHandler(signal).consume_wake_signal()
        ok, msg, _ = await asyncio.to_thread(attempt)
        assert len(requests) == 1 and not ok and "not bound" in msg
        print("No prior signal: task requested, doctor reported unbound")
    responder, boot, listener, addr = endpoints[0]
    try:
        assert addr[0] == "127.0.0.1"
        status = await doctor._socket_status_probe(doctor._resolve_socket_path(), 2)
        assert status and status.get("ok") and status.get("state") == "WAKE"
        assert responder.last_activity_ts == boot
        assert not doctor._resolve_socket_path().exists()
        warm = await asyncio.to_thread(wrapper, candidate or pkg, node)
        print("Authenticated status OK, wrapper warm probe", warm, flush=True)
        if candidate:
            assert warm == {"reachable": True, "doctor": 0} and not signal.exists()
        else:
            assert warm == {"reachable": False, "doctor": 1}
            assert WakeHandler(signal).consume_wake_signal()
        assert responder.last_activity_ts == boot
        if candidate:
            token = _ipc._token_file_path()
            saved = token.read_bytes()
            try:
                token.write_bytes(b"test-fixture-mismatch")
                assert not await doctor._socket_status_probe(doctor._resolve_socket_path(), 1)
                failed = await asyncio.to_thread(wrapper, candidate, node)
                assert failed["reachable"] is False
                assert WakeHandler(signal).consume_wake_signal()
            finally:
                token.write_bytes(saved)
            print("Both Windows status probes rejected invalid fixture credentials")

        def synthetic(store, method, params):
            assert method == "session_start_payload" and params == {"session_id": "wake-probe"}
            return {"l0": "synthetic café"}

        payload = {"session_id": "wake-probe", "extra": {"is_first_turn": True}}
        with patch.object(core, "dispatch", side_effect=synthetic) as dispatch:
            result = await asyncio.to_thread(
                subprocess.run, [sys.executable, "-I", "-B", str(hook)],
                input=json.dumps(payload).encode(), capture_output=True, timeout=32, check=True)
            reply = json.loads(result.stdout)["context"]
            assert "synthetic café" in reply and "[iai-mcp memory: HEALTHY]" in reply
            assert dispatch.call_count == 1
        stamp = responder.last_activity_ts
        reason = _hibernation_demand_reason(False, stamp, boot, stamp)
        assert reason == "wake_on_socket_request_in_hibernation"
        print("Authenticated synthetic hook delivery OK. Status idle, session-start demand recorded.")
    finally:
        listener.close()
        await listener.wait_closed()
        _ipc.shutdown_ipc(addr)
    assert not _ipc.PORT_FILE.exists() and not _ipc.TOKEN_FILE.exists()


if __name__ == "__main__":
    if os.name != "nt" or not __debug__ or not sys.flags.isolated:
        raise RuntimeError("Use Windows Python -I without optimization")
    if sys.argv[1] == "--fixture":
        asyncio.run(run(*map(Path, sys.argv[2:])))
    else:
        launch(Path(sys.argv[1]).resolve(strict=True),
               Path(sys.argv[2]).resolve(strict=True) if len(sys.argv) == 3 else None)
