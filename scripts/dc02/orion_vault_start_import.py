#!/usr/bin/env python3
"""Import new and changed notes while Orion starts, through the DC-02 importer.

Plans first, applies only a small plan, and prints one JSON line with counts and
no note names. Unusually large changes stop for the owner: a missing drive or a
folder copied into the vault must not rewrite Orion's memory on its own.

Run it only while iai is asleep. If another process has the store open, iai's
exclusive lock refuses the import and the next run picks it up.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import sys
import time

import orion_vault_markdown_ingest as ingest

MAX_STUDIED = 40  # new and edited notes, a few seconds each
MAX_REMOVED = 10


def _run(argv: list[str]) -> dict:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        ingest.main(["--json", *argv])
    return json.loads(out.getvalue())


def start_import(allow_large: bool = False) -> dict:
    started = time.monotonic()
    result = {"status": "error", "new": 0, "changed": 0, "removed": 0, "seconds": 0, "error": ""}
    try:
        plan = _run([])
        if plan["status"] == "planned":
            counts = {name: len(plan["plan"][key]) for name, key in
                      (("new", "new"), ("changed", "changed"), ("removed", "deleted"))}
            result.update(counts)
            if not any(counts.values()) and plan["pending_status"] == "none":
                result["status"] = "current"
                return result
            if not allow_large and (counts["new"] + counts["changed"] > MAX_STUDIED
                                    or counts["removed"] > MAX_REMOVED):
                result["status"] = "review"
                return result
            # The apply must see the vault that was just checked.
            plan = _run(["--apply", "--expected-files", str(plan["file_count"])])
        if plan["status"] == "applied":
            result["status"] = "imported"
        else:
            result["error"] = str(plan.get("error") or "unknown")
            if "HippoLockHeldError" in result["error"]:
                result["status"] = "busy"
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        result["seconds"] = round(time.monotonic() - started)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--allow-large", action="store_true",
                        help="import even when many notes changed or disappeared")
    args = parser.parse_args(argv)
    result = start_import(args.allow_large)
    print(json.dumps(result))
    return 0 if result["status"] in ("current", "imported") else 1


if __name__ == "__main__":
    sys.exit(main())
