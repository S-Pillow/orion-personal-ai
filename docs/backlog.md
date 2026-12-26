# Orion backlog

The one list of what is left. Last updated 2026-12-26. Add new work here, and remove an item in the PR that finishes it. Name no private notes or note content: this repository is public.

## Do next, in this order

1. **Upgrade the PC to Hermes v1.1.1.** Orion is [qualified for it](hermes/hermes-v111-qualification-2026-12-26.md) on Linux. Left: an operator script for the backup, install and way back, a Windows check, and Steven's approval. Do not run `hermes update`.
2. **Reminder recovery.** The unfinished probe in #95 now runs from `compat/hermes/probe_reminder_recovery.py` and passes on both versions. Left: run it on Windows during the upgrade, then close #95.
3. **Memory mix-ups between open chats** (#100, draft). #109 fixed a chat's first message; this covers later ones. The staging script must be updated for the hook hash that #109 installed.
4. **Close or finish old GitHub items.** 16 PRs and 3 issues were open on 2026-12-25, most from August to November. Check each against `main` before closing. #63 (note retrieval) looks finished.

## Smaller fixes

- `orion_vault_retrieve` in `orion-vault-actions`: give the clear errors that the recall injector now gives.
- Rein in Orion's broad file search when no note matches.
- Orion saves skills to its own library without being asked. Decide whether to turn on Hermes' approval step (`skills.write_approval`).
- Hermes' bundled Obsidian skill looks in `Documents\Obsidian Vault` because `OBSIDIAN_VAULT_PATH` is not set. Point it at the real vault or turn the skill off.
- Check that old "couldn't find it" chat records rank below the notes themselves.
- `scripts/iai/stage_query_330.py` refuses the hook installed by #109. Update or retire it.
- Replace `iai-hidden.vbs` before Windows removes VBScript. Hermes' gateway launcher has the same dependency.

## Needs Steven

- **Voice** (#19): test push-to-talk with the real microphone.
- **Hidden iai window** (#112): confirm that no blank window appears after a PC restart.
- **Obsidian** opened to its vault picker on 2026-12-21, cause unknown. Has it happened again?
- **Disk space:** delete the two `C:\iai-mcp-scratch-*` folders. Keep the backups.

## Bigger ideas, not started

- **Summonable Orion screen** (#24): bring Orion's display up on demand.
- **Richer companion experience** (#86): a roadmap proposal to review.
