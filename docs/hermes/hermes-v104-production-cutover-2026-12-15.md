# Hermes 1.0.4 production cutover on Windows

> Follow-up on December 15. #90 and #89 merged. The [Windows memory record](mem-recall-windows-2026-12-15.md) covers subsequent local iai source changes, their independent rollback and the current resume point.

**2026-12-15 Eastern · PASS WITH NOTES · installed and accepted for this workstation.** The owner authorized the cutover, separate host credential and loopback listener. This record supersedes the [December 16 plan](hermes-v104-fast-cutover-2026-12-16.md). It covers the named integration checks below. It does not grant new memory, vault, notification or deployment authority.

## Decision and provenance

- Direct execution on the native C-drive checkout of `S-Pillow/orion-personal-ai`. The separate D-drive checkout was excluded. PRD v2.9 and the verified Praxis 1.5.0 package with AIPF 8.10.1 governed the work.
- [#88](https://github.com/S-Pillow/orion-personal-ai/pull/88) merged through GitHub at `526a771d0c96f1a63f4b584b331a83370ebb4b26` after the demand-start documentation correction. The merged tree matched reviewed head `dc6593b`. Source and CodeQL runs passed before and after merge. Bugbot quota yielded no independent approval.
- [#89](https://github.com/S-Pillow/orion-personal-ai/pull/89) on `codex/hermes-104-qualification` carries `786e0410ac514c51fd79e494aff36b81f4eaaf4c` (Hermes patch, qualification and HUD routing) and `871446cddd14de424f7cf92b045634b04bac0319` (operator ownership and recall diagnostic). The initial combined diff failed the Phase 6 prep-only scope check. The unchanged patch and its rerun harness moved to [#90](https://github.com/S-Pillow/orion-personal-ai/pull/90) at `4e0885f017940407f40eae1fe7a5cef68eb9c917` on `codex/hermes-104-compat`. Review #90 first, then #89. No workflow changed. Workstation installation was authorized separately from review of the repository branch.
- The last accepted Hermes baseline was [0.22.5](hermes-v0225-production-cutover-2026-11-01.md). The actual rollback target is **clean 0.23.6** at `a6d60eda2aa6d0bf59189a79647ca8e35600a141`. It had no tracked Orion patch. A shared task served default and COMPANION, Discord was configured, HTTP and HUD were down, and the launcher record referred to old processes. iai was absent. Absence did not prove hibernation.
- The [official stable release](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.4) was published December 14 at 15:00:28 UTC. Annotated tag `1afa1d5329a971289fd52f00210d4b4b98e85da6` peeled to [3158e0779add50282a6fa69e16e4eb2a26a9a623](https://github.com/NousResearch/hermes-agent/tree/3158e0779add50282a6fa69e16e4eb2a26a9a623). GitHub reported no verified tag signature. The checkout, four planned upstream blobs, lock files and installed code identity were checked. Future cutovers must requalify the delta.

| Artifact | SHA-256 |
| --- | --- |
| Tagged Windows install.ps1 | `F5A85B2D6E54B818E968798030D9A869C182A36C8BF4DBCC20F371E935072DAC` |
| uv.lock | `D62B333E2F7DD30426CFE25F4D03EDB3B9BCA63253A48C00E68926C188AF7494` |
| pm/lock.json | `992C874B1D3993E8A4343A2B9FB2B109022CD89A3C9B33FC084514E3288A6163` |
| [Orion patch](https://github.com/S-Pillow/orion-personal-ai/blob/4e0885f017940407f40eae1fe7a5cef68eb9c917/compat/hermes/v1.0.4-orion.patch) | `32D8AA9C0796D6F0DE04E05B8AC03204B7219CA39B79B962082174DE6377AA5A` |
| COMPANION recall hook and deployment template | `D3F862A0F975492D94BDAAFC859A2D5FE174E8E6EA7898C18C4053348DB6966D` |

## Installation and recovery controls

The idle gateway drained before the cold snapshot. The original Hermes home was retained intact by a same-volume move. A restored candidate took its place. Source, PM and tool environments were installed from the pinned tree using the [vendor Windows script](https://github.com/NousResearch/hermes-agent/blob/3158e0779add50282a6fa69e16e4eb2a26a9a623/scripts/install.ps1). The following records the sequence after staging and verification. Do not replay it on a running host.

```powershell
$h = Join-Path $env:LOCALAPPDATA 'hermes'
$s = Join-Path $h 'hermes-agent'
foreach ($stage in 'venv','python-deps','products') {
    pwsh -NoProfile -File "$s\scripts\install.ps1" -Stage $stage -NonInteractive -InstallDir $s -HermesHome $h
    if ($LASTEXITCODE) { throw "Installer failed at $stage" }
    # Compare both exported task definitions with the cold copies before proceeding.
}
# After the first startup identified missing adapter dependencies and the host drained again
& "$h\bin\hermes.exe" pm install --extra discord
```

All stages exited zero. The repository and gateway registration stages were excluded. Bundled skill and configuration migrations ran. The first start exposed an unavailable Discord adapter with lazy installs disabled. Explicit Hermes PM installation restored discord.py 2.7.1, audioop-lts 0.2.2, davey 0.1.7 and PyNaCl 1.6.2 at the prior locked versions. The adapter then connected. No Discord test message was sent. No optional connector or elevated computer-use driver update was authorized or applied.

Both profiles use the existing local custom chat-completions provider at `http://localhost:11434/v1`. The previously dormant default auto-provider was replaced with the same local model as COMPANION before enabling HTTP. A random 32-byte host key was generated locally. COMPANION's environment and consent record matched the originals. Both profiles set `plugins.auto_apply` to false, `plugins.auto_update_check_hours` to 0 and `security.allow_lazy_installs` to false. Plugin source and selection, approved hook commands and launcher scripts were compared with the backup. Effective access to the restored environment, hook and consent files narrowed to owner and SYSTEM. The prior ACL inventory and original home remain available.

## Focused acceptance

| Check | Observed result |
| --- | --- |
| Exact candidate | `python -I -B compat/hermes/v104_qualify.py <staged-source>` with candidate PM Python passed. Wrong source rejected with exit 1. The installed five-file delta matched the qualified tree. Reverse-apply check and installed Git whitespace check passed. |
| Scheduler | Isolated malformed jobs repair preserved original bytes. Injected preservation failure prevented a save. Checked five terminal writers, receipt recovery, immutable terminal result and durable error classification with upstream sanitization retained. Authenticated GET `/api/jobs?include_disabled=true` returned 200 and zero jobs on each profile. No live execution or reminder. |
| Voice | Retained authenticated, bounded P4-04A transport against the current native speech module. Tested rejection, routing and relay with stubbed speech. No microphone, audible playback or end-to-end voice acceptance. No blanket replay of earlier backports. |
| Provider | Existing Ollama 0.32.15 and `qwen3.5-hermes:9b` digest `b7b9afeaf023a549a9e6fc7960694f3c32fc490d415bbdf1751e2f390cf4ae48`. Readiness and real local generate returned OK. No provider restart or model update. GPU backend was not independently measured. |
| Routing | CLI and process reported 1.0.4 on the pinned commit. One loopback host. Both unprefixed and `/p/companion` capabilities and sessions returned 401 for missing or opposite-profile credentials, 200 for their own. The HUD sends only COMPANION requests and keeps credentials server-side. |
| Hooks and delivery | Started the registered iai task on demand. COMPANION hooks doctor showed two approved, exit-zero hooks, valid JSON for recall and no new hook error observed. One synthetic session returned 201, chat 200 and OK with zero tools. Read-only sidecar inspection found 2,791 trimmed appended characters, five non-ASCII, exact iai HEALTHY marker, no replacement or unavailable marker. Normal synthetic session/capture effects are possible. Canonical capture completeness was not assessed. [MEM-UTF8](mem-utf8-serialization-qualification.md) remains closed. |
| Plugins | Installed plugin manager loaded the continuity pre-LLM hook and six vault tools. Mutation mode resolved disabled with mutation disallowed. No vault writes or new grants. |
| HUD | 17 bridge tests passed. The live cookie-gated HUD returned status 200 with authenticated details, recovered the synthetic prompt after restart and omitted the private API sidecar. No keys appeared in checked responses. No browser window opened. |
| Lifecycle | 21 operator tests passed. Native PowerShell 7 exercised cold Start, repeated reuse, idle owned shutdown, independent host reuse, park and hot unpark. Both task XML exports matched backups, demand start enabled and login triggers disabled. The existing Ollama process survived. Two Python installations exposed ambiguous PATH resolution, fixed by selecting the first match and checking its base interpreter. Direct Windows PowerShell execution was policy-blocked. Existing shortcut targets were verified without exercising their browser launch or changing policy. |

**Final observed state** was one shared Hermes process on 127.0.0.1 port 8642 serving default and COMPANION, Discord connected, one Orion-owned HUD on port 8765, and the original unowned Ollama on port 11434. iai 3.3.0 answered authenticated status in SLEEP with one loopback IPC listener. This qualifies the integration only. The last independently accepted iai dependency remains 3.0.8. The last test deliberately started the host separately before Start Orion, so the current launcher owns the HUD only. Stop parks COMPANION and leaves the host, provider and vendor-managed iai alone. Recheck identities before any operation.

## Local rollback

The owner and SYSTEM have access to `%LOCALAPPDATA%\Orion\backups\pre104-20261215`. Keep this directory private. It contains the cold original home, source bundle, independently restored state, protected iai snapshot, manifests, ACL inventory, task exports, operator/HUD originals and local restore scripts. The original 17,096 state files matched after restore and five restored databases passed integrity checks. All 249 iai snapshot files matched after rechecking transient shared-memory artifacts. Both brain database integrity checks and authenticated decryption in a disposable copy passed. The repository contains no store, credentials or raw transcripts.

| Local recovery reference | SHA-256 |
| --- | --- |
| baseline.bundle | `D7C5F6EB0B8196A78E38F0BF14D1E1D07671003C721D37CB7851FB6B69C13158` |
| cold.json | `B62A4F64E7812B9618A7F5169DD7F98518CE457C13F47681ADA6348784DBD84B` |
| iai-manifest.json | `07CA40533CA78A11FDE4D43E10032E0828E9DF476A61E886BB5E5F7D73CFB906` |
| restore.ps1 | `96FE7522D49582379A9C34113C2C39E2F1554F858CE56DEAEAE9BFED8528192E` |
| restore-operator.ps1 | `2DAD88DFBF6BC0B99F6AD03927C15960229C28B37C1C00821F368FC27230487D` |

1. Use rollback for an unresolved critical regression. Verify hashes and identity, drain work, and preserve post-cutover records. Run the installed Stop Orion control. A shared host may remain after park. If still running, verify ownership, profiles and idle state before `hermes -p default gateway stop`. Quiesce iai via its supported daemon stop only for a cold restore. Confirm both tasks are idle and no HUD/gateway processes remain.
2. In PowerShell 7 run the following preflights. The restore checks prevent overwriting a previous held home or changed artifacts. Reconcile any drift first. Both preflights were exercised during this migration. No production rollback was needed.

```powershell
$b = Join-Path $env:LOCALAPPDATA 'Orion\backups\pre104-20261215'
& "$b\restore.ps1"
& "$b\restore-operator.ps1"
```

3. After both pass, run `& "$b\restore.ps1" -Apply`, then `& "$b\restore-operator.ps1" -Apply`. The first retains the new home as `held-104` and returns the original tree to its installed path. The second returns the three operator scripts and HUD bridge to their baseline bytes. Leave current iai data, credentials and task definitions intact. Never replay the stale launcher PID record.
4. Recheck the original source SHA, settings, hooks, task XML and manual startup policy. Demand-start the original task if returning to the prior running state. Expect the prior shared Discord host without this new API. Retain the held home to reconcile later sessions before disposal. Do not copy databases over a running store.

## Memory findings and roadmap at cutover

The following steps describe the December 15 handoff. [December 18 dispositions and current roadmap](mem-recall-windows-2026-12-15.md#merge-record-and-roadmap) supersede the pending review and reproduction instructions here. Hermes 1.0.4 and MEM-UTF8 remain accepted.

Run `python -I -B scripts/iai/probe_hermes_recall_windows.py <COMPANION-home>` with Windows Python. The diagnostic verifies source hashes, redirects the home, store and Windows IPC port file to a temporary directory, and uses only synthetic inputs. No daemon is started.

- **MEM-RECALL first.** The installed first-turn hook invokes `iai-mcp session-start --session-id`. The CLI requests `session_start_payload` through IPC. Missing IPC returned a successful process exit with an UNAVAILABLE marker, both with and without a synthetic session-start cache. The client did not start a daemon in the fixture. A healthy daemon delivered attributed Unicode in production. Do not treat exit zero alone as availability or reuse arbitrary cache files as memory.
- **Demand wake.** Reproduce a vendor-confirmed HIBERNATION transition in an isolated iai environment, distinguish absent IPC from a live sleeping wrapper, and trace a single supported demand request through authenticated readiness and first-turn delivery. Manual task start and the observed SLEEP state do not establish automatic wake. [#83](https://github.com/S-Pillow/orion-personal-ai/pull/83) at `0149f86` starts on any nonzero status. That can conflate absence, timeout and authentication failure and cannot provide offline recall. Keep it separate.
- **Query-aware delivery.** Hermes passes the current question in `extra.user_message`. This hook selects the session brief or a fresh foresight/working-tier cache. In isolation a later turn gave no context with no cache, identical Unicode context for two different cues with the same pack, and no pack on explicit session mismatch. Next compare two unrelated synthetic cues against supported native iai retrieval and the actual injected context, controlling for transcript continuity. Do not change ranking, rebuild or delete memory.
- [#84](https://github.com/S-Pillow/orion-personal-ai/pull/84) at `d3a320f` supplied the relevant HUD routing. Its launcher leaves even a launcher-started host running. Review the tested ownership implementation in #89 instead of merging overlapping controls. Keep #86 as separate proposed planning. Live voice, Phase 6 #59 integration and P6-06 remain independent.
