# Hermes 1.1.1 qualified for Orion, not yet installed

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

## Not tested

Windows itself, Discord, the real model, real iai, real speech, and the owner's actual profile, settings and history.

## Upgrade plan for the PC (needs owner approval)

The [1.0.4 cutover](hermes-v104-production-cutover-2026-12-15.md) is the model. These steps still need a reviewed operator script.

1. Install the HUD from `main` first. It accepts both versions.
2. Stop Orion. Confirm that no Hermes process remains and iai is asleep.
3. Back up the whole Hermes home and both scheduled tasks. Check free disk space first.
4. Stage the pinned v1.1.1 source, apply the patch and run `qualify.py` with its Python on Windows. Stop here if it fails.
5. Install with the vendor `install.ps1` stages used for 1.0.4 (`venv`, `python-deps`, `products`), then the `discord` extra. Do not let it re-register the gateway task.
6. Confirm the task still allows demand start with sign-in triggers off, and that plugin auto-update and lazy installs are still off.
7. Start Orion. Check chat, a note by title, a note by content, a reminder, the mobile app and Discord.
8. To go back, stop Orion and restore the backup as a whole.
