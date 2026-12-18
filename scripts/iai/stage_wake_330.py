"""Stage the two exact iai-pme 3.3.0 Windows wake corrections outside the install."""
import argparse
from hashlib import sha256
from pathlib import Path


DOCTOR = "doctor/__init__.py"
WRAPPER = "_wrapper/index.js"
BASE = {
    DOCTOR: "de692aa90a1161c0cbe6b95e4aab0ab7ef9455000d1a1a1ce1d94f470b01e340",
    WRAPPER: "9c0bc17a4ddc9b4a9c406cd79d31c355f052a05a6c1e54d31ff9f20db113c720",
}

# Restrict the change to the parked action. Preserve both the original
# task start path and the doctor's cooldown, timeout and policy decisions.
READY = '''        if os.name == "nt":
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            reply = asyncio.run(_socket_status_probe(socket_path, min(1.0, remaining)))
            if isinstance(reply, dict) and reply.get("ok") is True:
                duration_ms = int((time.monotonic() - t0) * 1000)
                return True, f"{msg_sig}; daemon up (authenticated status)", duration_ms
        elif socket_path.exists():'''

# The Windows wrapper's bridge already authenticates TCP connections.
# Use the same protocol for observation. Never send a token to a custom host.
PROBE = r'''function windowsStatusReachable() {
  const port = readDaemonPort();
  if (port === null || port > 65535) return Promise.resolve(false);
  return new Promise((resolve) => {
    const target = {host: "127.0.0.1", port};
    const socket = createDaemonConnection(target);
    let line = "";
    const timer = setTimeout(() => finish(false), SOCKET_PROBE_TIMEOUT_MS);
    function finish(ok) {
      clearTimeout(timer);
      socket.destroy();
      resolve(ok);
    }
    socket.once("error", () => finish(false));
    socket.once("close", () => finish(false));
    socket.once("connect", () => {
      try {
        authenticateConnection(socket, target);
        socket.write('{"type":"status"}\n');
      } catch { finish(false); }
    });
    socket.setEncoding("utf8");
    socket.on("data", (chunk) => {
      line += chunk;
      if (line.length > 65536) return finish(false);
      const end = line.indexOf("\n");
      if (end < 0) return;
      try { finish(JSON.parse(line.slice(0, end)).ok === true); }
      catch { finish(false); }
    });
  });
}
function defaultSocketReachable(socketPath) {
  if (IS_WINDOWS && socketPath === defaultSocketPath() &&
      !process.env.IAI_DAEMON_SOCKET_PATH && !process.env.IAI_DAEMON_TCP_PORT) {
    return windowsStatusReachable;
  }'''


def change_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Source anchor mismatch")
    return text.replace(old, new, 1)


def corrected(name, raw):
    if sha256(raw).hexdigest() != BASE[name]:
        raise ValueError("Unreviewed installed source: " + name)
    if name == WRAPPER:
        return change_once(raw.decode(), "function defaultSocketReachable(socketPath) {", PROBE).encode()

    text = raw.decode().replace("\r\n", "\n")
    text = change_once(text, 'tmp = path.with_name(path.name + ".doctor.tmp")',
                       'tmp = path.with_name(f"{path.name}.{os.getpid()}.doctor.tmp")')
    # Windows Path.rename refuses to overwrite the existing wrapper signal.
    text = change_once(text, "        tmp.rename(path)\n    except OSError as e:\n        return False, f\"wake.signal",
                       "        tmp.replace(path)\n    except OSError as e:\n        return False, f\"wake.signal")
    start = text.index("def _wake_parked_engine(")
    end = text.index("\ndef ", start + 1)
    body = change_once(text[start:end], "        if socket_path.exists():", READY)
    return (text[:start] + body + text[end:]).replace("\n", "\r\n").encode()


def stage(package, output):
    if output.resolve().is_relative_to(package.resolve()):
        raise ValueError("Use a new directory outside the installed package")
    files = {name: corrected(name, (package / name).read_bytes()) for name in BASE}
    compile(files[DOCTOR], DOCTOR, "exec")
    output.mkdir(exist_ok=False)
    for name, data in files.items():
        dest = output / name
        dest.parent.mkdir()
        with dest.open("xb") as stream:
            stream.write(data)
        print(name, sha256(data).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stage(args.package, args.output)
