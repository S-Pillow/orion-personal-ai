# Orion backlog

The one list of what is left. Last updated 2026-12-26. Add new work here, and remove an item in the PR that finishes it. Name no private notes or note content: this repository is public.

## Do next, in this order

1. **Upgrade the PC to Hermes v1.1.1** with the [upgrade script](hermes/hermes-v111-qualification-2026-12-26.md#upgrade-script), rehearsed on Windows. Left: Steven runs it. Do not run `hermes update`.
2. **Reminder recovery.** The unfinished probe in #95 now runs from `compat/hermes/probe_reminder_recovery.py` and passes on both versions. Left: run it on Windows during the upgrade, then close #95.
3. **Memory mix-ups between open chats** (#100, draft). #109 fixed a chat's first message; this covers later ones. The staging script must be updated for the hook hash that #109 installed.
4. **Make Orion look better** (Steven's request, straight after the upgrade). Show two or three looks to choose from, then build one. Keep the [Astra glass orb and eyes](design/astra-core-baseline.md); add light, movement and reactions to what Orion is doing. It must slow down when idle and stop when hidden, because the local model needs the graphics card.
5. **Floating mini Orion.** A small always-available window, after the new look. Already planned as EXP-COMPACT in #86.
6. **Close or finish old GitHub items.** 16 PRs and 3 issues were open on 2026-12-25, most from August to November. Check each against `main` before closing. #63 (note retrieval) looks finished.

## Smaller fixes

- `orion_vault_retrieve` in `orion-vault-actions`: give the clear errors that the recall injector now gives.
- **Orion answered a question with `[SILENT]`** (2027-01-01). That is Hermes' code for "send nothing". The source is not known: Hermes 1.1.1's scheduling tool mentions it, but that text is loaded only when Orion looks the tool up. Have the HUD say plainly that Orion gave no answer, and find where the model got it. Scheduled jobs still need it.
- Rein in Orion's broad file search when no note matches.
- **Reminders made in chat** go through Hermes' own scheduler tool. The Reminders tab lists only those made in the tab (`ORION_REMINDER_V1`), and a chat reminder reaches Discord only if Hermes has a Discord home channel. Make both ways show in the tab and use the configured reminder channel, and replace "scheduler state unknown" with the real state.
- **Chat display:** Hermes' own retry note ("[System: The previous response was cut off…") appears as if Steven had typed it, and quoted lines show a raw `>`. Hide the first and format the second.
- **Garbled tool commands:** on 2027-01-01 the local model wrote a malformed tool call (Ollama: "qwen3.5 tool call parsing failed"). Hermes reported it as a network error, retried, and it worked. Check how often it happens, and whether a newer Ollama fixes it.
- Orion saves skills to its own library without being asked. Decide whether to turn on Hermes' approval step (`skills.write_approval`).
- Hermes' bundled Obsidian skill looks in `Documents\Obsidian Vault` because `OBSIDIAN_VAULT_PATH` is not set. Point it at the real vault or turn the skill off.
- Check that old "couldn't find it" chat records rank below the notes themselves.
- `scripts/iai/stage_query_330.py` refuses the hook installed by #109. Update or retire it.
- Replace `iai-hidden.vbs` before Windows removes VBScript. Hermes' gateway launcher has the same dependency.

- **Very large notes:** asking for a note by title supplies only its first 2,000 characters. Pick the passages that match the question instead.
- **Link triage on request:** go through a note's unread links and suggest keep, drop or related notes. Steven decides; nothing runs in the background.

## iai updates, before the new layout

The [plan](hermes/iai-update-notice-2027-01-01.md#plan-for-iai-updates-agreed-with-steven): stop Orion updating iai itself, show updates in the Memory tab, upgrade to iai 3.3.1 with a tested script, then an **Update iai** button that only Steven can press. iai 3.3.0 can delete old, rarely used memories at night; 3.3.1 stops that.

## Needs Steven

- **Voice** (#19): test push-to-talk with the real microphone.
- **Hidden iai window** (#112): confirm that no blank window appears after a PC restart.
- **Obsidian** opened to its vault picker on 2026-12-21, cause unknown. Has it happened again?
- **Disk space:** delete the two `C:\iai-mcp-scratch-*` folders. Keep the backups.

## Bigger ideas, not started

- **Summonable Orion screen** (#24): bring Orion's display up on demand.
- **Richer companion experience** (#86): a roadmap proposal to review.
