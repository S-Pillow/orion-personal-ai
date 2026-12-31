# Orion backlog

The one list of what is left. Last updated 2026-12-31. Add new work here, and remove an item in the PR that finishes it. Name no private notes or note content: this repository is public.

## Do next, in this order

1. **Finish checking Hermes v1.1.1.** Installed and verified on the PC on 2026-12-26, and a note question was answered correctly. Left: a reminder reaching Discord, a chat in Discord, the phone app. Do not run `hermes update`.
2. **Reminder recovery.** The unfinished probe in #95 now runs from `compat/hermes/probe_reminder_recovery.py` and passes on both versions. Left: run it on Windows during the upgrade, then close #95.
3. **Memory mix-ups between open chats** (#100, draft). #109 fixed a chat's first message; this covers later ones. The staging script must be updated for the hook hash that #109 installed.
4. **Make Orion look better** (Steven's request, straight after the upgrade). Looks were drawn on 2026-12-28, and Star chart with a hologram and a My day page on 2026-12-31. Steven picks one, then build it. Keep the [Astra glass orb and eyes](design/astra-core-baseline.md); add light, movement and reactions to what Orion is doing. It must slow down when idle and stop when hidden, because the local model needs the graphics card.
5. **Floating mini Orion.** A small always-available window, after the new look. Already planned as EXP-COMPACT in #86.
6. **Close or finish old GitHub items.** 16 PRs and 3 issues were open on 2026-12-25, most from August to November. Check each against `main` before closing. #63 (note retrieval) looks finished.

## Ideas from Bragnan

[Bragnan](https://github.com/ndnci/bragnan) is another self-hosted assistant, reviewed at `29a85fa` on 2026-12-31. Steven wants many of its features. Its code is Apache 2.0, so parts can be reused with its license and notices kept; its name and logo cannot. Bragnan itself runs on Linux through Docker or WSL, so Orion borrows from it and does not install it.

**With the new look**

- **Hologram:** the orb projects a small moving picture of what Orion is doing. The HUD already receives `tool.started` and `tool.completed`. Bragnan's drawings (`packages/presence/src/hologram`) are plain canvas code to build on. It shows the kind of action, never its content.
- **Steps in plain words:** what Orion has done and is doing now, in place of raw tool names.
- **An orb color for each state:** listening, thinking, working, waiting for you, failed.

**Next, mostly from things Orion already has**

- **My day page:** reminders, things waiting for approval, recently changed notes and recent chats.
- **Morning brief:** a scheduled Hermes job that writes the My day summary and can send it to Discord.
- **Add an instruction while Orion works:** Hermes has `/v1/runs/{run_id}/steer`; the HUD does not use it yet.
- **Edit a question and ask again:** Hermes can fork a session.
- **Search everything:** one box for chats, notes and reminders.
- **Richer answers:** sortable tables, charts and checklists in replies.

**Bigger, one at a time**

- **Goals:** Orion keeps working for several turns until it is done. Hermes has `/goal`; it is not known to work through the HUD. This is the deferred Persistent Goal Mode, so the PRD must be updated first.
- **Memory review:** suggested merges, corrections and things to forget, all approved by Steven. Vault notes stay protected.
- **Memory map:** people, projects and notes as a star map.
- **Notes from a recording:** transcribe on this PC, then a summary and action items.
- **Tasks board and simple tables** for lists such as projects or expenses.
- **Deep research** with a time limit and sources.
- **Email and calendar,** read-only at first.
- **Private chat** that is not remembered.

**Not planned:** bank and health data, phone calls, joining video calls, team accounts, robot and model training.

## Smaller fixes

- `orion_vault_retrieve` in `orion-vault-actions`: give the clear errors that the recall injector now gives.
- Rein in Orion's broad file search when no note matches.
- Orion saves skills to its own library without being asked. Decide whether to turn on Hermes' approval step (`skills.write_approval`).
- Hermes' bundled Obsidian skill looks in `Documents\Obsidian Vault` because `OBSIDIAN_VAULT_PATH` is not set. Point it at the real vault or turn the skill off.
- Check that old "couldn't find it" chat records rank below the notes themselves.
- `scripts/iai/stage_query_330.py` refuses the hook installed by #109. Update or retire it.
- Replace `iai-hidden.vbs` before Windows removes VBScript. Hermes' gateway launcher has the same dependency.

- **Very large notes:** asking for a note by title supplies only its first 2,000 characters. Pick the passages that match the question instead.
- **Link triage on request:** go through a note's unread links and suggest keep, drop or related notes. Steven decides; nothing runs in the background.

## Needs Steven

- **Voice** (#19): test push-to-talk with the real microphone.
- **Hidden iai window** (#112): confirm that no blank window appears after a PC restart.
- **Obsidian** opened to its vault picker on 2026-12-21, cause unknown. Has it happened again?
- **Disk space:** delete the two `C:\iai-mcp-scratch-*` folders. Keep the backups.

## Bigger ideas, not started

- **Summonable Orion screen** (#24): bring Orion's display up on demand.
- **Richer companion experience** (#86): a roadmap proposal to review.
