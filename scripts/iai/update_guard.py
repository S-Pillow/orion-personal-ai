"""Keep COMPANION from updating iai or Hermes on its own.

iai adds a paragraph such as "iai-pme 3.3.1 is available (installed 3.3.0) -
run `iai-mcp self-update`" to the first turn of a new chat. A local model read
it as an order and tried to run it. Two independent changes stop that:

1. the COMPANION recall hook drops that paragraph;
2. Hermes' own ``approvals.deny`` list refuses the usual update commands. Hermes
   checks it before any approval mode, and it does not affect the owner's shell.

Run by the owner with Orion stopped:  python update_guard.py
Both files are backed up first and put back if a step or a check fails.
"""
import argparse
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HOOK = "iai-mcp-hermes-recall.py"
INSTALLED_HASH = "1f533130bc0856fdfbd6850da7db1edb498c7dab44b97ea9751fb610df2f1e07"
GUARDED_HASH = "0bc1261962c507657c0cf18f86f346dafe579bd5748819311e167518de94ecc0"

ANCHOR = b"def _session_start(session_id: str) -> str:"
RETURN = b'    return proc.stdout if proc.returncode == 0 else ""'
NEW_RETURN = b'    return _without_update_notice(proc.stdout) if proc.returncode == 0 else ""'
FILTER = r'''def _without_update_notice(text: str) -> str:
    # iai tells the reader to run its updater. That is the owner's decision, and
    # a local model treats the line as an order, so it never reaches the model.
    return "\n\n".join(
        part for part in text.replace("\r\n", "\n").split("\n\n")
        if not part.startswith("_iai-pme ")
    )


'''

# Case-insensitive globs over the whole command, as Hermes normalizes it.
RULES = (
    "*iai*self-update*",
    "*install*iai-pme*", "*install*iai_pme*", "*install*iai-mcp*", "*install*iai_mcp*",
    "*upgrade*iai-pme*", "*upgrade*iai-mcp*",
    "*hermes update*", "*hermes.exe update*", "*hermes_cli.main update*",
    "*hermes -p * update*", "*hermes.exe -p * update*",
)
MUST_BLOCK = ("iai-mcp self-update --yes", "python -m pip install --upgrade iai-pme", "hermes update")
MUST_NOT_BLOCK = ("iai status", "pip list")


def guarded(source: bytes) -> bytes:
    """The hook with the notice removed. An already guarded hook is returned unchanged."""
    digest = sha256(source).hexdigest()
    if digest == GUARDED_HASH:
        return source
    if digest != INSTALLED_HASH:
        raise ValueError(f"Unrecognised recall hook {digest[:12]}; nothing was changed")
    if source.count(ANCHOR) != 1 or source.count(RETURN) != 1:
        raise ValueError("Hook anchors drifted")
    updated = source.replace(ANCHOR, FILTER.encode() + ANCHOR).replace(RETURN, NEW_RETURN)
    compile(updated, HOOK, "exec")
    if sha256(updated).hexdigest() != GUARDED_HASH:
        raise ValueError("Unexpected guarded hook")
    return updated


def merged(current: object) -> list[str]:
    """The owner's rules first, unchanged, then any of ours that are missing."""
    if current is None:
        current = []
    if not isinstance(current, list) or any(not isinstance(rule, str) for rule in current):
        raise ValueError("approvals.deny is not a list of text rules; nothing was changed")
    return [*current, *(rule for rule in RULES if rule not in current)]


class Hermes:
    def __init__(self, command: list[str]):
        self.command = [*command, "-p", "companion"]

    def run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([*self.command, *args], capture_output=True, text=True, timeout=120,
                              encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL,
                              env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})

    def config(self) -> Path:
        return Path(self.run("config", "path").stdout.strip())

    def deny(self) -> object:
        result = self.run("config", "get", "approvals.deny", "--json")
        if result.returncode:
            raise RuntimeError("Hermes could not read approvals.deny")
        return json.loads(result.stdout)

    def set_deny(self, rules: list[str]) -> None:
        # JSON is valid YAML, which is how Hermes parses a list value.
        result = self.run("config", "set", "approvals.deny", json.dumps(rules))
        if result.returncode or self.deny() != rules:
            raise RuntimeError("Hermes did not save approvals.deny")

    def verdict(self, command: str) -> str:
        """Hermes' dry run: it reports the decision and never runs the command."""
        result = self.run("approvals", "test", "--json", command)
        return str(json.loads(result.stdout)["verdict"])


def write(path: Path, data: bytes) -> None:
    temporary = path.with_name(path.name + ".orion-new")
    temporary.write_bytes(data)
    os.replace(temporary, path)


def install(profile: Path, backups: Path, hermes: Hermes) -> Path:
    hook, config = profile / "agent-hooks" / HOOK, profile / "config.yaml"
    if not config.is_file() or not hermes.config().samefile(config):
        raise ValueError("Hermes uses a different COMPANION profile; nothing was changed")
    before = {path: path.read_bytes() for path in (hook, config)}
    new_hook, rules = guarded(before[hook]), merged(hermes.deny())

    backup = backups / f"update-guard-{datetime.now():%Y%m%d-%H%M%S}"
    backup.mkdir(parents=True)
    for path in before:
        shutil.copy2(path, backup / path.name)
    try:
        write(hook, new_hook)
        hermes.set_deny(rules)
        for command in MUST_BLOCK:
            if hermes.verdict(command) != "user-deny":
                raise RuntimeError(f"Hermes would still allow: {command}")
        for command in MUST_NOT_BLOCK:
            if hermes.verdict(command) == "user-deny":
                raise RuntimeError(f"Hermes would wrongly block: {command}")
    except BaseException:
        for path, data in before.items():
            write(path, data)
        raise
    return backup


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    parser.add_argument("--profile", type=Path, default=local / "hermes/profiles/companion")
    parser.add_argument("--backups", type=Path, default=local / "Orion/backups")
    parser.add_argument("--hermes", nargs="+", default=[str(local / "hermes/bin/hermes.exe")],
                        help="command that starts Hermes")
    args = parser.parse_args()
    try:
        backup = install(args.profile, args.backups, Hermes(args.hermes))
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"NOT INSTALLED. Your files are as they were. Reason: {error}")
        return 1
    print("The update message no longer reaches Orion.")
    print("Hermes refuses these from Orion: " + "; ".join(MUST_BLOCK))
    print(f"Backup: {backup}")
    print("INSTALLED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
