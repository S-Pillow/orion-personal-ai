"""Fail if an upgraded Hermes home lost or changed a setting. Additions are fine.

    python -I check_settings_kept.py <original-home> <upgraded-home>

Needs Hermes' own Python (ruamel.yaml). Prints setting names only, never values.
"""
from pathlib import Path
import sys

from ruamel.yaml import YAML

VERSION_KEYS = {"_config_version"}  # the migration's own marker


def lost(before, after, path=""):
    if isinstance(before, dict) and isinstance(after, dict):
        for key, value in before.items():
            name = f"{path}.{key}" if path else str(key)
            if name in VERSION_KEYS:
                continue
            if key not in after:
                yield name
            else:
                yield from lost(value, after[key], name)
    elif before != after:
        yield path


def load(path):
    return YAML(typ="safe").load(path.read_text(encoding="utf-8-sig")) or {}


def main():
    before, after = Path(sys.argv[1]), Path(sys.argv[2])
    changed = []
    for relative in ("config.yaml", "profiles/companion/config.yaml"):
        changed += [f"{relative}: {name}" for name in lost(load(before / relative), load(after / relative))]
    for relative in (".env", "profiles/companion/.env", "profiles/companion/shell-hooks-allowlist.json"):
        old, new = before / relative, after / relative
        if old.exists() and (not new.exists() or not set(old.read_bytes().split()) <= set(new.read_bytes().split())):
            changed.append(relative)
    if changed:
        sys.exit("Settings lost or changed: " + ", ".join(changed))
    print("Settings kept")


if __name__ == "__main__":
    main()
