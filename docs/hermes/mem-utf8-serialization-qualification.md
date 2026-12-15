# MEM-UTF8 — exact-artifact serialization correction

Status (2026-12-15): **ACCEPTED / CLOSED — installed and live-verified.** Serialization correction only; daemon-independent recall and demand wake are not requalified. Historical gates below remain provenance.

Observed iai 3.3.0 active hook and package template both SHA256 B5F5542374D2BFCD7F07DCC108A83AB3BC81626FF54C633349AEB577C04115B6. Original source ownership remains unverified; this is an Orion exact-artifact compatibility correction, not an upstream patch or vendor distribution claim. CP1252 stdout failed serializing U+FFFD with ensure_ascii=False; process-local UTF-8 control succeeded, but target recall relevance remains unresolved. Operator isolated ASCII JSON round-trip passed.

## Implementation

scripts/iai/mem_utf8_stage.py accepts two distinct original artifacts, requires identical bytes and exact observed SHA256, requires one old statement and no new statement, substitutes only ensure_ascii=False -> True, checks reverse transformation, writes a new exclusive output file, prints resulting hash. No default installed paths, no automatic installation or execution, no environment/config/store changes. Output must be in an operator-selected scratch directory outside installed paths; script does not enforce directory containment. Never use a staged output after a failed command. Original encoding/newlines preserved. No bypass flag. Re-running against already patched or changed artifacts refuses. Output hash cannot be established until exact original bytes are available.

## Regression evidence

Linux Python 3.13.5, isolated local scratch checkout of the two new source files:
`python -m unittest discover -s tests/iai -v` — 9 tests passed (4.419s).
Git blob SHA comparison against committed files verified both match locally tested bytes.
Tests reproduce CP1252 crash, verify CP1252/UTF-8 first/later synthetic output round-trip, exact delta and unchanged originals, hash/mismatch/duplicate-path/statement guards, exclusive destination and CLI refusal. No actual adapter code, Windows execution, model, daemon, user memory or network used in tests. No full repository regression executed.

## Next qualification (separate from installation)

On Windows use clean checkout of this PR. Run test suite with the installed iai Python interpreter. Stage exact artifacts in a newly created scratch directory (not in any installed profile/package directory). Stage command:

```powershell
$Base = "$env:LOCALAPPDATA\hermes\profiles\companion\iai\venv"
$Python = Join-Path $Base "Scripts\python.exe"
$Active = "$env:LOCALAPPDATA\hermes\profiles\companion\agent-hooks\iai-mcp-hermes-recall.py"
$Template = Join-Path $Base "Lib\site-packages\iai_mcp\_deploy\hooks\iai-mcp-hermes-recall.py"
$Scratch = Join-Path $env:TEMP ("orion-memutf8-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $Scratch -ErrorAction Stop | Out-Null
& $Python -m unittest discover -s tests/iai -v
if ($LASTEXITCODE -ne 0) { throw "Regression failed" }
$Candidate = Join-Path $Scratch "iai-mcp-hermes-recall.py"
& $Python scripts/iai/mem_utf8_stage.py --active $Active --template $Template --output $Candidate
if ($LASTEXITCODE -ne 0) { throw "Staging failed" }
Get-FileHash -Algorithm SHA256 -LiteralPath $Active,$Template,$Candidate
```

Do not execute staged hook from scratch as though installed: sibling executable resolution and relative paths differ. For actual-adapter isolated qualification, exercise staged source using a harness that supplies synthetic first-turn subprocess result and per-turn cache content, or equivalent controlled dependency stubs; verify original vs candidate Unicode round-trip, no actual memory access, output/exit behavior and original hashes unchanged. Actual Windows qualification is pending; no claim of first/subsequent-turn production behavior. If owner later authorizes install, establish exact file backups/ACL preservation, guarded replacement of both active and template with rollback on partial failure, approval/hash implications, and required gateway restart under OR-MEM-015. Test live Hermes injection separately, including daemon-independent recall and demand wake; no assertion that serialization fix addresses ranking, retrieval relevance or U+FFFD origin. MEM-RECALL and MEM-RANK remain separate. No global encoding changes, config changes, dependency upgrade, merge or deployment performed.


## 2026-12-14 — Windows exact-artifact qualification result

Operator-reported clean detached checkout d071866e4c509fb80c4fb483b6fd249d335308b9, native iai Python 3.11.3; committed tests 9/9 PASS in 0.432s. Active and package original SHA256 remained B5F5542374D2BFCD7F07DCC108A83AB3BC81626FF54C633349AEB577C04115B6. Staged candidate SHA256 D3F862A0F975492D94BDAAFC859A2D5FE174E8E6EA7898C18C4053348DB6966D. Git no-index diff showed only ensure_ascii=False -> True. LF/CRLF warning informational; byte-level staging guard passed.

Actual original and candidate main() exercised with synthetic _load_payload, _session_start and _per_turn, forced PYTHONIOENCODING=cp1252 or utf-8, PYTHONUTF8=0. Eight expected outcomes PASS: original CP1252 raises UnicodeEncodeError and returns no stdout on both branches; original UTF-8 and candidate both encodings round-trip Unicode on both branches, candidate ASCII wire output, zero stderr in successful cases. Original active and staged candidate hashes unchanged after harness. No live recall, real cache path, Hermes inference, hook installation or daemon operations in this test. Harness was operator-run, not committed as an automated test. Totals 9 Linux synthetic + 9 Windows synthetic + 8 actual-adapter isolated outcomes, not 26 unique tests. Evidence supplied via operator transcript, not independently rerun by reviewer.

Isolated encoding qualification complete. Next gate: merge-readiness review including scope, hash guard and installation/rollback control ownership; no merge or installation authorized by qualification alone. Live Hermes context delivery, real retrieval/cache behavior, daemon-independent recall/demand wake and target relevance remain unverified. No further encoding discovery required unless new contradictory evidence arises.


## 2026-12-14 — source merge, installation and doctor result

- Merge-readiness reviewed at 936e9caa866fdbd9841b6e33f9bbd6bf8616b45d; PR #87 merged at b391352e0e14345be35fdd4f4a06254cd7f7c780. All three reviewed blobs verified identical on main. Merge method retained commit history. GitHub Actions [pre-merge #225](https://github.com/S-Pillow/orion-personal-ai/actions/runs/49249306637) and [post-merge #226](https://github.com/S-Pillow/orion-personal-ai/actions/runs/49250033082) both completed successfully, Ubuntu and Windows existing source stages; no separately identified MEM-UTF8 CI stage. Post-merge source verification plus CI, not a new independent native adapter run.
- Owner authorized installation; reverified original and staged hashes, backed up both originals and captured ACL SDDL. Rollback root: `%LOCALAPPDATA%\hermes\profiles\companion\backups\mem-utf8-20261214-043109`. Files: active-recall.py.bak, package-recall.py.bak, active-acl.txt, template-acl.txt. Original SHA256 B5F5542374D2BFCD7F07DCC108A83AB3BC81626FF54C633349AEB577C04115B6 for both backups.
- Guarded in-place replacement succeeded for both installed files, both corrected SHA256 D3F862A0F975492D94BDAAFC859A2D5FE174E8E6EA7898C18C4053348DB6966D, ACL comparisons passed. No rollback invoked. Two-file installation was not atomic; interruption could require manual restoration. Gateway default-profile multiplexer PID 16624 unchanged; task Hermes_Gateway Running. iai last observed absent before installation; do not infer post-doctor state. No explicit daemon operation, task mutation, capture change, dependency change, config/global encoding change or memory repair authorized/performed.
- Hook listing after replacement: recall and capture still allowed; recall mtime now 2026-12-14T09:34:14.006753Z vs original 2026-08-30T00:31:19.395547Z. Capture approval unchanged. Installed source compares event/command, not content hash or timestamp in consent decision.
- Hermes companion hooks doctor: recall exists/runnable/allowlisted, valid JSON on synthetic payload, exit 0, 1.576s; capture exists/runnable/unchanged, empty stdout, exit 0, 0.105s. Exactly one issue remains: recall script modified since approval. Doctor recommends revoke exact command then reapprove. Doctor output does not prove nonempty parsed context or live injection. Reported Hermes source revision a6d60eda2aa6 uses same production spawn/serialization in doctor, UTF-8 parent pipe decoding, event metadata in extra, and can stamp composed context as api_content. Local exact behavior still requires validation.
- Owner ended operator session at this point. Consent refresh, current task trigger state, controlled shared-gateway restart and live context-delivery evidence remain pending. Do not claim acceptance or repeat installation solely because this record is read later. Actual installed artifacts must be rechecked for drift before next session.

## Outstanding limitations and acceptance separation

Serialization qualification is complete, and installed doctor execution succeeded. Full MEM-UTF8 acceptance requires actual conversation context delivery and no hook regression. Target historical recall relevance, daemon-independent recall, confirmed hibernation/demand wake, and newer dependency promotion remain distinct. Upstream original adapter provenance and U+FFFD origin remain unresolved; do not perform speculative repair. Follow the continuation runbook and record only redacted metadata, not raw memories or session IDs.


## 2026-12-15 — live acceptance and closure

Owner-reported Windows execution evidence:
- Preflight: both installed corrected hashes, both original backup hashes and saved ACL comparisons PASS. Existing shared default gateway PID 16624, iai daemon absent. Hermes_Gateway LogonTrigger unexpectedly enabled; iai-mcp-daemon trigger disabled. Non-elevated task correction denied (0x80070005); no successful mutation by that command. Owner disabled only the Hermes login trigger through elevated Task Scheduler UI. Trigger False and PID 16624 preserved. Full task-definition invariance against the original pre-correction XML not established; cause of drift unknown.
- Recall consent revoked/reapproved interactively, new approval 2026-12-15T08:39:03.639259Z; capture original approval 2026-08-30T00:32:43.838756Z preserved. Doctor: both executable, allowed, unchanged since approval; recall valid JSON exit 0 in 1.314s, capture empty stdout exit 0 in 0.155s; all shell hooks healthy.
- Controlled default host stop drained cleanly, task Ready, old PID absent. Companion stale gateway_state.json warning during stopped interval, no repair. Existing Hermes_Gateway task started on demand at 03:44:23 local; new PID 27628, companion multiplexed, task XML exactly equal to corrected pre-restart snapshot, trigger False, both approvals preserved. iai absent. No vendor reinstall/reconcile path used.
- Test A: fresh companion turn, model connection failed after repeated retries (~5m58s). Ollama process/listener absent, loopback 11434 connection refused. Read-only companion state.db query matched exactly one user row; api_content present with exact prompt prefix, 29 appended characters, exact status `[iai-mcp memory: UNAVAILABLE]`. Initial marker check was too narrow and corrected. This proves status injection/persistence but not substantive memory. Daemon remained absent. No proof of normal hibernation.
- Ollama manual foreground start with process-local ROCm setting instructed; exact startup/health output not supplied. Owner manually started iai using vendor mechanism; authenticated 3.3.0 SLEEP status ok True. Test B fresh companion turn: exactly one matching row, api_content present, prompt prefix preserved, 2881 appended characters, iai-mcp marker present, no unavailable marker, five non-ASCII characters, no U+FFFD. Owner explicitly confirmed model answered OK. Daemon afterwards ok True SLEEP uptime 150.929854s; ANN reuse collisions/fence reopens/writer fallbacks all zero, wake spool sweep ok, embedding identity match True, code digest unchanged. No raw memory, session IDs or secrets retained here.
- A/B changed both provider and daemon availability; not strict single-variable experiment. Sidecar metadata establishes observed Unicode-containing iai-attributed composed context and completed inference, not exact original-to-wire byte comparison, historical relevance, actual provider encoding or canonical capture acceptance. First/later branch round-trip covered by prior isolated harness; live later-turn not separately exercised. No new capture hook error in doctor; live canonical capture not requalified. No explicit runtime shutdown after B observed; last gateway PID 27628, daemon responding, model completed. Do not assume current state persists.

Disposition: MEM-UTF8 ACCEPTED / CLOSED for scoped serialization correction. No further encoding tests or edits required absent contradictory evidence. Preserve backups. Remaining concrete defect: daemon-absent session-start returned UNAVAILABLE; prior native daemon-independent recall and demand wake acceptance on iai 3.0.8 does not qualify 3.3.0. Distinguish process absence from confirmed hibernation. MEM-RECALL (query-aware recall and availability/lifecycle) and MEM-RANK (cue sensitivity, not established general defect) remain separate. Decide target Hermes release qualification before version-specific patches; no promotion of installed 0.23.6/3.3.0 or researched 1.0.3. PRD v2.9 controlling. No memory repair/reindex/rank changes or upgrade.
