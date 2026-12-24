# iai erased imported vault notes: evidence and fix (2026-12-23)

**Finding.** iai 3.3.0's forgetting sweep permanently deleted almost every record the DC-02 import put into the COMPANION store. This is iai working as coded, not data corruption. Obsidian still holds every note, so the content is recoverable by re-importing. Chat memories older than mid-November that were swept at the same time are not recoverable, since no backup predates the purge.

This document contains counts, dates and code references only. It names no notes and quotes no note content.

## 1. What iai promises, and what the code does

iai's public description reads "It never forgets a detail, remembers exactly what you said". Its README describes episodic memory as "timestamped, write-once fragments", and its reference says the dashboard can "pin a memory so it cannot fade" and "queue a memory to fade … or rescue it before that pass completes".

"Never forgets" describes the storage model: a record is stored verbatim and never rewritten or summarised. It does not mean records are kept forever. Every sleep cycle runs an **erasure agent** that deletes records outright. Neither the README nor `docs/REFERENCE.md` describes that step, its defaults, or that it applies to ingested documents.

Source references are to iai-pme 3.3.0 (the installed wheel; identical to `CodeAbra/iai-personal-memory-engine` tag `v3.3.0`):

| Step | Code | Behaviour |
|---|---|---|
| Mark | `lilli/cycle/sleep_pipeline/_erasure.py` `step_erasure_agent` | Tombstones every record with `centrality < 0.02`, `last_reviewed` older than 30 days or null, `created_at` older than 30 days, not `pinned`, not `never_decay`, not a directive. |
| Defaults | `daemon_config.py` | `_ERASURE_DEFAULT_CENTRALITY_THRESHOLD = 0.02`, `_ERASURE_DEFAULT_AGE_DAYS = 30`, `_ERASURE_DEFAULT_RETRIEVAL_WINDOW_DAYS = 30`, `_ERASURE_DEFAULT_TOMBSTONE_TTL_SEC = 604800` (7 days). Dry run is **off** unless `IAI_MCP_ERASURE_DRY_RUN` is set. |
| Purge | `lilli/cycle/sleep_pipeline/_optimize.py` | Hard-deletes tombstones older than the 7-day TTL. Pinned and `never_decay` rows are untombstoned instead. |

Three facts make every imported note eligible:

1. **Imported notes are back-dated.** `study_document` passes the note file's modification time as `ts` (`study.py`: "Note age = file mtime, not import time"), and `capture._resolve_ts` turns that into `created_at`. A note last edited more than 30 days ago is past the age condition the moment it is imported.
2. **The centrality condition never protects anything.** Records are inserted with `centrality=0.0` (`capture.py`). Nothing in 3.3.0 writes the computed graph centrality back to the `records.centrality` column. It lives only in the runtime graph cache (`runtime_graph_cache.py`). iai's own tests (`tests/test_active_forgetting.py`) give "high-utility" records a hand-set `centrality=0.5`, a value production records never reach. In a reproduction (section 3), stored centrality was still 0.0 after study, a runtime-graph build and three recalls.
3. **Only recall protects a record.** Since 3.1.0, recall stamps `last_reviewed` on returned records (CHANGELOG 3.1.0), and the study self-test stamps the chunks it recalls. A note nobody asks about therefore loses its protection 30 days after import.

So, by default, **any imported document that is not recalled within 30 days is tombstoned at the next sleep cycle and deleted 7 days later.**

## 2. Evidence from the COMPANION store

Gathered on 2026-12-23 with a read-only script (now `scripts/iai/report_store_erasure.py`) run against a *copy* of a backup taken that morning (iai service stopped during the backup). The script prints counts and event payload fields only. Event rows are iai's own `erasure_agent_pass` and `erasure_optimize_drops` events (times UTC).

| When (UTC) | Event | Marked | Purged | Records after |
|---|---|---|---|---|
| 2026-10-26 08:46 | erasure pass | 0 | 0 | 86 |
| 2026-10-28 | DC-02 import: 249 notes, 0 skipped chunks, every recall self-test verified | | | |
| 2026-10-26 → 2026-12-08 | **no sleep cycle ran** (no erasure events at all) | | | |
| **2026-12-08 07:00** | erasure pass | **2,855** | 12 | 2,994 |
| 2026-12-14 08:54 | erasure pass | 0 | 0 | 2,995 |
| **2026-12-15 09:50** | purge after 7-day TTL | 0 | **2,855** | 144 |
| 2026-12-21 12:21 | erasure pass | 0 | 0 | 231 |

All 28 recorded passes ran with `dry_run_mode: False`.

State on 2026-12-23: 232 records. Of these, 9 are imported-note records (9 distinct notes still represented, out of 249 imported), 101 are chat captures, 99 are iai's own system records (the store also holds 99 `never_decay` rows), and the rest are older captures. There are 0 tombstoned and 0 pinned.

Earlier passes (2026-10-10, 10-11, 10-24) marked 3, 6 and 12 records, consistent with the same rule applied to a small chat-only store.

The six-week gap explains the size of the 2026-12-08 pass. The import aged past 30 days with no sweep running, so the first sweep afterwards caught nearly the whole import at once.

## 3. Reproduction (synthetic data)

`tests/dc02/test_orion_vault_ingest_protect_iai.py` (opt-in with `ORION_IAI_INTEGRATION=1`, real iai 3.3.0, throwaway store) and an equivalent standalone script both show:

- A 60-day-old synthetic note studied today: stored centrality 0.0 on every chunk, `created_at` 60 days ago, nothing pinned.
- An erasure pass on the same day marks 0 records, because the study self-test stamped them.
- An erasure pass simulated 31 days later marks **every chunk of the note** (11 of 11 in the standalone run).
- The same note pinned with iai's own `BrainView.pin_direct` (the dashboard's pin button): **0** marked 31 days later.

## 4. Fix in Orion (DC-02 import)

Obsidian is the source of truth, so iai's copy of it must not expire. The import now uses iai's own pin, the documented exemption, so iai's code is untouched. Changes are in `scripts/dc02/orion_vault_ingest_protect.py`:

- **New or changed note:** after `study_document`, every live record carrying the note's `doc:` tag is pinned, except the chunks iai's re-study supersede pass just retired (their latest provenance is `restudy-supersede`, stamped during this study).
- **Before re-studying or deleting a note:** records owned **only** by that note are unpinned first. Pinning also sets `never_merge`, and iai's supersede pass skips `pinned`/`never_merge` records. Without this step, old versions of edited notes and all records of deleted notes would stay pinned, and live forever.
- **Shared chunks** (identical text in two notes, carrying both `doc:` tags) stay pinned while any owner still has them.
- **Fail closed:** a refused or failing pin, or a note that inserted chunks but has nothing to pin, aborts the run before its checkpoint commits. The existing pending-journal recovery then replays the run, and pin/unpin are idempotent.
- The apply report gains `reports.protected[<note>] = {released, pinned, already_pinned, retired}`.

Chat memories are unchanged: they still fade under iai's normal rules.

## 5. Fresh re-import procedure

The DC-02 state file still lists 249 notes as done, so a normal run would skip them. The re-import is a deliberate fresh start. It needs the maintenance window from `docs/plans/dc-02-markdown-ingestion-adapter.md` (Orion stopped, iai daemon stopped). It writes only under `C:\Users\spill\.iai-mcp`, and the vault stays read-only.

1. Back up `C:\Users\spill\.iai-mcp` (done 2026-12-23: `C:\iai-mcp-backup-20261223`).
2. Stop Orion, then `iai-mcp daemon stop`. Confirm `iai status` shows `daemon DOWN`.
3. Move `vault-markdown-ingest-state.json` **and** `vault-markdown-ingest-owner.json` from `C:\Users\spill\.iai-mcp\orion\` into a dated `superseded-<date>` subfolder. Moving only the state file is refused (`owned_store_missing_state_and_pending`). Moving both makes every note "new", and notes still in the store are reinforced rather than duplicated.
4. Plan run (no `--apply`): check that `file_count` and `plan.new` match the vault.
5. Apply run with `--apply --expected-files <count from step 4>`.
6. Wake iai (`wake.signal`, then `schtasks /Run /TN iai-mcp-daemon`) and start Orion.
7. Verify with `scripts/iai/report_store_erasure.py` (read-only, refuses the live store) against a fresh copy: imported notes represented ≈ the vault count, every imported record pinned, 0 tombstoned. Then check recall of a note that had been erased.

Decided 2026-12-23: the import root widens to the whole Obsidian vault, `C:\Personal` (pass `--vault-root C:\Personal`). Hidden folders such as `.obsidian` and `.trash` (Obsidian's deleted notes) are skipped by the scanner. Source names then start with the folder (`Me/...`), so every note is imported under a new `doc:` tag. The 9 surviving records are matched by content and pick up the new tag.

## 6. Upstream

Reported as [CodeAbra/iai-personal-memory-engine#202](https://github.com/CodeAbra/iai-personal-memory-engine/issues/202) on 2026-12-23. The behaviour is reportable because ingested documents are deleted by default without any documentation, and the centrality protection the erasure gate relies on is never populated. The issue text uses only the synthetic reproduction and the aggregate counts above.
