# MEM-RECALL on Windows, December 15–18, 2026

**Live parked retrieval, natural demand wake and automatic later-turn delivery passed for the recorded scope.** The workstation runs iai-pme 3.3.0 with local wrapper, doctor and recall-hook adaptations. The accepted dependency remains 3.0.8. No new dependency version was promoted.

## Merge record and roadmap

On December 18, [#91](https://github.com/S-Pillow/orion-personal-ai/pull/91) merged at [db9a37e](https://github.com/S-Pillow/orion-personal-ai/commit/db9a37e7b8db4c2569918fa3f66b8cd531e61a65) after [#90](https://github.com/S-Pillow/orion-personal-ai/pull/90) (`3bb4f4f`, compatibility) and [#89](https://github.com/S-Pillow/orion-personal-ai/pull/89) (`5454c58`, operator and host integration). The merge tree matched reviewed head `fc39fcf`. All six GitHub checks passed, including [source tests](https://github.com/S-Pillow/orion-personal-ai/actions/runs/50241778082) and [CodeQL](https://github.com/S-Pillow/orion-personal-ai/actions/runs/50241772649). Fourteen focused local tests covered query delivery and wake staging. The live evidence below is specific to this workstation.

| Component | Disposition | What remains |
| --- | --- | --- |
| [Hermes 1.0.4](hermes-v104-production-cutover-2026-12-15.md) and [MEM-UTF8](mem-utf8-serialization-qualification.md) | Accepted with the documented local changes | Preserve the pinned source, compatibility patch and recovery copies. |
| iai-pme | Accepted baseline 3.0.8. Installed 3.3.0 with local doctor, wrapper and hook changes | Reconcile all three changes before replacement. Full version qualification remains separate. |
| MEM-RECALL | Accepted for one natural authenticated wake, an independent parked read and routed automatic later-turn delivery | First-turn availability depends on IPC. Wake timing does not guarantee first-turn context. No automatic start on generic status failure. |
| [MEM-RANK](mem-rank-windows-2026-12-18.md) | Synthetic investigation recorded | Cue wording and competing records affected native rank. The specific live identifier miss remains unresolved. Preserve thresholds, corpus, lifecycle and ranking in production. |

The next product areas are live voice and reminder recovery. The proposed [companion roadmap](https://github.com/S-Pillow/orion-personal-ai/pull/86) remains separate from the approved v2.9 baseline.

## December 18 live automatic delivery

**Pass with a relevance limitation.** COMPANION now uses the [reviewed Windows adaptation](../../scripts/iai/stage_query_330.py) from [542e17b](https://github.com/S-Pillow/orion-personal-ai/commit/542e17ba9be542628b458bc290679310dcf85f6c). The hook augments eligible later turns via iai's authenticated IPC when available. First-turn startup and offline cache behavior remain unchanged. A parked read stays available through the native CLI. The hook never starts an additional wrapper or opens the store for a second lookup.

The owner authorized activation after staging. The local model and listener, routed command, idle host, source hashes, task definitions and permissions were checked first. Private backups cover the active recall script, its matching package template and the original consent record. The active script and template were replaced individually under a COMPANION park. Both changed from `d3f862a0f975492d94bdaafc859a2d5fe174e8e6ea7898c18c4053348db6966d` to `1f29187b1860d1d9e49559ada4cd9ad06c9a5319962c3a8c70abc38592f664a2`. Effective file ACLs matched the recorded originals. The pair is not a single atomic filesystem transaction.

Hermes's `shell_hooks.revoke` and `record_consent_from_config` refreshed the previously approved recall command only, with explicit opt-in on that single entry. The recorded mtime matched the new script. Capture approval was unchanged. The native `hermes -p companion gateway stop` and `start` operations parked and reloaded COMPANION on the same shared host. The following live evidence confirms the newly loaded behavior under OR-MEM-015. No global hook auto-approval was enabled.

### Routed evidence

A single synthetic session went through the local COMPANION API and configured Ollama model. Each turn returned HTTP 200 and an OK reply. There were no tool messages. Only redacted measurements of the API-bound user context were recorded. Ordinary local session persistence and native capture can occur.

| Turn | Trimmed appended characters | Observation |
| --- | ---: | --- |
| First | 3,109 | HEALTHY startup payload, no per-turn query block. |
| Later, marker plus reply instructions in the message | 873 | Fenced recall block. The target was absent from the rendered excerpt. Replaying the same cue through native IPC produced exactly the injected block. The target was 29th of 30 returned hits. |
| Later, same marker alone with separate API instructions | 1,699 | Fenced recall block contained the known test marker **after removing the typed prompt**. The independent native comparison for this cue found the marker at positions 1, 2, 3 and 37 of 41. |

The renderer selects at most three hits. A hit can contain several Markdown lines. The native client can return more hits than the request's limit. Neither line counts nor the presence of the marker in the original question were used as proof of injection. Both query blocks were within budget, with no spill preview, replacement character or degraded marker observed. The cookie-authenticated HUD returned the synthetic session without the private sidecar field or recall tags. This verifies delivery on this route. It does not establish general recall accuracy or prove how a model used the supplied text. No prompt rewriting, score adjustment, filtering of ranked hits, reindex or store repair was applied.

COMPANION startup itself created a normal wrapper and the vendor task ran at 01:34:41 Eastern. Persisted lifecycle was WAKE at 01:34:43. No manual daemon start or cooldown adjustment occurred. After the third turn, both profiles were served, API and Discord were connected, one daemon-owned loopback IPC listener and one wrapper were present, no doctor was active and the original task XML still matched. The wake-specific rollback checker correctly refused to operate with an active wrapper. Its two installed source hashes matched the retained candidates by read-only comparison. The **separate hook** rollback check passed.

### Hook rollback

In PowerShell 7 on this workstation, use the private control after verifying its SHA-256. Check mode is read-only. Restore requires the matching idle shared host, current task definitions and unchanged recovery inputs. It parks COMPANION, restores the two original hook artifacts, refreshes only that command's consent through Hermes and brings the profile back. Keep the historical consent copy for comparison. Do not copy an old allowlist over newer approvals.

```powershell
$q = Join-Path $env:LOCALAPPDATA 'Orion\backups\pre104-20261215\query330-20261218'
$control = Join-Path $q 'query330-control.ps1'
if ((Get-FileHash $control).Hash -ne '92F340C17D0186ABDFDEA4A71934115B98F22C7B2F1D19629A22DCCB31A8053F') { throw 'Control drift' }
& $control -Mode Check
# Only if rollback is required
# & $control -Mode Restore
```

Restore was not needed. The updated staging utility reproduces the installed digest from the backup, or copies the already-qualified hook to a new isolated destination. Seven focused tests passed. The historical probe guards recognize both reviewed versions and continue to reject unreviewed inputs. Reconcile all three local compatibility changes before any future reinstall or upgrade.


## December 17 independent parked read

**OR-LIFE-003a passed on the installed 3.3.0 CLI.** After the prior wake test, a separate clean cycle completed December 16 at 03:29:21 Eastern. The persisted lifecycle entered non-shadow HIBERNATION at 03:29:21.372. On December 17 at 02:55:26 and immediately before the read at 02:56:28, the vendor task was Ready. No daemon or wrapper was running. No wake signal, port or token existed. A preflight comparison initially mixed Windows time types. Normalizing both to DateTimeOffset fixed that check before any retrieval ran.

The single live read reused the [historical synthetic marker](../phase1/hibernation-test-b-2026-09-07.md) and the [accepted provenance contract](../phase1/or-life-003a-provenance-decision-2026-09-07.md). A private subprocess ran COMPANION's `iai.exe recall ORION_CAPTURE_FRESH_GATEWAY_20260829 --limit 5 --json` against the canonical store with the model cache offline. Its stdout and stderr stayed in memory. Do not print the raw response or put private prompts in command arguments.

- Exit zero after **3.249 seconds**. Valid JSON. All five hits and the top-level response reported `daemon-down-full`. The marker appeared in positions 1, 2 and 3.
- No signal, IPC file or lifecycle change was observed in 20 ms polling. At 02:56:32 the lifecycle file was byte-identical, the task remained Ready, daemon and wrapper counts were zero and the doctor timestamp was unchanged. Task Scheduler still reported December 16 at 02:59:07 as its last run. Both task definitions matched their backups.
- This establishes retrieval for a known marker without demand wake. It does not measure general relevance or prove the store is byte-identical. Native reads can emit telemetry. The earlier December 16 demand-wake measurement remains a separate result.

## December 17 staged Windows delivery

**The authenticated later-turn path passed in isolation.** The [staging utility](../../scripts/iai/stage_query_330.py) requires the approved active Python adapter and its matching deployment template, plus the reviewed 3.3.0 IPC, CLI and renderer hashes. It writes one new file outside COMPANION. The output SHA-256 was `1f29187b1860d1d9e49559ada4cd9ad06c9a5319962c3a8c70abc38592f664a2`. No live hook, consent record, scheduler setting or gateway changed.

The candidate leaves first-turn session startup and cache selection in place. On an eligible COMPANION later turn it follows iai's per-turn accelerator contract. It takes at most 512 characters of the current question from Hermes stdin, requests `memory_recall` with limit 3 through the authenticated Windows client, and appends the native renderer's complete block inside a Hermes memory fence. It preserves availability and correction lines. The question never becomes a subprocess argument. No query is added for a foreign profile, identified child or kanban task, disabled accelerator, custom endpoint, absent or partial IPC, rejection, timeout, failed rendering or a combined result over 10,000 characters. The original cache is retained. The guard limits the new addition only. It cannot prevent an original cache that already exceeds the host limit from spilling.

The [isolated probe](../../scripts/iai/probe_query_delivery_windows.py) used the Hermes 1.0.4 `shell_hooks.run_once` test path, native user-message composition, spill handling and output fencing. The temporary encrypted store used synthetic data only. Both unrelated questions returned the matching first record alongside unchanged session cache. Subprocess times were 1.451 and 1.118 seconds. The vendor's cold-structural degradation marker remained visible. The recalled block was removed by Hermes's simulated response scrubber. A 9,889-character cache survived intact. Wrong credentials, partial IPC, absent IPC and empty input preserved the baseline cache. No wake action ran. Six [focused tests](../../tests/iai/test_stage_query_330.py) passed, including exact size, rejection, timeout, routing and input-hash cases.

**Staging limitation.** This local adaptation uses package internals behind the supported Hermes target. The unmodified vendor target lacks automatic Windows query delivery. Parked reads use the existing native read path. The compact offline result loses temporal metadata. Starting another `iai-mcp-core` process to recover richer metadata would open a separate store handle and can seed identity on startup. Neither approach is used as an automatic substitute. Recheck these assumptions on a dependency change.

Before live activation, verify the routed profile and effective context budget, preserve both current hook files and their ACLs, and use the supported consent process for any changed approval. The Hermes shell registry checks event and command pairs. An unchanged command does not prove review of changed file contents. For live acceptance under OR-MEM-015, verify the loaded code via supported gateway restart or demonstrated reload, then compare synthetic later-turn context metadata while IPC is available. Preserve the independent read path. Do not wake the daemon just to exercise a parked hook. If a deployed candidate regresses, restore only the verified hook originals and effective permissions, reconcile consent, and verify the loaded version again.


## December 16 natural Windows demand wake

**OR-LIFE-003b passed for one real overnight episode on the locally corrected 3.3.0 installation.** All times are Eastern. The clean cycle completed at 02:00:16.118 and non-shadow HIBERNATION began at 02:00:16.123. At 02:56:48 the registered task was Ready, its previous run was December 15 at 05:34:44, and the daemon, wrapper, port and token were absent. Doctor's cooldown had expired naturally. Unlike the [3.0.8 baseline](../phase1/hibernation-test-a-2026-09-07.md), an old signal from December 15 at 05:47:13 remained. It predated hibernation and was left in place. The fresh wrapper wrote a separately observed signal that identified its own PID.

After checking task XML, source hashes and rollback integrity, a one-shot local harness started the configured COMPANION Node command, arguments and MCP environment at **02:58:51.780**. It sent MCP initialize and the initialized notification over stdio. It used a monotonic clock and checked for the IPC files at roughly 50 ms intervals. Only after both appeared did it request status through iai's own authenticated Windows IPC client. No manual task start, direct store query, simulated timer, state dispatch or cooldown edit occurred.

| Elapsed from wrapper launch | Observation |
| --- | --- |
| 0.729 s | MCP initialized. |
| 4.792 s | New wake signal matched the test wrapper's PID. |
| 15.663 s | Automatic doctor's damper timestamp advanced. Task Scheduler recorded a new run at 02:59:07. |
| 16.098–17.338 s | Signal changed again, then disappeared during startup. |
| 17.525 s | Both Windows IPC files were present. |
| **17.575 s** | Authenticated status returned `ok=true` while the wrapper was alive. The persisted lifecycle was WAKE. Daemon internal status was SLEEP, a separate layer. |
| 18.904 s | A synthetic first-turn invocation of the installed hook exited zero with 3,119 trimmed context characters and a HEALTHY marker. No UNAVAILABLE or DEGRADED marker appeared. |
| 18.913 s | The test wrapper exited normally after stdin closed. |

At 03:00:31 the task was Running with one daemon-owned loopback listener, no wrapper and no signal. The automatic cooldown ran until 08:59:07. Both task definitions still matched the backups, demand start remained enabled and login triggers stayed off. The rollback control passed Check. Hermes 1.0.4 still served both profiles, with API and Discord connected and consent unchanged. The automatic doctor timestamp and task transition establish participation. Its detached process exit code was not collected. The observed latency includes the wrapper's automatic recovery delay. This sample gives no guarantee during cooldown or on a different installation.

**First-turn text caveat.** The standalone probe observed U+FFFD. Its Python UTF-8 flag applied only to the hook process. The nested CLI inherited the Windows pipe default of CP1252, while the hook decodes UTF-8. A separate disposable authenticated endpoint supplied synthetic accented and punctuation text to that same hook. The standalone setting produced three replacements despite HEALTHY. The UTF-8 child environment used by Hermes preserved the synthetic text with zero replacements. The original live bytes were not retained, so their source cannot be proved retrospectively. The result establishes hook availability, with no claim of lossless live model delivery. No change was made to the approved hook, gateway or encoding settings. MEM-UTF8 remains closed.

This episode belongs exclusively to OR-LIFE-003b. The December 17 read above covers OR-LIFE-003a. No personal-memory text, credentials or session identifiers are included.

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

## December 15 follow-up on [#91](https://github.com/S-Pillow/orion-personal-ai/pull/91)

**Before the overnight transition.** The last live authenticated status at the earlier checkpoint was daemon SLEEP. Persisted wrapper lifecycle is a separate signal. At 08:03, 08:12 and 19:19 Eastern it was DROWSY, non-shadow, since 06:01:47. The task was Running with its last start at 05:34:44, an active daemon process chain, no Node wrapper, both IPC files and a signal dating to 05:47:13. Doctor's six-hour cooldown expired at 09:44:49. No task request, signal deletion, cooldown write, live memory request or idle override was used for these observations.

For this 3.3.0 installation, the ordinary Windows heartbeat-idle path in `daemon._may_enter_sleep` also tests the effective consolidation window. No learned or manual window appeared in the daemon state. No override was found in the process, user, machine or task definition checked. The package default in `quiet_window.py` is 02:00–06:00 local. The last recorded clean cycle was at 04:50:27. The next ordinary opportunity is December 16 in that window, subject to iai's actual decisions. An elapsed two-hour timer or expired doctor cooldown alone cannot qualify the test. The daemon dispatches `SLEEP_CYCLE_DONE` after a clean cycle with renewed idle checks, then rechecks foreground demand before exiting. A pre-existing signal is consumed at startup in this version. Record its timestamp separately from any new demand. Leave it untouched.

At 19:19 both exported task definitions still matched their backups, with demand start enabled and login triggers off. The gateway reported Hermes 1.0.4 on `3158e077`, two served profiles, no parked profiles and connected API and Discord adapters. Ports 8642, 8765 and 11434 listened on loopback. Both installed iai file digests above matched, and the guarded rollback control passed Check. The active recall script remained at SHA-256 `d3f862a0f975492d94bdaafc859a2d5fe174e8e6ea7898c18c4053348db6966d`. The hook consent file matched its pre-cutover copy. No new runtime code was installed for the query experiment.

### Supported hook and Windows boundary

The iai 3.3.0 host target is `iai-mcp capture-hooks install --target hermes`. In a **disposable home only**, with a private `IAI_MCP_HERMES_HOME`, install and `capture-hooks status --target hermes` both exited zero. They produced four Bash scripts, a `pre_llm_call` registration for recall and an `on_session_end` registration for capture. Do not run that installer over the approved COMPANION hook.

- Hermes 1.0.4 emits the current message and first-turn flag through `agent/turn_context.py`. Its shell serializer puts both under `extra`. A returned JSON `context` becomes user-turn context. The bundled `iai-mcp-hermes-recall.sh` reads both fields at the top level. The installed Windows Python adapter understands the nested flag but does not pass a query.
- The bundled design uses session startup on the first turn. Later it appends an optional live lookup to the ordinary cached material. The accelerator in `iai-mcp-per-turn-recall.sh` defaults on, passes up to 512 characters to `memory_recall` with limit 3, and uses the vendor renderer. It requires a Unix socket and POSIX signal handling. The Hermes installer also omitted the adjacent `_recall_render.py` helper. Toggling the accelerator alone cannot enable this path on this installation.
- An explicit MCP tool call is a separate operation. The CLI takes a cue as an argument and its bank fallback can spawn another process with that cue. Do not forward private turn text that way. Starting an MCP wrapper for every question can itself initiate wake.

### What the new [Windows experiment](../../scripts/iai/probe_query_delivery_windows.py) establishes

The probe used the installed Hermes PM environment's actual serializer, subprocess runner and response parser. Each lookup ran with one synthetic cue on stdin in a short-lived iai process. It kept the same synthetic session and unrelated history across cues. It used a temporary encrypted stdlib store and copied offline BGE cache. The first attempt saw zero active rows on the buffered writer. Closing the writer and opening a reader exposed both records without an index operation. The native server was a disposable `SocketServer` with actual Windows token handling and iai core dispatch. It used no daemon task or lifecycle machine.

| Later-turn request | Correct first record | Hook elapsed | Vendor evidence |
| --- | --- | --- | --- |
| Authenticated `memory_recall` via iai's IPC client | 2/2 | 1.482 s, 1.108 s | Both rendered `DEGRADED (cold structural)`. Hits retained `valid_to`. |
| No endpoint, CLI's own `recall_semantic_warm` function in separate processes | 2/2 | 1.644 s, 1.654 s | First-hit source `daemon-down-full`. The renderer emitted `DEGRADED (unknown)`. Hits lacked `valid_to`. |

Both queries returned both records, in different order. Times measure the hook subprocess, including imports, on a two-record fixture. The IPC connect and read limits were each 0.8 s. No production latency or relevance claim follows. Wrong credentials and partial IPC yielded no context or fallback. Empty input and first turns skipped the query branch. The renderer bounded three hits, escaped tag text and marked supersession on a separate dated fixture. No endpoint, lifecycle file, wake signal or doctor timestamp remained. Four targeted payload tests passed.

**Disposition — partial.** This qualifies the transport and native result ordering through the Hermes parser. It does not qualify an approved live hook, full session delivery, model use or the personal corpus. The experiment uses private Python helpers, not a supported Windows installer switch. The direct helper temporarily replaces a module-global embedder inside iai, so it must stay out of the long-lived gateway. Its reduced result cannot establish supersession or anti-hit equivalence. Keep direct retrieval available independently. Do not erase the source, synthesize validity, treat a renderer flag as whole-store health (OR-MEM-009), or fall back to a second query on rejection or timeout.

**Combined size matters.** In a disposable home the unmodified hook produced session-scoped foresight and working-tier text. Appending a vendor block with three synthetic 400-character hits grew a 389-character result to 1,633 and reached Hermes user-message composition intact. A 9,189-character result grew to 10,433, exceeding the default 10,000-character per-hook limit. Hermes saved full text in a temporary spill file and substituted a preview. Both original cache outputs fit. The temporary home was removed. Account for the entire envelope, including escaping and correction markers, before adding any live query context. Keep existing session boundaries and avoid spilling additional private data.

### Residual operator requirements against merged main `5454c58`

| Draft | Already covered | Remaining disposition |
| --- | --- | --- |
| [#83 at 0149f86](https://github.com/S-Pillow/orion-personal-ai/pull/83) | Start reports that iai is independently managed and wake is unverified. Direct reads can succeed without a daemon. | The old branch starts after any failing status, including timeout or authentication failure, and infers degraded memory from failed daemon readiness. Keep that logic out. An actual access failure still needs truthful reporting separate from gateway readiness. No startup wake or persistent health monitor is justified. |
| [#84 at d3a320f](https://github.com/S-Pillow/orion-personal-ai/pull/84) | The HUD bridge and bridge tests match main byte for byte. [#89's live evidence](hermes-v104-production-cutover-2026-12-15.md) covers distinct keys, prefixed COMPANION traffic, shared listener, cold start, reuse, park/unpark and idle owned stop. The merged launcher checks task and process identity and preserves a pre-existing host. | Superseded for runtime behavior. Its direct readiness script requires a daemon and can print personal hits. Its extra Windows PowerShell parse job did not merge. Shortcut browser launch under the original execution policy remains unverified. Neither gap requires reinstating the older launcher. |

Both drafts were closed unmerged on December 18 after #91 merged. Their PR descriptions retain the decisions and original proposals. No startup probe, parse job or policy change was added by retirement.

## Reproduce and resume

Run from the repository root on the qualified Windows host. The wake probe recognizes original and corrected hashes. Its optional second argument selects an explicitly staged package directory. The stage command accepts only the original package and a new output directory.

```powershell
$c = Join-Path $env:LOCALAPPDATA 'hermes\profiles\companion'
# Only for reproducing the new experiment on the matching December 15 installation
$pm = Join-Path $env:LOCALAPPDATA 'hermes\installs\5855ababc0b02c22\environments'
$hp = Join-Path $pm 'c4af838ffad34018adfdc7b21b16fb5c\venv\Scripts\python.exe'
python -I -B -m unittest discover -s tests/iai -p test_stage_query_330.py
python -I -B scripts/iai/probe_query_delivery_windows.py $c $hp --staged
```

1. **OR-LIFE-003b.** The December 16 natural episode passed. Retain the elapsed measurement and signal history. No repeat is due on the same evidence.
2. **OR-LIFE-003a.** The December 17 canonical read passed. Retain the vendor's native source label and the separate parked-state evidence.
3. **Ambient delivery.** The December 18 routed session passed for automatic authenticated delivery. Cue wording can materially change relevance. Preserve the three-hit renderer and evaluate relevance separately if warranted. No ranking change, reindex, dependency promotion or replay of the Hermes and MEM-UTF8 closures is indicated.
