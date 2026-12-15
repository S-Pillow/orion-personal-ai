# MEM-RECALL on Windows, December 15, 2026

**Isolated integration passed. Live cold wake and automatic context delivery remain open.** The workstation runs iai-pme 3.3.0 with two local compatibility edits. The previously accepted 3.0.8 dependency and its 5.887-second wake measurement remain historical reference points. No new dependency version was promoted.

## Repository reconciliation

The reviewed [#90](https://github.com/S-Pillow/orion-personal-ai/pull/90) head `4e0885f` merged at `3bb4f4fde5130fc6d375e69cd1d6dc0524187f0f` with the same tree. [#89](https://github.com/S-Pillow/orion-personal-ai/pull/89) incorporated that base, reran CI on `99ea3f8` and merged at `5454c58728e98bcc04cf3da9232ff3bd84a18d8c`. The combined tree matched the precomputed merge tree `02ce7af0ef20d0661629caa2fe511b771a5c837b`. Seven and six checks passed respectively. Bugbot was neutral. Neither PR had an unresolved review thread. Both [first](https://github.com/S-Pillow/orion-personal-ai/actions/runs/49541520833) and [second](https://github.com/S-Pillow/orion-personal-ai/actions/runs/49541936042) post-merge source runs passed. No protection or workflow was changed.

## What the two independent experiments show

| Observation | Original 3.3.0 | Corrected 3.3.0 |
| --- | --- | --- |
| Parked wrapper writes a wake signal before automatic doctor | Windows rename collided with existing file. Zero task requests. | Atomic replacement succeeded. One request for the existing iai task. |
| Doctor checks readiness after simulated task launch | Without the prior signal it launched, but reported unbound despite authenticated status. | Authenticated status succeeded over Windows loopback. A failed task or missing listener failed verification. |
| Wrapper checks an already responsive endpoint | Looked for a Unix socket, wrote another signal and requested doctor. | Authenticated the endpoint, no extra signal or doctor. Both status probes rejected invalid test credentials. |
| Session delivery after fixture wake | Worked after the collision was removed in the disposable control. | Synthetic Unicode reached the existing hook with the HEALTHY marker. A status request did not count as user activity. |

The [wake probe](../../scripts/iai/probe_hermes_wake_windows.py) used the actual Windows wrapper lifecycle and IPC source, automatic doctor selector, persisted lifecycle machine and S2 coordinator. Synthetic idle events drove WAKE → DROWSY → SLEEP → HIBERNATION. A new machine reread HIBERNATION with no port, token or signal. The test compressed timers, restricted diagnosis to the parked check, intercepted doctor process creation and replaced Task Scheduler with a fixture. That fixture consumed the signal and started an ephemeral authenticated vendor IPC endpoint with a synthetic session response. It checked persisted WAKE, normal cooldown and cleanup. No real task ran during this experiment. It cannot establish cold process startup latency or full automatic doctor behavior.

The [separate parked recall probe](../../scripts/iai/probe_parked_recall_windows.py) created two synthetic records in an independent encrypted temporary store using the existing cached BGE model. Fresh Lilli storage creation returned Windows access denied. The test selected the vendor stdlib driver matching the workstation's existing SQLite format. No production storage setting changed. One sandboxed CLI attempt timed out. Native runs completed with the copied model cache and offline mode.

| Same two unrelated cues, no daemon IPC | Result |
| --- | --- |
| Native `iai.exe recall --json --limit 2` | Both expected records ranked first. Both results reported `daemon-down-full`. |
| Installed wrapper's isolated `runDirectRecall` | Both expected records ranked first. The wrapper reported `direct-store`. It rewrites the top-level source label. |
| Installed Hermes recall hook | Both first turns returned UNAVAILABLE. Later turns returned identical content for the two cues. The [cache probe](../../scripts/iai/probe_hermes_recall_windows.py) also showed a mismatched pack was rejected. |

The lifecycle file stayed byte-identical in HIBERNATION. No wake signal, port or token appeared in the parked retrieval cycle. This is evidence for direct recall on a synthetic corpus. It does not establish relevance over a personal history. No provenance rewrite, ranking change, reindex, new automatic injection or consent change was introduced.

## Deployment and rollback

Owner-authorized narrow correction, source commit `19d9c3af368f056d1f54703acf333a448c87d480`. The 3.3.0 Windows defects invalidate the assumption that the earlier 3.0.8 wake behavior carries forward unchanged. The [exact-source staging script](../../scripts/iai/stage_wake_330.py) preserves the vendor wrapper, task, doctor policy and six-hour cooldown. It creates no supervisor or additional installed service. The Windows default wrapper now uses its existing token protocol on loopback. Doctor replaces the pending signal and tests authenticated status. This is a local source delta. Reinstalling iai could replace it. Requalify on any changed input hash.

| File under COMPANION's iai package | Before SHA-256 | Installed SHA-256 |
| --- | --- | --- |
| `doctor/__init__.py` | `de692aa90a1161c0cbe6b95e4aab0ab7ef9455000d1a1a1ce1d94f470b01e340` | `03d370dcec51cdd914599208a8ec528d94ece448a8fb5e7bda6711c478c26c19` |
| `_wrapper/index.js` | `9c0bc17a4ddc9b4a9c406cd79d31c355f052a05a6c1e54d31ff9f20db113c720` | `68894bb3255fa3408706c96595e57910056242cae4e156ff86c6651a8522b4cc` |

Both originals matched the protected cold backup before replacement. Neither wrapper nor doctor was active. The update checked hashes and file ACLs. The installed probe passed, the corrected wrapper's read-only status function authenticated to the live daemon and the task's last-run time did not change. The live daemon reported SLEEP. The previously present wake signal was left untouched. Both task XML definitions, manual-off settings, gateway, HUD, Discord and original Ollama process remained intact. No live cold restart was forced.

For a regression, wait for idle Hermes and no active wrapper or doctor. The private rollback control uses the originals under the pre-cutover home, checks both hashes and task identity, and restores only these two files. Run in PowerShell 7 after verifying the control SHA-256 `3a185196d452faea4af5b65244197ad121b4ae9abd757483fd542b99f9370cdd`. Check mode passed. Restore was not needed.

```powershell
$b = Join-Path $env:LOCALAPPDATA 'Orion\backups\pre104-20261215'
$ctl = Join-Path $b 'wake330\wake330-control.ps1'
& $ctl -Mode Check
# Only for rollback after reconciling the running state
& $ctl -Mode Restore
```

Recheck original hashes, authenticated daemon status and task XML after restoring. Do not restore the whole Hermes tree or overwrite canonical iai data for this change.

## Reproduce and resume

Run from the repository root on the qualified Windows host. The wake probe recognizes original and corrected hashes. Its optional second argument selects an explicitly staged package directory. The stage command accepts only the original package and a new output directory.

```powershell
$c = Join-Path $env:LOCALAPPDATA 'hermes\profiles\companion'
python -B -m unittest discover -s tests/iai
python -I -B scripts/iai/probe_hermes_wake_windows.py $c
python -I -B scripts/iai/probe_parked_recall_windows.py $c
python -I -B scripts/iai/probe_hermes_recall_windows.py $c
```

1. Observe natural HIBERNATION independently from direct recall. Confirm absence of the daemon, wrapper and IPC files, and record signal and doctor cooldown state. Do not clear either to force a result. When eligible, time a fresh normal wrapper launch through authenticated daemon readiness and actual first-turn context. Record automatic doctor involvement. Keep manual task launch distinct.
2. Test a supported iai delivery path for the current question without exposing user prompts through process arguments. Distinguish a successful explicit tool call from ambient context. Preserve consent, provenance and the boundary between recalled data and instructions.
3. Keep #83 and #84 separate. No evidence from this pair of cues warrants a ranking change. Full dependency promotion and the separate voice and Phase 6 work remain outside this check.
