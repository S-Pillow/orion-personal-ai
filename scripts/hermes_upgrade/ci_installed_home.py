"""Disposable-machine helper for the Windows upgrade rehearsal. Never run it on the owner's PC.

    python ci_installed_home.py seed       add Orion's companion profile to a fresh Hermes install
    python ci_installed_home.py exercise   start the installed gateway its real way and use it through the HUD
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from http.server import ThreadingHTTPServer

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "compat/hermes"))
import rehearse  # noqa: E402

BASE = Path(os.environ["LOCALAPPDATA"])
KEPT = BASE / "kept.json"


def exercise(hud_port):
    model = ThreadingHTTPServer(("127.0.0.1", 18999), rehearse.Model)
    threading.Thread(target=model.serve_forever, daemon=True).start()
    launcher = BASE / "hermes/gateway-service/Hermes_Gateway.vbs"
    env = {**os.environ, "ORION_VAULT_ROOT": str(BASE / "vault")}
    subprocess.Popen(["wscript.exe", "//B", "//Nologo", str(launcher)], env=env)
    hud = None
    try:
        rehearse.wait_for(8642, 120)
        rehearse.time.sleep(15)
        hud = subprocess.Popen([sys.executable, str(BASE / "Orion/hud/orion_phase4_voice_bridge.py"), "--port", str(hud_port)], env=env)
        rehearse.wait_for(hud_port)
        kept = json.loads(KEPT.read_text()) if KEPT.exists() else {}
        rehearse.exercise(rehearse.Hud(hud_port), kept)
        KEPT.write_text(json.dumps(kept))
        if "--verify" in sys.argv:
            subprocess.run(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            str(REPO / "scripts/hermes_upgrade/Upgrade-Hermes-111.ps1"), "-Verify"], check=True)
    finally:
        if hud:
            hud.kill()
        subprocess.run([str(BASE / "hermes/bin/hermes.exe"), "-p", "default", "gateway", "stop"], timeout=120)
    sys.exit(f"{len(rehearse.FAILURES)} failed" if rehearse.FAILURES else 0)


if __name__ == "__main__":
    if os.environ.get("CI") != "true":
        sys.exit("For disposable CI machines only")
    if sys.argv[1] == "seed":
        rehearse.build_home(BASE, sys.executable)
    else:
        exercise(int(sys.argv[2]))
