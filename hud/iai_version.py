"""Read-only view of the installed iai version and the newer one iai knows about.

Nothing here contacts the network, starts iai or changes a file. iai's own
background engine checks for releases once a day and leaves the answer in its
store; the installed version is the name of the package's metadata folder.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re

MAX_CACHE_BYTES = 4096
RELEASE = re.compile(r"\d{1,4}(?:\.\d{1,4}){1,3}")


def _release(value: object) -> str | None:
    return value if isinstance(value, str) and RELEASE.fullmatch(value) else None


def _parts(version: str) -> tuple[int, ...]:
    numbers = [int(part) for part in version.split(".")]
    return tuple(numbers + [0] * (4 - len(numbers)))


def installed_version(site_packages: Path) -> str | None:
    try:
        found = [path.name[len("iai_pme-"):-len(".dist-info")]
                 for path in site_packages.glob("iai_pme-*.dist-info")]
    except OSError:
        return None
    # Two folders mean an interrupted update: say nothing rather than guess.
    return _release(found[0]) if len(found) == 1 else None


def latest_version(store: Path) -> str | None:
    try:
        with (store / ".version-check.json").open("rb") as file:
            raw = file.read(MAX_CACHE_BYTES + 1)
        cache = json.loads(raw) if len(raw) <= MAX_CACHE_BYTES else None
    except (OSError, ValueError, RecursionError):
        return None
    return _release(cache.get("latest")) if isinstance(cache, dict) else None


def memory_version(site_packages: Path | None = None, store: Path | None = None) -> dict[str, object]:
    if site_packages is None:
        local = os.environ.get("LOCALAPPDATA", "")
        site_packages = Path(local) / "hermes/profiles/companion/iai/venv/Lib/site-packages"
    installed = installed_version(site_packages)
    latest = latest_version(store or Path.home() / ".iai-mcp")
    newer = bool(installed and latest and _parts(latest) > _parts(installed))
    return {"installed": installed, "available": latest if newer else None}
