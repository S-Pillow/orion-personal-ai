"""Keep imported vault notes out of iai's forgetting sweep.

Why this exists
---------------
iai 3.3.0 runs an "erasure agent" in every sleep cycle
(``iai_mcp/lilli/cycle/sleep_pipeline/_erasure.py``). It tombstones every
record that is older than 30 days, has not been recalled for 30 days, has a
stored ``centrality`` under 0.02 and is neither ``pinned`` nor
``never_decay``. Seven days later the optimize step deletes the tombstones for
good. Two details make every studied note eligible:

* ``study_document`` stamps each chunk with the note file's modification time
  (``capture._resolve_ts``), so an old note is "old" the moment it is imported;
* the stored ``centrality`` column is written as 0.0 at insert and nothing in
  3.3.0 updates it (graph centrality lives only in the runtime graph cache),
  so the centrality condition never protects anything.

On 2026-12-08 the first sweep after the Oct 28 import tombstoned 2,855 of
2,994 records; they were purged on 2026-12-15. Obsidian is the source of
truth, so its copy in iai must not expire. See
``docs/hermes/iai-erasure-vault-notes-2026-12-23.md``.

How
---
iai's own pin is the supported exemption: the erasure gate requires
``pinned = false`` and the optimize step untombstones pinned rows. Pinning
also sets ``never_merge``, which makes iai's re-study supersede pass skip the
record. So before a note is re-studied or faded, its exclusively owned pinned
records are unpinned (letting iai retire stale chunks), and after studying,
every live record carrying the note's ``doc:`` tag that iai did not just
retire is pinned again.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from orion_vault_ingest_model import AdapterError

SUPERSEDE_CUE = "restudy-supersede"
_ID_WINDOW = 400


def _parse_ts(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _doc_tags(record: Any) -> set[str]:
    return {t for t in (getattr(record, "tags", None) or []) if isinstance(t, str) and t.startswith("doc:")}


def retired_since(record: Any, since: datetime) -> bool:
    """True when iai's re-study supersede pass retired this record at or after ``since``."""
    provenance = getattr(record, "provenance", None) or []
    last = provenance[-1] if provenance and isinstance(provenance[-1], Mapping) else {}
    if last.get("cue") != SUPERSEDE_CUE:
        return False
    ts = _parse_ts(last.get("ts"))
    return ts is not None and ts >= since


@dataclass(frozen=True)
class NoteProtection:
    """Pin and release one note's records through injected iai operations.

    ``records_for_tag(store, doc_tag)`` returns the live (not tombstoned)
    records carrying exactly that tag. ``pin(store, record_id, on)`` returns
    iai's pin result mapping.
    """

    doc_tag: Callable[[str], str]
    records_for_tag: Callable[[Any, str], list[Any]]
    pin: Callable[[Any, str, bool], Mapping[str, Any]]

    def _set_pin(self, store: Any, rel: str, record: Any, on: bool) -> None:
        verb, expected = ("pin", "pinned") if on else ("unpin", "unpinned")
        try:
            result = self.pin(store, str(record.id), on)
        except Exception as exc:
            raise AdapterError(f"{verb}_call_failed:{rel}:{type(exc).__name__}") from exc
        if not isinstance(result, Mapping) or result.get("status") != expected:
            raise AdapterError(f"{verb}_refused:{rel}")

    def release(self, store: Any, rel: str) -> int:
        """Unpin records owned only by this note so iai can retire stale chunks."""
        tag = self.doc_tag(rel)
        released = 0
        for record in self.records_for_tag(store, tag):
            if getattr(record, "pinned", False) and _doc_tags(record) == {tag}:
                self._set_pin(store, rel, record, False)
                released += 1
        return released

    def protect(self, store: Any, rel: str, since: datetime, report: Mapping[str, Any]) -> dict[str, int]:
        """Pin every current record of a just-studied note."""
        tag = self.doc_tag(rel)
        pinned = already = retired = 0
        for record in self.records_for_tag(store, tag):
            if retired_since(record, since):
                retired += 1
                continue
            if getattr(record, "pinned", False):
                already += 1
                continue
            self._set_pin(store, rel, record, True)
            pinned += 1
        if int(report.get("inserted", 0) or 0) > 0 and pinned + already == 0:
            raise AdapterError(f"protect_found_no_records:{rel}")
        return {"pinned": pinned, "already_pinned": already, "retired": retired}


def iai_records_for_tag(store: Any, doc_tag: str) -> list[Any]:
    """Live records carrying ``doc_tag``, read the way iai 3.3.0's study supersede reads them."""
    from uuid import UUID

    with store.db.ro_conn() as conn:
        tagged = [str(row[0]) for row in conn.execute(
            "SELECT record_id FROM record_tags WHERE tag = ?", (doc_tag,)
        ).fetchall()]
        live: list[str] = []
        for start in range(0, len(tagged), _ID_WINDOW):
            window = tagged[start:start + _ID_WINDOW]
            placeholders = ", ".join("?" for _ in window)
            live.extend(str(row[0]) for row in conn.execute(
                f"SELECT id FROM records WHERE id IN ({placeholders}) AND tombstoned_at IS NULL",
                tuple(window),
            ).fetchall())
    ids = []
    for value in live:
        try:
            ids.append(UUID(value))
        except ValueError:
            continue
    if not ids:
        return []
    return [record for record in store.get_batch(ids).values() if record is not None]


def iai_pin(store: Any, record_id: str, on: bool) -> Mapping[str, Any]:
    """iai's own pin operation (the dashboard's pin button), on the open maintenance store."""
    from iai_mcp.brainview import view_for_store

    return view_for_store(store).pin_direct(record_id, on)
