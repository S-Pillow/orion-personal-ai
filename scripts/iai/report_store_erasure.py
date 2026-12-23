"""Read-only report on iai forgetting, run against a COPY of an iai store.

Prints counts, dates and iai's own erasure event fields. Never prints memory
text, note names or session identifiers.

Usage (Windows, COMPANION venv):
    robocopy "C:\\iai-mcp-backup-YYYYMMDD" "C:\\iai-mcp-scratch-YYYYMMDD" /E
    python report_store_erasure.py "C:\\iai-mcp-scratch-YYYYMMDD"

Opening a store can write native index/telemetry files, so it refuses a path
named ``.iai-mcp`` (the live store). Point it at a scratch copy.
"""
from __future__ import annotations

import os
import sys
from collections import Counter
from pathlib import Path

VAULT_SESSION = "vault-study"
EVENT_FIELDS = ("count_quarantined", "count_dropped", "total_records_after", "dry_run_mode")


def _origin(session_id: str) -> str:
    if session_id == VAULT_SESSION:
        return "vault-study"
    if session_id.startswith("api_"):
        return "chat"
    if session_id in ("system", "?"):
        return session_id
    return "other"


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    root = Path(argv[0]).resolve()
    if root.name.lower() == ".iai-mcp":
        print("Refusing to open the live store; pass a copy.", file=sys.stderr)
        return 2
    os.environ["IAI_MCP_STORE"] = str(root)

    from iai_mcp.events import query_events
    from iai_mcp.store import RECORDS_TABLE, MemoryStore

    with MemoryStore(path=root) as store:
        table = store.db.open_table(RECORDS_TABLE)
        print("records:", int(table.count_rows()),
              " tombstoned:", int(table.count_rows(filter="tombstoned_at IS NOT NULL")),
              " pinned:", int(table.count_rows(filter="pinned = true")),
              " never_decay:", int(table.count_rows(filter="never_decay = true")))

        origins: Counter[str] = Counter()
        docs: set[str] = set()
        vault_total = vault_pinned = 0
        for record in store.all_records():
            first = (record.provenance or [{}])[0] or {}
            origin = _origin(str(first.get("session_id") or "?"))
            origins[origin] += 1
            if origin == "vault-study":
                vault_total += 1
                vault_pinned += bool(record.pinned)
                docs.update(t for t in (record.tags or []) if str(t).startswith("doc:"))
        print("live records by origin:", dict(origins.most_common()))
        print("vault notes represented:", len(docs),
              " vault records:", vault_total, " of which pinned:", vault_pinned)

        for kind in ("erasure_agent_pass", "erasure_optimize_drops"):
            events = sorted(query_events(store, kind=kind, limit=500), key=lambda e: str(e.get("ts")))
            print(f"\n{kind}: {len(events)} events")
            for event in events:
                data = event.get("data") or {}
                print(" ", str(event.get("ts"))[:19], {k: data[k] for k in EVENT_FIELDS if k in data})
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
