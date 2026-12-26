# Orion status: 2026-12-20 → 2026-12-23 sessions

Owner: Steven. Written by Claude so the next session, human or agent, can pick up without re-deriving anything. First written 2026-12-21 and **corrected 2026-12-23**: the "iai outage" in the first version was normal hibernation, and the cause of the missing notes is now known (section 2).

This document names no notes and quotes no note content. Evidence is counts, dates and code references only.

**Short version.** Reminders, panel layout, voice, vault-note relevance and the Start/Stop Orion launcher are fixed and merged. Live note recall still fails, for three reasons:

1. **iai's forgetting sweep deleted the imported notes.** On 2026-12-08 it marked 2,855 of 2,994 records, and on 2026-12-15 it purged them. 9 of the 249 imported notes remain. The fix is #105, followed by a re-import.
2. **The vault has not been imported since Oct 28**, so newer notes never reached iai (796 notes in the vault vs 249 imported).
3. **When iai is hibernating, Orion's recall gets a stripped-down fallback answer** and reports "no notes" instead of waking iai or saying memory is asleep.

**Update 2026-12-24: notes restored.** #105 (pinning) and #106 (skip hidden folders) are merged. The fresh re-import ran with the root widened to `C:\Personal`: 316 notes, 3,616 chunks (3,549 new, 67 matched existing text), every chunk pinned (3,558 + 58 already pinned), 1,093/1,093 recall self-tests passed. Store grew from 232 to 3,796 records. A note erased in December is recalled again in Orion's chat. The earlier '796 notes' count included a ~500-file third-party repository copy, since removed from the vault; the real note count is 316. Upstream report: CodeAbra/iai-personal-memory-engine#202.

Separately, Obsidian opened to its vault picker on 2026-12-21. Its settings are intact, and the cause is not yet known.

---

## 1. Done and merged

| PR | What it fixed | Notes |
|---|---|---|
| #96 | COMPANION push-to-talk voice on the shared host | Session-change now shows `SESSION CHANGED · TRANSCRIPT DISCARDED`. The physical microphone test (#19) still needs Steven. |
| #97 | Completed reminders no longer offer Resume/Cancel | `TERMINAL_REMINDER_STATES = {"completed"}`; projection adds `mutable`; adapter refuses pause/resume/cancel on finished reminders. Probe: `hud/tests/probe_reminder_terminal_controls.py`. |
| #99 | Secondary panes slid under the right rail | `.workspace-shell > * { grid-column: 1; }` in `hud/static/target-layout.css`. Probe: `hud/tests/probe_workspace_alignment.py`. |
| #101 | DC-02 vault recall injector v0.3.0: notes supplied only when on-topic | Unresolved references with no history → `needs_context` without searching; score margin 0.06; strong-recall threshold 0.85; below it the note must share a word with the question. Design set 0 → 43 of 45, held-out set 0 → 31 of 32. See `docs/hermes/dc02-relevance-2026-12-20.md`. |
| #102 | Start/Stop Orion windows no longer vanish on failure; ownership failures say why | `-PauseOnFailure` on both shortcuts; specific gateway-ownership reasons; Memory tab explains how to start iai Brain by hand. |

### Done on Steven's PC (commands Steven ran)

- Installed `orion-vault-recall-injector` and `orion-vault-actions` 0.4.0 into the COMPANION profile, granted `iai-mcp` in `plugins.entries.<id>.mcp_allowlist`, and hot-reloaded with `hermes plugins enable --no-allow-tool-override`.
- The injector on the PC is the **#103 branch build at `ada2ebf`**, not `main`.
- Reinstalled the HUD and the desktop shortcuts from `790931b`.
- **HERMES DEGRADED cleared.** The cause was disk use at 90.1% against Hermes' 90.0% readiness threshold (`gateway/readiness.py`). Steven freed space and the HUD shows READY.
- **Backups (2026-12-23):** vault `C:\Personal` → `C:\Personal-backup-20261221` (2,053 files, 0 failed; the folder name carries the date of the first attempt). iai store `C:\Users\spill\.iai-mcp` → `C:\iai-mcp-backup-20261223` (279 files, 0 failed, iai stopped during the copy).
- iai woken properly on 2026-12-23 (`wake.signal`, then `schtasks /Run`): daemon UP, 232 records.

---

## 2. Live note recall: findings

### 2a. iai hibernates by design (corrects the 2026-12-21 version)

The first version of this document called iai "dead since Dec 19". That was wrong. iai's lifecycle log (`C:\Users\spill\.iai-mcp\logs\lifecycle-events-*.jsonl`) shows normal parking:

- 2026-12-19: woke 21:43 UTC, went DROWSY after 5 idle minutes, then ran hourly identity audits.
- 2026-12-21 12:21:56 UTC: `SLEEP → HIBERNATION`, trigger `hibernate_on_sleep_cycle_done`.
- 2026-12-23: a bare `schtasks /Run` started the daemon, which exited 0 within a second with nothing in its error log. That is consistent with it restoring the hibernation state, which is by design. iai's own repair path (`doctor/__init__.py`, `_wake_parked_engine`) writes `wake.signal` **first** and then starts the daemon.

**The Orion bug is in the recall path, not iai.** With iai parked, iai's MCP wrapper (`_wrapper/index.js`, `runBankFallback`) answers `memory_recall` from `iai-mcp bank-recall`, whose hits carry no `session_id`. The injector accepts only `vault-study` hits, so it reports `no_scored_vault_hits` ("no matching notes") instead of "memory asleep". The `iai recall` CLI has its own degraded path (`_source: daemon-down-full`) that also drops `session_id`. Always check `_source` first.

### 2b. iai's erasure sweep deleted the imported notes (root cause)

Full evidence and reproduction: **`docs/hermes/iai-erasure-vault-notes-2026-12-23.md`**. In brief:

- Every sleep cycle, iai's erasure agent (`lilli/cycle/sleep_pipeline/_erasure.py`) tombstones records older than 30 days that have not been recalled for 30 days, have stored centrality under 0.02, and are neither pinned nor `never_decay`. Seven days later the optimize step purges them. It is on by default and is not described in iai's README or reference.
- Imported notes are back-dated to the note file's mtime, and the stored centrality column is never populated (always 0.0), so every unrecalled imported note qualifies.
- No sleep cycle ran between 2026-10-26 and 2026-12-08. The first one afterwards marked 2,855 of 2,994 records. The purge on 2026-12-15 removed them, leaving 144 records.
- iai's pin is the documented exemption. A real-iai reproduction shows that a pinned note survives a sweep 31 days later and an unpinned one does not.
- No iai release since 3.3.0 (2026-10-21) changes this.

### 2c. The vault has not been imported since Oct 28

The DC-02 state lists 249 imported notes; the vault holds 796. There is no automatic import. Notes written since Oct 28 never reached iai.

### 2d. Orion's view of the vault is narrower than Obsidian's

Obsidian's vault root is `C:\Personal`; the DC-02 import reads only `C:\Personal\Me`. Other folders and the vault's top-level notes are invisible to Orion. That includes the folder Orion itself writes to, if Orion saves notes outside `Me`. Decide the import root before the re-import.

### 2e. iai issue #199 does not affect Orion

`CodeAbra/iai-personal-memory-engine#199` covers Claude Code's bash capture hook and the `capture-turn-deferred` directory fsync (still present in 3.3.0, `cli/_capture.py`). Orion's Hermes capture hook is Python and writes the `.deferred-captures` spool directly, so neither bug applies. It would apply if iai were ever connected to Claude Code on this PC.

---

## 3. Obsidian incident (2026-12-21, open)

**Symptom.** Obsidian launched to the vault picker instead of the vault. Opening the vault from the picker works, and no notes were lost.

**Evidence.**
- `%APPDATA%\obsidian\obsidian.json` lists the vault (`C:\Personal`, registered 2026-07-01) without the `"open": true` flag that opens it at launch. Re-opening the vault at 07:08 rewrote that file, so the original change time is lost.
- `C:\Personal\.obsidian` is intact. Four settings files were rewritten together at 05:57:00, consistent with Obsidian opening the vault or an Obsidian Sync pull. Obsidian Sync is enabled, and a mobile toolbar arrived through it. The community plugins folder has not changed since 2026-07-01.

**Ruled out.** Claude's PC access was read-only and never covered `C:\Personal` or `%APPDATA%\obsidian`. Orion's scripts stop only processes they started. iai has no Obsidian code. The Obsidian update was installed 2026-11-12. There was no reboot, crash or sign-out after 2026-12-19.

**Leading explanation (unconfirmed).** Obsidian was ended rather than quit normally sometime after 06:38. Open questions for Steven: when did it last open straight into the vault, and was another agent running that morning?

---

## 4. Open PRs

| PR | State | What's left |
|---|---|---|
| **#105** `claude/dc02-pin-vault-notes` | Open | DC-02 pins imported notes (unpins before re-study or fade). Unit tests in CI; 3 opt-in real-iai tests pass locally. Review and merge, then run the re-import (section 5). |
| **#103** `claude/dc02-mcp-error-detail` | Open, held | Last Bugbot run errored without reviewing. **Add before merging:** treat fallback answers (`_source` = `bank-fallback`/`daemon-down-full`, or hits with no `session_id`) as "memory asleep", not "no matching notes", and preferably wake iai the supported way (`wake.signal`, then start). Then get a clean Bugbot run, merge, and reinstall the injector from `main`. |
| **#100** `claude/iai-pack-ownership` | Draft | Run `probe_conversation_windows.py` against the staged hook on the PC. |
| #95 `codex/reminder-recovery-104` | Codex draft | Not resumed. |

---

## 5. What's left, in priority order

**Superseded 2026-12-25 by [the backlog](../backlog.md).** Kept as a record.

Steps that write to the PC are marked **[approval]**.

1. ~~Merge #105~~ (done; #106 too).
2. ~~Fresh full re-import~~ (done 2026-12-24). **[approval]** Procedure: `docs/hermes/iai-erasure-vault-notes-2026-12-23.md` §5. Stop Orion and iai, set aside the DC-02 state **and** owner files, run a plan, then `--apply --expected-files N`, then wake iai. Decide the import root first (2d).
3. **Optional verify** with `scripts/iai/report_store_erasure.py` on a store copy: imported notes represented ≈ vault count, all imported records pinned, 0 tombstoned. Then check recall of a note that had been erased.
4. **Finish #103** with the hibernation handling above.
5. **Automatic sync:** a scheduled incremental DC-02 run so new notes reach iai.
6. **Report upstream to iai.** The issue text uses synthetic reproduction and aggregate counts only.
7. **Obsidian incident:** answer the open questions in section 3.
8. **Lower priority:** the same error-envelope fix for `orion-vault-actions` `orion_vault_retrieve`; rein in Orion's broad file-search fallback; check that old "can't find it" chat records rank below re-imported notes; the physical voice test (#19); #100; #95.

---

## 6. Lessons for whoever works on this next

- **Never `hermes gateway restart` on this PC.** Use `hermes -p default gateway stop` and then Start Orion, or follow `docs/hermes/mem-utf8-windows-resume-2026-12-15.md` §3.
- **Run PowerShell commands in PowerShell, not in the Orion HUD chat.** Orion executes shell commands typed in chat.
- **"daemon DOWN" usually means hibernating.** Wake iai with `wake.signal` and then `schtasks /Run /TN iai-mcp-daemon`. A bare start goes straight back to sleep.
- **iai diagnostics:** always print `_source`. `daemon` is real. `daemon-down-full` and `bank-fallback` are degraded shapes with fields missing.
- **iai forgets.** Anything not pinned, older than 30 days and not recalled for 30 days is tombstoned at the next sleep cycle and purged 7 days later. Keep backups before maintenance.
- **Never publish note names or content** in this repo (it is public). Use counts, dates and code references.
- **Paths:** iai store `C:\Users\spill\.iai-mcp`; DC-02 state `C:\Users\spill\.iai-mcp\orion\`; Obsidian vault `C:\Personal`; Orion vault root `C:\Personal\Me`.
- **Check real exit codes.** Piping pytest through `tail` once hid a failure.
