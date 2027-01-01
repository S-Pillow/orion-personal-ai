"""CI only: run update_guard.py against a real, disposable Hermes on Windows.

The installed hook is not in this repository, so a stand-in takes its place.
"""
from hashlib import sha256
import os
from pathlib import Path

from test_update_guard import GUARDED, SOURCE, guard

assert os.environ.get("CI") == "true", "disposable machines only"
local = Path(os.environ["LOCALAPPDATA"])
profile = local / "hermes/profiles/companion"
hook = profile / "agent-hooks" / guard.HOOK
hook.parent.mkdir(exist_ok=True)
hook.write_bytes(SOURCE)
guard.INSTALLED_HASH, guard.GUARDED_HASH = sha256(SOURCE).hexdigest(), sha256(GUARDED).hexdigest()
hermes = guard.Hermes([str(local / "hermes/bin/hermes.exe")])

hermes.set_deny(["git push --force*"])
guard.install(profile, local / "Orion/backups", hermes)
assert hook.read_bytes() == GUARDED
assert hermes.deny() == ["git push --force*", *guard.RULES], hermes.deny()
assert hermes.verdict("git push --force origin") == "user-deny"
assert hermes.verdict(r"C:\x\iai\venv\Scripts\iai-mcp.exe self-update --yes") == "user-deny"
print("PASS: real Hermes keeps the owner's rule and refuses updates")
