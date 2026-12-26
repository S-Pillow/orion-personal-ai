# Hermes 1.1.1 for Orion: qualified, upgrade script ready, not yet installed

**The live PC stays on 1.0.4.** Do not run `hermes update`: it does not carry Orion's patch.

## Result

Hermes v1.1.1, commit `4f19896848cf7d09d934ec99c12f1c2e6c7de6ec`, works with Orion on Linux with Python 3.14.6, synthetic data and stub model and iai servers. Orion's patch for it is `compat/hermes/v1.1.1-orion.patch` (SHA-256 `54d42698420f69de6b371a2b5b8f6bab0ddf436ca25ec57b2238abc8be05ed82`).

| Area | 1.1.1 | What changed for Orion |
|---|---|---|
| Orion patch | Applies to the same five files | One conflict in the capability list, resolved by keeping both sides |
| Memory hooks | Pass | `agent/shell_hooks.py` became a package. Payload, reply and approval file are the same, so existing approvals carry over |
| Orion plugins | Pass | None |
| Reminders | Pass | The HUD now accepts 1.0.4 and 1.1.1, each pinned to its exact patched source |
| Reminder recovery | Pass on both versions | The probe from #95, made portable |
| Voice routes | Pass with stubbed speech | None |
| Scheduled-task launcher | Compared in source only | The task and launcher that Start Orion verifies are unchanged |
| Settings | Migrates from version 59 to 61 | 1.0.4 still started on the migrated home in the rehearsal |

Going back to 1.0.4 worked with the upgraded home as it was and with the backup restored. Chats, reminders and approvals survived each step.

## How to repeat it

```text
python -I -B compat/hermes/qualify.py <patched-source>
python -I -B compat/hermes/probe_reminder_recovery.py <patched-source> [--save-failure]
python3 compat/hermes/rehearse.py 1.0.4=<source>=<python> 1.1.1=<source>=<python>
```

Use each version's own Python environment. For the next Hermes release, add its commit and patch to `qualify.py` and to `QUALIFIED_RELEASES` in `hud/reminder_adapter.py`.

## Upgrade script

`scripts/hermes_upgrade/Upgrade-Hermes-111.ps1` runs on the PC in steps: `-Check`, `-Prepare`, `-Apply`, `-Verify` and `-Undo`.

- `-Prepare` downloads the pinned commit, applies the reviewed patch, builds it in a separate folder and runs `qualify.py` and the reminder probe there. Orion can stay open.
- `-Apply` refuses while anything uses the Hermes folder. It renames the original folder aside, upgrades a copy, and checks the version Orion accepts, Discord support, that no setting was lost and that both scheduled tasks are unchanged. If any step fails, the original folder is renamed back.
- `-Undo` renames the original back later. Chats and reminders made on 1.1.1 stay in the folder it sets aside.
- It never runs `hermes update`, never starts or stops Orion or iai, and never deletes a backup.

**Rehearsed on Windows** by `.github/workflows/hermes-upgrade.yml`, on a disposable machine with the real 1.0.4 install, its real gateway launcher and Orion's HUD: refuse before preparing, refuse while in use, a deliberately broken upgrade restored, the restored 1.0.4 used, a good upgrade used with the earlier chat and reminder, undo, and 1.0.4 used again. All 49 checks passed on 2026-12-26.

## Not tested

A Discord connection, the mobile app, the real model, real iai, real speech, a standard (non-administrator) account, and the owner's actual profile, settings and history.
