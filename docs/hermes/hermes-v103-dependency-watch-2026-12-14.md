# Hermes 1.0 dependency watch — 2026-12-14

Disposition: RESEARCH / CANDIDATE ONLY. No upgrade, pin promotion, runtime change or new implementation authorized by this note. PRD v2.9 remains controlling. Last accepted Hermes cutover v0.22.5 (PR #81, Nov 1); observed installed candidate v0.23.6 / local a6d60eda2aa6 and iai 3.3.0. MEM-UTF8 already installed, live acceptance pending. Do not conflate upstream stable designation with Orion acceptance.

## Release verification

Official [latest stable redirect](https://github.com/NousResearch/hermes-agent/releases/latest) resolved to [v1.0.3](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.3), dated Dec 12, 2026. GitHub commit API resolved tag to 0d1146454c1f98757ec420f14ab480c29dc8367e. [v1.0.0 Olympus](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.0) dated Dec 8; [v1.0.1](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.1), [v1.0.2](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.2) intervening patch tags. Newer canaries are prereleases, not the candidate. v1.0.3 notes defer full curated rollup to v1.1.0; not a complete change inventory. Published v1.0.3 notes disclose waived Linux Desktop E2E shard; v1.0.0 notes also disclose waived tests. No independent upstream acceptance run.

## Orion impact (release observations vs implications)

| Area | Upstream release evidence | Orion decision / validation |
|---|---|---|
| Lifecycle | New interactive installs default to login startup; channel hot reload, idle-aware restart | Explicit opt-out, verify disabled logon triggers and no duplicate host; don't follow stock persistent default. |
| Memory | Expanded provider context; MCP management/reconnect; conversation persistence interface | Evaluate native iai integration only; keep iai canonical. No proof of query-aware Python hook, native Windows daemon wake or encoding fix in iai. |
| HUD | Redesigned Desktop/Webapp; gateway-backed sessions; plugin RPC/hooks | Useful reference and native capability opportunities, not permission to replace Orion Core or run parallel gateway. Revalidate #84 routing/credential separation/session resources. |
| Voice | New STT/real-time engines, device selection, spoken progress/approvals | Potential Phase 4 simplification; qualify local-first options, interruption, actual audio, shared-session routing and privacy. Do not enable external engines automatically. |
| Scheduling/goals | Restart recovery, native routine inbox, resumable goals | Compare against Phase 6 and deferred goal scope; keep Hermes scheduler authority and explicit consequential-action approvals. |
| Security | Stronger unattended-write restrictions; remote local-machine control opt-in; webhook signing changes | Preserve local-only posture and explicit consent; no cloud pairing/remote control. Check approval and plugin APIs before vault changes. |

Sources: v1.0.0/v1.0.3 release notes above. v1.0.3 Windows Store-style update drain fix (#168133) addresses package-in-use problem (#167580), not proof of a fix for Orion's CLI/source launcher or task policy. Do not adopt Task Manager broad python.exe termination workaround. Existing Orion controlled install remains separate.

## Targeted tagged-source comparison

Fetched actual files at reported installed revision a6d60eda2aa6 and v1.0.3. These are upstream snapshots, not proof of local installed modifications.

- [agent/shell_hooks.py](https://github.com/NousResearch/hermes-agent/blob/v1.0.3/agent/shell_hooks.py): blob a7d7109f989c9f6ef3372cc75ebb49283606236a; prior f81f451434a2a870ad6ad852e2d17a58e6ccf088. Payload builder, event/command consent helper, UTF-8 parent pipe decoding, serializer and run_once still present. Parent decoding is not child stdout encoding. No basis to retire MEM-UTF8 on upgrade; verify iai template/active hashes and refuse drift rather than blindly reapply old hash-specific correction.
- [hermes_cli/gateway_windows.py](https://github.com/NousResearch/hermes-agent/blob/v1.0.3/hermes_cli/gateway_windows.py): blob e9c7b93e6de29491b7a4e2c6de22b3f16a6f4b8f; prior 09be7632dc0fd5cbc723eedae8a4224fc957886c. start() still calls reconcile_scheduled_task(get_task_name()); manual-off risk remains, independent of upstream restart improvements.
- [agent/turn_context.py](https://github.com/NousResearch/hermes-agent/blob/v1.0.3/agent/turn_context.py): blob ad3692624005917516ddb8cd2f79846caa76952b; prior aadf4b0f7449a191f2d2fffdcc508c7e275e267c. compose_user_api_content and _stamp_api_content_sidecar remain. Actual live delivery, persistence schema and provenance need qualification. Storage interface/legacy SessionDB compatibility changes warrant checking Orion vault/HUD adapters, iai capture queries and session replay.

## Next disposition

Finish current MEM-UTF8 consent/live proof per Windows resume runbook, then decide whether to qualify v1.0.3 (or newer verified stable at that time) before implementing MEM-RECALL parity or merging #83/#84. Avoid carrying version-specific patches blindly: inventory exact candidate native replacements for P4-04A/P6-03/P6-04A, shared gateway routing, startup recovery and memory hook contracts. Reuse existing test harnesses where applicable; isolate profile, secrets, store, tasks and provider. Validate five hard gates (lifecycle/runtime, memory, voice, chat/session, security), exact pin and rollback; test manual-off and actual native Windows behavior. No need to restart an exhaustive historical migration campaign. Do not reopen Phase 1 accepted historical evidence as if it never passed. Current version-specific gates remain unresolved. Issue #131145 watch requires separate exact issue/linked-fix verification; no claim of a proven fix from these release notes.

No source/runtime edits, package installs, cloud login, task changes, or dependency promotion performed for research. This note records a targeted source/release scan, not exhaustive commit review or qualification.


## 2026-12-15 — MEM-UTF8 closure update

MEM-UTF8 ACCEPTED / CLOSED. See [canonical live acceptance evidence](mem-utf8-serialization-qualification.md). Owner confirmed successful model response and persisted 2881-character iai-attributed context with five non-ASCII characters, no unavailable marker, daemon authenticated SLEEP. Earlier daemon-absent attempt persisted exact unavailable status; provider offline independently. Consent refreshed, doctor clean, corrected task login trigger disabled, on-demand restart preserved corrected task XML. No further encoding changes. Daemon-independent recall/demand wake, query relevance, newer dependency qualification and #83/#84 remain separate. Next decision is intended Hermes target baseline, then bounded remaining memory/lifecycle work; no upgrades authorized by this record.


December 15 update: v1.0.4 supersedes v1.0.3 as stable candidate. See [December 16 fast cutover plan](hermes-v104-fast-cutover-2026-12-16.md); no mandatory 48-hour pre-update soak. Historical research retained.
