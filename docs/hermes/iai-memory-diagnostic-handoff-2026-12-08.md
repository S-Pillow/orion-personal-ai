# Hermes / iai native Windows memory diagnostic handoff — 2026-12-08

**Disposition:** OPEN DIAGNOSTIC / NO IMPLEMENTATION / NOT ACCEPTED. Owner paused for the night. Do not resume broad discovery or change runtime configuration before the next bounded test.

## Context and authority

Orion Master PRD v2.9 and Neutral AIPF v8.10.1 remain controlling. Hermes owns conversation/orchestration, iai owns memory capture/ranking/retrieval/persistence, Obsidian owns authored knowledge, and Orion remains narrow integration/presentation. Manual-off, daemon-independent recall, and independent demand-wake contracts remain in force. Previously accepted dependency baseline was Hermes 0.20.6 (5fc308a...) / iai 3.0.8; installed candidate is Hermes 0.23.6 (2026.9.24), local a6d60eda2aa6, Python 3.14.9 in Hermes, iai 3.3.0 in COMPANION's own venv. Do not infer acceptance from installed versions.

Related draft PRs (both open, unmerged at handoff):
- [#83 startup health recovery](https://github.com/S-Pillow/orion-personal-ai/pull/83) — source-only.
- [#84 shared gateway compatibility](https://github.com/S-Pillow/orion-personal-ai/pull/84) — source-only; [Dec 7 evidence](https://github.com/S-Pillow/orion-personal-ai/blob/d3a320faacc06f19f85b181bc47c1556a9b8f99a/docs/hermes/hermes-v0236-orion-companion-compatibility-candidate-2026-12-07.md). Default HTTP listener / profile credential / manual-off ownership acceptance remain separate. Shortcut remains unfixed.

## Observed runtime evidence (operator PowerShell, Dec 7–8)

- Ollama/model response functional. Manual foreground shared gateway via `hermes --profile default gateway run`; `hermes -p companion gateway status` reported default-profile multiplexer PID 34908. CLI tests do NOT qualify gateway-mediated HUD memory.
- Prior direct `iai recall "Orion Hermes gateway startup behavior"` printed daemon-unreachable store recall and ranked relevant historical fragments; `iai search "Orion gateway"` found historical capture markers and lifecycle fragments. This establishes some historical records exist, not exact current daemon ranking or a complete decision. Avoid repeating direct-store queries while daemon is running; previous doctor indicated legacy SQLite concurrency concern.
- At fresh startup, daemon not running; port/token files existed, shell store/socket overrides unset. Existence of sidecars is not authenticated readiness. Brain dashboard appearing usable is not daemon proof.
- Fresh COMPANION CLI conversation while daemon absent did not retrieve historical decision; model reported no prior memory. Earlier explicit MCP recall also missed after formatting errors. Do not treat model self-report as raw injection evidence.
- Task `iai-mcp-daemon`: Ready, enabled, demand start allowed; action points to `~/.iai-mcp/daemon-start.cmd`. Prior last run Dec 7 09:19:17 local, result 3221225786 (0xC000013A / STATUS_CONTROL_C_EXIT); reason for that termination not proven. No new task execution observed during first Dec 8 conversation.
- Initial attempted start failed at PowerShell invocation because variable likely unset, not vendor failure. After reassigning executable, both executable and task script Test-Path returned True. `iai-mcp daemon start` requested Task Scheduler; five seconds later authenticated status returned ok: True, version 3.3.0, state/fsm_state TRANSITIONING, uptime 6.465881s, daemon_started_at 2026-12-08T06:01:34.270909+00:00. ANN health counters zero, embed identity match True (stored None). At ~506s uptime still TRANSITIONING, last_tick_at 06:09:38 UTC; scheduler_paused False. Meaning of persistent state not determined.
- Fresh COMPANION chat with daemon running, same question: model reported historical tags and references but no relevant gateway/login decision. Suggestive of some context injection, not proof of raw payload. No gateway restart or explicit capture requested. Ordinary chats can generate normal capture records.
- Several next-turn and working-tier cache files updated on Dec 8 (e.g. 01:02, 01:05, 01:07 local); shows cache generation activity, not content quality or session ownership. Sample local-* filenames have 64-character IDs and survive Python sanitizer.
- Most recent check: daemon not running both BEFORE and AFTER direct daemon-only RPC probe. Exit reason unknown (hibernation, termination, failure not distinguished). RPC returned NO_RESPONSE in 0.015s. This is a connectivity-negative control, NOT a semantic recall quality result. Do not claim daemon wake or engine recall failure from this probe.

## Installed hook evidence

Both hooks approved Aug 30 2026 UTC:
- pre_llm_call: COMPANION iai venv python.exe + agent-hooks/iai-mcp-hermes-recall.py (30s)
- on_session_end: same Python + agent-hooks/iai-mcp-hermes-capture.py (35s)

Recall adapter length 3747 bytes, last modified Aug 29 2026 20:31:19 local; SHA256 B5F5542374D2BFCD7F07DCC108A83AB3BC81626FF54C633349AEB577C04115B6. Both installed Python adapters match hashes of the Python copies in local site-packages/iai_mcp/_deploy/hooks. Official distribution provenance of those copies NOT established; do not call them verified upstream stock. The canonical _hermes_hooks.py installer lists four .sh hooks only, not these .py files.

Confirmed from operator-supplied installed source:
- Python recall reads top-level or extra.is_first_turn, top-level session_id (fallback "-"). First turn calls iai-mcp.exe session-start --session-id with 25s subprocess timeout; subsequent turns read cached foresight (2700s/6144 chars) and session working tier (7200s/4096 chars). It does not extract user_message or request current-prompt semantic recall. Exceptions often suppress output; cache scope check fails open on malformed state.
- Python capture runs only on session end, reads Hermes state.db with read-only SQLite, selects user/assistant messages by session, stages atomic .deferred-captures JSONL and per-session watermark. Both Python and Bash capture use generic cue "session {session_id} turn"; actual impact on embeddings unproven. Do not modify capture or rebuild index on this basis.
- Bash Hermes wrapper reads top-level is_first_turn/user_message and forwards prompt to core hooks; possible nested-extra mismatch. Python already handles nested first-turn flag. Exact installed Hermes payload remains to be verified using metadata only, not full transcripts.
- Core session-recall.sh (lines 105–172, 232–281): cache-first generic session-start prefix; watermark and wake-depth staleness/fallback logic; CLI call session-start --session-id, not query-specific. Thus the missing per-turn accelerator alone cannot explain fresh-session recall misses.
- Core per-turn-recall.sh (lines 475–595): default-on live memory_recall accelerator, first 512 chars of prompt, limit 3, 0.8s default socket timeout, _recall_render.render_recall_block, cached context fallback. POSIX AF_UNIX / -S / signal.setitimer / O_NOFOLLOW make a straight Bash switch unsuitable without Windows qualification. Python adapter lacks accelerator and other continuity/staleness/audit features. Confirmed implementation parity gap, causal contribution to observed misses not yet isolated.

## Native daemon-only RPC client

Local canonical site-packages/iai_mcp/cli/__init__.py:102 defines private _send_jsonrpc_request(method, params, *, connect_timeout=5.0, read_timeout=30.0). It imports iai_mcp._ipc.open_ipc_connection, uses socket override/default, custom-store guard, sends JSON-RPC newline, reads reply, returns None on connection/read failures, does not directly open store or activate daemon. Canonical cli directory only; residual ~li directory also matched but was not touched. Diagnostic reuse of private helper is not a commitment to production API.

## Exact resume point — next operator action

Use a fresh PowerShell window; keep any existing healthy Ollama/gateway state as-is, but do not start them merely for this daemon-only test. Before startup, collect prior Scheduled Task result and log metadata (no log contents or tokens), because a new run may overwrite last-result evidence. Start daemon once via vendor command; verify ok: True, then immediately execute RPC in same window. If not ready, stop the test and inspect startup evidence. Do not continuously restart or force it to stay alive.

```powershell
$Base = "$env:LOCALAPPDATA\hermes\profiles\companion\iai\venv\Scripts"
$MCP = Join-Path $Base "iai-mcp.exe"
$Python = Join-Path $Base "python.exe"
Get-ScheduledTaskInfo -TaskName "iai-mcp-daemon" |
    Select-Object LastRunTime, LastTaskResult
Get-ChildItem "$env:USERPROFILE\.iai-mcp\logs" -File |
    Sort-Object LastWriteTime -Descending |
    Select-Object -First 10 Name, Length, LastWriteTime
& $MCP daemon status
# Only if not running:
& $MCP daemon start
Start-Sleep -Seconds 5
& $MCP daemon status
```

Only after authenticated status succeeds:

```powershell
@'
import json
import time
from iai_mcp.cli import _send_jsonrpc_request
cue = "Orion Hermes gateway startup behavior"
started = time.monotonic()
response = _send_jsonrpc_request(
    "memory_recall", {"cue": cue, "limit": 3},
    connect_timeout=5.0, read_timeout=30.0,
)
print(f"Elapsed: {time.monotonic()-started:.3f}s")
if response is None:
    print("RPC_STATUS: NO_RESPONSE")
elif "error" in response:
    print("RPC_STATUS: ERROR")
    print(json.dumps(response["error"], indent=2))
else:
    print("RPC_STATUS: RESPONSE_RECEIVED")
    print(json.dumps(response, indent=2, ensure_ascii=True))
'@ | & $Python -
& $MCP daemon status
```

Inspect raw result locally; share only sanitized relevance/score/count/error evidence and non-sensitive excerpts. Do not commit raw memories. Retrieval may produce ordinary telemetry. Relevant results -> isolate hook/payload/rendering; irrelevant/empty -> investigate daemon ranking/scope before adapter repair; error/no response -> inspect IPC/lifecycle, not ranking. Timing includes connect/read; compare only provisionally to vendor 0.8s accelerator. Record before/after status and actual result.

## Upstream research leads

Earlier session researched issue trackers/comments and releases. These are pointers to re-open/verify before making implementation claims, not exact-version proof or a confirmed fix:
- iai [#85](https://github.com/CodeAbra/iai-personal-memory-engine/issues/85) semantic recall ranking/candidate selection (original benchmark headline numbers later withdrawn; do not rely on them).
- iai [#109](https://github.com/CodeAbra/iai-personal-memory-engine/issues/109), [#113](https://github.com/CodeAbra/iai-personal-memory-engine/issues/113) Windows IPC/boot compatibility; [discussion #66](https://github.com/CodeAbra/iai-personal-memory-engine/discussions/66) Hermes capture/recall history.
- Hermes [#83281](https://github.com/NousResearch/hermes-agent/issues/83281) nested shell-hook payload; [#61806](https://github.com/NousResearch/hermes-agent/issues/61806) / [#84342](https://github.com/NousResearch/hermes-agent/issues/84342) shell-hook registration; [#23140](https://github.com/NousResearch/hermes-agent/issues/23140) gateway hook investigation; [#145968](https://github.com/NousResearch/hermes-agent/issues/145968) multiplexed memory-provider isolation (different integration).
- No exact upstream solution for this installed combination established; exact tagged files and some filtered issue pages not accessible during earlier research. Installed source is authoritative for current local behavior.

## Open gates and stop boundaries

Manual daemon startup PASS today; daemon connectivity PASS at earlier snapshots; direct daemon-only recall with running daemon PENDING; automatic historical recall NOT ACCEPTED; demand wake NOT REQUALIFIED; normal hibernation vs unexpected exit UNKNOWN; persistent TRANSITIONING meaning UNKNOWN; capture end-to-end NOT REQUALIFIED; shared gateway HUD and manual-off topology acceptance separate.

After RPC isolation, verify actual hook payload/response with bounded metadata, then decide whether a minimal Windows adapter correction using existing native transport/rendering is necessary. Preserve daemon-independent recall and demand-wake as distinct tests. Prefer upstream ownership; no new memory engine, permanent supervisor, or speculative repair. No reinstall/upgrade, migration, reindex, hook change, task change, token disclosure, login triggers, PR merge, or deployment authorized. No such changes were made in this diagnostic session; manual daemon startup and ordinary conversations are intentional runtime actions, not read-only filesystem guarantees. Last observed daemon stopped; no additional shutdown or runtime action performed at handoff.

## 2026-12-09 continuation — independent #84 source verification

Owner supplied the following Lyra verification report; recorded as reported evidence, not independently rerun by this agent. PR #84 remains open/draft/unmerged at the reported head (confirmed via GitHub metadata).

- Exact head: `d3a320faacc06f19f85b181bc47c1556a9b8f99a`; reported tree: `58b0a8c3350d4c72bafda61eafb2ed689500339f`.
- Independent cloud rerun: Linux, Python 3.12.16, Node 24.22.3, pinned clean checkout. 486 passed, 10 Windows-specific vault tests skipped: HUD 206; DC-02 51; vault 148 passed + 10 skipped; operator 36; Node browser logic 45.
- HUD integration used a fake Hermes gateway for Companion routing and streaming. Browser logic tests are not live browser smoke. No real Hermes/iai runtime or user memory accessed.
- Existing [Windows CI exact-head source job](https://github.com/S-Pillow/orion-personal-ai/actions/runs/47835463918/job/146685088920) reported passed, including native PowerShell syntax checks; not independently rerun by Lyra.
- Disposition: source verification reported PASS only. Live Windows operation, real distinct-key routing, live HUD, ambient recall, and shared gateway ownership/manual-off when Orion itself starts the host remain unverified. Keep #84 draft; #83 remains separate.

**Resume status:** owner confirms the previous handoff steps have NOT yet been completed. The next action remains the authenticated daemon-only RPC probe above, not a new Hermes conversation or #84's optional iai CLI recall (which can fall back to the store). Prior NO_RESPONSE was with daemon stopped; no semantic ranking conclusion follows. Record sanitized observations only; no raw memory or credentials. No implementation, deployment, dependency promotion, or merge authorized by this note.

## 2026-12-14 — authenticated daemon-only semantic recall evidence

Operator completed the exact pending RPC probe. Sanitized evidence only; raw memory records, identifiers, conversation text and credentials are not included.

- Prior Scheduled Task last run Dec 8 01:01:32 local, LastTaskResult 0. Daemon initially absent. This is evidence of a reported successful task exit, not definitive proof of its exit reason.
- Vendor daemon start succeeded. Authenticated status ok True, version 3.3.0, FSM SLEEP, started 08:24:05 UTC, uptime 10.620677s. After recall: ok True, SLEEP, uptime 38.141568s. ANN pool counters zero before/after. SLEEP is a responding daemon state, not process-absent hibernation.
- Existing private CLI RPC helper, method memory_recall, same historical gateway cue, limit 3: RESPONSE_RECEIVED; elapsed 1.172s, internal recall 1145.9ms, ANN path and exact authority reported used, concept cue, structural source overlay. No direct-store fallback in helper. Native authenticated retrieval PASS for this query.
- Eight hits returned despite requested limit 3; teachback hit_count 8. Whether expansion is expected or limit semantics differ remains unresolved; do not assume violation.
- Rank 1 (2.897) was a recent failed assistant recall response, with explicit x3.0 FTS boost; ranks 2–3 related historical material (1.155/1.118); rank 4 (1.084) actual accepted manual-off decision; rank 5 (1.065) governing architecture/lifecycle material; ranks 6–8 recent diagnostic question/failed responses (0.783/0.771/0.739). Relevant historical information exists and is retrievable; query-specific ranking concern confirmed. Captured diagnostic exchanges can compete with older decision records; causation of original ambient failure and general prevalence NOT established. No deletion, rank tuning, index rebuild or capture changes authorized.
- One RPC duration exceeds Bash accelerator default 0.8s; not a benchmark or production timeout recommendation.
- Earlier TRANSITIONING not reproduced in this sample; demand wake, clean hibernation, daemon-independent recall and raw Hermes injection remain separately pending.
- Next bounded discriminator: one daemon-only alternate cue using historical decision terminology rather than earlier diagnostic wording, no additional Hermes chat, report ranks/score/source classes only. Then inspect actual hook context and renderer/limit behavior; avoid broad source re-discovery. Preserve approved memory authority and no-fallback isolation. No implementation or dependency promotion.

Disposition: prior daemon-only RPC PENDING superseded by PASS for observed query; retrieval relevance and automatic injection NOT accepted. Current breakpoint is alternate-cue ranking control plus bounded hook-output verification.

## 2026-12-14 — alternate-cue retrieval control

Same native RPC method and requested limit 3, alternate cue using manual-off / disabled LogonTrigger / one-shot operator / vendor persistence terminology. Response 0.094s, 20 hits. Daemon remained authenticated ok True, SLEEP, uptime 255.330881s, version 3.3.0, ANN counters zero. Both queries passed native retrieval. Timing difference is observational, not a controlled cache/performance benchmark.

- Rank 1 system cluster summary (1.121, tier x1.5, salience x1.05); rank 2 actual historical decision (1.002); rank 3 supporting architecture (0.942).
- Previously first-ranked failed assistant response moved to rank 11 (0.766). Other diagnostic exchanges still compete. Cue sensitivity established for these two samples, not population-wide ranking defect or cause of original ambient failure.
- Ranks 12–20 were score-zero pending-recency records, several unrelated. This suggests extra result categories beyond semantic ranking; exact limit/expansion semantics remain unverified. No pruning or ranking changes authorized.
- Full session IDs in observed RPC records exceed 64 characters; Python adapter filenames use sanitized/truncated identifiers. Earlier filename-length observation alone does not establish collision or mismatch. Verify state scope against original full IDs when inspecting cache behavior.

**Next diagnostic breakpoint:** stop repeating semantic searches. Inspect installed Hermes shell-hook dispatch and context-consumption code for pre_llm_call, then bounded direct recall-hook output verification (first-turn and relevant cached per-turn, using sanitized metadata only). Distinguish actual injected context from hook output and model self-report. No new capture-producing conversations solely for ranking comparison. Daemon demand wake and process-absent recall remain separate unqualified gates. No raw memories, session IDs, credentials, or runtime modifications committed.

## 2026-12-14 — recall adapter serialization failure and UTF-8 control

Installed Hermes source inspection confirmed pre_llm_call receives original user message/session/first-turn flag, accepts nonempty JSON context, collects/spills oversized hook output and composes user API content. Historical api_content sidecar replay preserves previously sent content; actual live injection and exact shell serialization remain unverified. Persistence-disabled turns skip collection.

Direct installed Python recall hook, synthetic first-turn payload (both top-level and extra fields), authenticated iai daemon SLEEP before/after: 1.781s, exit 1, stdout 0, stderr 758 characters. Repeated probe traceback identifies main line 142 print(json.dumps({"context": text}, ensure_ascii=False)); Python 3.11 CP1252 stdout raises UnicodeEncodeError on U+FFFD at position 1822. Nonempty context reached serialization; no injectable JSON delivered in this environment. Actual live Hermes child encoding not yet independently established.

Process-local -X utf8 control: exit 0, stdout 2803 characters, stderr 0, valid JSON, context 2724 characters, replacement character present. Target historical decision markers absent; availability/no-record markers also absent. Corrective control confirms encoding issue in tested environment, not relevance or end-to-end live acceptance. Origin of U+FFFD unknown. Synthetic session-start operations may generate normal telemetry/cache artifacts; no capture hook or inference invoked.

Next: isolated deterministic ASCII JSON serialization regression using same Unicode payload, then source-controlled narrow Windows adapter correction (ensure_ascii=True candidate) with installed/deployed provenance, rollback and live acceptance separately gated. Do not edit installed hook until authorized. Query-specific recall parity and ranking concerns remain separate work; do not introduce new memory authority or change global code page. Provisional planning keys MEM-UTF8, MEM-RECALL, MEM-RANK are not allocated tickets. No raw memory/session identifiers/credentials committed. No runtime file edits or permanent correction applied.


## 2026-12-14 — MEM-UTF8 installed; live acceptance pending

This dated continuation supersedes all earlier pending/authorization language for MEM-UTF8 only. Owner authorized source implementation, merge, and controlled installation. PR #87 merged at b391352e0e14345be35fdd4f4a06254cd7f7c780; reviewed head 936e9caa866fdbd9841b6e33f9bbd6bf8616b45d. Source and tests exactly match reviewed blobs. Linux synthetic 9/9, Windows Python 3.11.3 synthetic 9/9, real-adapter stubbed serialization 8/8 expected outcomes. CI pre-merge run 49249306637 and post-merge run 49250033082 both successful on Ubuntu/Windows for existing source stages. Separate MEM-UTF8 CI stage not established.

Original active and package template SHA256 B5F5542374D2BFCD7F07DCC108A83AB3BC81626FF54C633349AEB577C04115B6. Both replaced with D3F862A0F975492D94BDAAFC859A2D5FE174E8E6EA7898C18C4053348DB6966D; exact one-line ensure_ascii=True change, ACL verification passed. Verified backups and original ACL SDDL under companion profile backups/mem-utf8-20261214-043109. No global encoding, retrieval, ranking, capture, store, dependency or task configuration changes performed. Gateway default-profile multiplexer PID 16624 unchanged through installation; scheduled task Hermes_Gateway reported Running; iai daemon last observed absent before installation (exit cause unknown). Doctor subsequently executed both hooks: recall valid JSON, exit 0, 1.576s; capture unchanged and clean empty stdout, exit 0, 0.105s. Exactly one issue: recall script changed since consent. Approval is event/command matching in inspected installed source, with separate timestamp drift warning. Consent refresh by supported revoke + interactive reapproval, shared gateway restart and actual conversation injection proof pending. Do not infer daemon state after doctor; it can invoke normal session-start. No additional local action performed after operator stopped.

Next: docs/hermes/mem-utf8-windows-resume-2026-12-15.md (repository continuation runbook); docs/hermes/mem-utf8-serialization-qualification.md (current status). Preserve manual-off; existing vendor task on-demand only, no blind service install/reconciliation. Installed reported Hermes revision a6d60eda2aa6 source review confirms doctor uses production run_once serialization/spawn, but not live dispatcher proof; upstream Windows restart can reconcile task registration, so inspect and prefer existing task on-demand path with trigger invariance. Actual local source may differ from upstream commit; verify relevant source/CLI before action.

MEM-RECALL remains separate: first-turn generic session-start and per-turn cache path ignore current prompt; relevant native semantic recall confirmed; target markers missing even after process-local UTF-8 control. Do not tune rank or recapture diagnostic conversations repeatedly. MEM-RANK remains evidence-limited, not an accepted root cause. Neither newer dependency version is promoted. #83 and #84 remain independent draft candidates awaiting live gates. #86 companion roadmap separate planning direction only. No runtime actions or new deployment claims made in documentation session.


## 2026-12-15 — MEM-UTF8 closure update

MEM-UTF8 ACCEPTED / CLOSED. See [canonical live acceptance evidence](mem-utf8-serialization-qualification.md). Owner confirmed successful model response and persisted 2881-character iai-attributed context with five non-ASCII characters, no unavailable marker, daemon authenticated SLEEP. Earlier daemon-absent attempt persisted exact unavailable status; provider offline independently. Consent refreshed, doctor clean, corrected task login trigger disabled, on-demand restart preserved corrected task XML. No further encoding changes. Daemon-independent recall/demand wake, query relevance, newer dependency qualification and #83/#84 remain separate. Next decision is intended Hermes target baseline, then bounded remaining memory/lifecycle work; no upgrades authorized by this record.
