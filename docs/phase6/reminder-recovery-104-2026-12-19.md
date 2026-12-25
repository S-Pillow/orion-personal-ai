# Reminder recovery on Hermes 1.0.4 — December 18–19, 2026

[The P6-06 plan](p6-01-closure-and-p6-02-07-plan.md#8-p6-06--live-reminder-acceptance) remains open. Hermes owns jobs, dispatch, execution history and delivery. Times below are Eastern. The tests used fixed synthetic output under COMPANION's scripts directory, the native `--no-agent` path and local-only failure reporting. No user-authored message became executable code. No default Discord destination was configured.

## One authorized Discord message

The configured application, server and text channel matched the owner's supplied identifiers. The channel denied visibility to the everyone role. There were no existing scheduled jobs. The active scheduler heartbeat was current.

One labeled synthetic job used an explicit Discord destination, `1m`, `--repeat 1`, `--catch-up off` and `--no-wrap-response`. Scheduled December 18 at 16:51:15, claimed 16:51:42, completed 16:51:43. The native ledger recorded one execution with delivery outcome `delivered`. A December 19 read found the same sole row and a disabled completed job with no next occurrence. This is Hermes delivery evidence. It does not establish a human read receipt or exactly-once end-to-end semantics. No other job targeted Discord.

## Manual-off behavior

**A duration is an interval in this version.** The native `cron.jobs.parse_schedule` treats `1m` as every minute even with `--repeat 1`. The cap limits completed runs. A later slot can still fire when the original slot is skipped. Use an ISO timestamp with offset and verify `schedule.kind == "once"` when the occurrence itself must expire.

### December 18 interval control

Two local-only intervals capped at one execution were due at 17:00:28 and 17:00:31. The verified idle gateway was offline by 16:59:42. Its scheduler heartbeat remained unchanged through 17:02:32. No job executed during shutdown. Both jobs finished disabled with no future slot.

| Policy | Native evidence |
| --- | --- |
| Catch-up off | Recorded three missed slots. The scheduler assigned a new 17:03:54 slot. It ran at 17:04:54. |
| Catch-up on | Recorded two missed slots collapsed into one catch-up. It ran at 17:02:54 against the 17:00:31 instant. |

Both completed executions recorded suppressed delivery. The missed and completed rows reflect separate events. Counting rows alone would overstate the number of sends.

### December 19 timestamped one-time control

The installed scheduler reported `kind=once` for both ISO timestamps with explicit UTC offset. The idle shared host was stopped through Hermes before the scheduled 16:40:44 occurrence. The registered gateway task was idle by 16:40:08. The listener stayed absent at the checks, scheduler heartbeat remained unchanged through 16:42:45, and a read after the due time while offline found both jobs pending with no execution rows. The test waited for the native 120-second expiry boundary and then demand-started the original task. API and Discord reconnected on the shared host.

- Catch-up off produced one `missed` occurrence at 16:43:06 and no execution. The retired job disappeared from the active job store. A UI listing only jobs will miss this evidence.
- Catch-up on claimed the original occurrence at 16:43:06 and completed at 16:43:07 with suppressed delivery. It remained disabled with no next run.
- The earlier Discord job still had exactly one execution. Neither new test targeted Discord. No task definitions, clocks or scheduler policies were changed.

## Disposable fault tests

Run `python -I -B scripts/phase6/probe_recovery_104.py <qualified-Hermes-PM-python.exe>` on Windows. [The probe](../../scripts/phase6/probe_recovery_104.py) runs separate processes against a temporary synthetic store. A Python audit hook rejects socket operations and callbacks are local stand-ins. No live profile was given malformed data or an interrupted delivery.

- A stale one-time job produced missed evidence and was retired. Its opted-in sibling was due once. A second claim of the same occurrence lost. A paused job did not fire.
- Duplicate enqueues did not duplicate callbacks. A failed callback produced a failed delivery despite completed execution. Two sibling sends succeeded. Another drain and restart produced no replay. A separate failed execution retained its timeout classification after a second finish attempt.
- A process exited with a running execution and claimed send. The next process recovered it once with classified `unknown` execution and `unknown` queue state. The delivery field in the execution row was empty. Missing evidence must not imply success or trigger automatic re-send.
- Unparseable job bytes survived load and save attempts unchanged. Both operations failed closed.

## HUD boundary

[#59](https://github.com/S-Pillow/orion-personal-ai/pull/59) at `d887d59` conflicts with main and pins Hermes 0.20.6. Its validator refused this installed source at the P6-03 preservation check. The older validator counts specific call sites and assumes `scheduled_at` and literal schema migrations. The current ledger uses `scheduled_instant` and migration helpers. On a synthetic missed row containing only the new timestamp key, the old execution projection lost the scheduled time. Its attention helper returned `none` for a completed job with that latest missed row. The old create path forwards the schedule string, so a bare duration could also recur. The behavioral probe does not justify disabling the validator.

Next qualify the existing adapter for 1.0.4, including missed evidence after retirement, an absent outcome on interrupted execution, a failed delivery on completed execution and the interval versus one-time distinction. Reconcile the shared COMPANION route and verify the HUD projection after reconnect before accepting CRUD. Keep the owner-selected destination explicit and private. No additional scheduler or hidden watcher is required.

## Post-delivery save failure

Run `python -I -B scripts/phase6/probe_recovery_104.py <qualified-Hermes-PM-python.exe> --save-failure`. The isolated native scheduler claimed one timestamped occurrence. A synthetic callback recorded the effect locally and the ledger recorded delivery. An injected replacement error at the jobs.json commit in mark_job_run propagated and left the previous file byte-for-byte intact. A fresh process recognized the completed occurrence, rejected a second claim even with the temporary claim lease discounted, and found no due replay or second queue callback. The local effect count stayed at one.

This establishes recovery for a completed, ledger-backed occurrence when the subsequent job-store replacement fails. It cannot prove exactly-once delivery after a remote send with no durable acknowledgment. Keep interrupted delivery unknown and require deliberate reconciliation. #97 carries the 1.0.4 HUD port of #59. No external message or live scheduler change was involved in this additional control.
