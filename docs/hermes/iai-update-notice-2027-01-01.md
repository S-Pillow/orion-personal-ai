# Orion tried to update iai by itself, 2027-01-01

**Symptom.** Steven typed "Hi" in a new chat. Orion answered that iai 3.3.1 was available and ran `iai-mcp self-update` in its terminal. The command was not found there, a second try to locate it failed, and Orion gave up. Nothing was updated.

**Cause.** iai 3.3.0 adds "iai-pme 3.3.1 is available (installed 3.3.0) — run `iai-mcp self-update`…" to the text that `iai-mcp session-start` prints (`session.py`, `version_check.pending_update_line`). The COMPANION recall hook puts that text in front of a chat's first message, and the local model treated it as an order. iai 3.3.1 does the same. It started now because 3.3.1 was published on 2026-12-30.

**Change.** `scripts/iai/update_guard.py`, run by the owner:

1. The recall hook drops that one paragraph. Everything else from iai still arrives.
2. Hermes' own `approvals.deny` list refuses the usual ways to update iai or Hermes. Hermes checks it before any approval mode. Existing rules are kept. The owner's own PowerShell is not affected.

Both files are backed up under `Orion\backups\update-guard-*`. If a step or a check fails, both are put back.

**Checked.** With real Hermes 1.1.1 in a disposable home: the rules are saved, `hermes approvals test` reports the update commands as blocked and ordinary ones as not blocked by these rules, and a second run changes nothing more. The exact installed hook was run before and after: the notice is present before and absent after.

**Limits.** The rules match commands by their text. They stop the ordinary terminal commands, not every conceivable way to replace files. Python scripts that Orion writes go through Hermes' separate approval check instead. After installation the hook hash is `0bc1261962c507657c0cf18f86f346dafe579bd5748819311e167518de94ecc0`, so `stage_new_chat_330.py`, `stage_query_330.py` and the draft in #100 refuse it until they are updated.

## Plan for iai updates, agreed with Steven

1. This guard.
2. The Memory tab shows the real installed version and says when a newer one is out. It has no button yet.
3. Test iai 3.3.1 with Orion's fixes and build an update script with a backup, checks and an undo. Steven runs it. This comes before the new layout: by its release notes, 3.3.0's nightly sleep hides rarely recalled memories older than 30 days and deletes them 7 days later, and 3.3.1 stops that. Imported vault notes are already protected.
4. An **Update iai** button in the Memory tab that runs that script. It appears only for a version tested with Orion, and only Steven's click can start it, never Orion. The HUD cannot start or update anything today, so this needs its own security review.
