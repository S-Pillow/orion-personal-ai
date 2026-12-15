# MEM-UTF8 — Windows continuation runbook (next operator session)

**HISTORICAL PROCEDURE — execution completed 2026-12-15. MEM-UTF8 ACCEPTED / CLOSED.** Do not rerun these steps by default. See [actual acceptance evidence](mem-utf8-serialization-qualification.md). The executed procedure included manual-off trigger drift correction in Task Scheduler UI, consent refresh, on-demand restart with unchanged corrected task XML, provider-offline Test A and successful daemon-running Test B. Provider readiness must be verified before submitting any live turn; unavailable detection must match the full `[iai-mcp memory: UNAVAILABLE]` marker. Remaining daemon-absent recall and demand-wake gates are separate.

Read [qualification record](mem-utf8-serialization-qualification.md) and [diagnostic history](iai-memory-diagnostic-handoff-2026-12-08.md) only as needed. Older pending gates in those records are historical.

## 1. One self-contained local preflight

Run from a normal PowerShell window while no active conversations, tool calls, or scheduled jobs are running. Preserve initial intended running/stopped state. Other routed profiles share the host. Do not assume yesterday's PID or daemon state persists.

~~~powershell
$ProfileRoot = "$env:LOCALAPPDATA\hermes\profiles\companion"
$HermesRoot = "$env:LOCALAPPDATA\hermes\hermes-agent"
$Base = Join-Path $ProfileRoot "iai\venv"
$Python = Join-Path $Base "Scripts\python.exe"
$MCP = Join-Path $Base "Scripts\iai-mcp.exe"
$Active = Join-Path $ProfileRoot "agent-hooks\iai-mcp-hermes-recall.py"
$Template = Join-Path $Base "Lib\site-packages\iai_mcp\_deploy\hooks\iai-mcp-hermes-recall.py"
$BackupRoot = Join-Path $ProfileRoot "backups\mem-utf8-20261214-043109"
$OriginalHash = "B5F5542374D2BFCD7F07DCC108A83AB3BC81626FF54C633349AEB577C04115B6"
$CorrectedHash = "D3F862A0F975492D94BDAAFC859A2D5FE174E8E6EA7898C18C4053348DB6966D"
foreach ($Path in @($Active,$Template)) {
    if ((Get-FileHash -LiteralPath $Path -ErrorAction Stop).Hash -ne $CorrectedHash) {
        throw "Installed artifact drift; stop: $Path"
    }
}
foreach ($Name in @("active-recall.py.bak","package-recall.py.bak")) {
    if ((Get-FileHash -LiteralPath (Join-Path $BackupRoot $Name) -ErrorAction Stop).Hash -ne $OriginalHash) {
        throw "Backup drift; stop: $Name"
    }
}
foreach ($Pair in @(
    @{Path=$Active; ACL="active-acl.txt"},
    @{Path=$Template; ACL="template-acl.txt"}
)) {
    $ExpectedAcl = (Get-Content -LiteralPath (Join-Path $BackupRoot $Pair.ACL) -Raw -ErrorAction Stop).Trim()
    if ((Get-Acl -LiteralPath $Pair.Path -ErrorAction Stop).Sddl -ne $ExpectedAcl) {
        throw "ACL drift; stop"
    }
}
"Installed hashes, backup hashes and ACLs: PASS"
hermes -p companion hooks list
hermes -p default gateway status
hermes -p companion gateway status
& $MCP daemon status
$Tasks = @(Get-ScheduledTask -ErrorAction Stop | Where-Object {
    $_.TaskName -like "Hermes_Gateway*" -or $_.TaskName -eq "iai-mcp-daemon"
})
foreach ($T in $Tasks) {
    [pscustomobject]@{
        Name=$T.TaskName
        Path=$T.TaskPath
        State=$T.State
        Enabled=$T.Settings.Enabled
        AllowStartOnDemand=$T.Settings.AllowStartOnDemand
    }
    $T.Triggers | Select-Object Enabled,@{Name="Type";Expression={$_.CimClass.CimClassName}}
}
hermes -p companion hooks revoke --help
~~~

Check: both hooks are the previously reviewed commands; only recall consent is stale (capture approval unchanged). Confirm no enabled login triggers for any Orion-related task; exactly one registered intended host task and allowed on-demand execution. If stopped, don't interpret as failure. If drift, stop at the relevant gate; do not reinstall, change task settings or start a duplicate. Do not print task action arguments or secrets. No evidence of daemon hibernation follows from an absent process alone.

## 2. Refresh only the recall hook consent

Source-confirmed supported command: hooks revoke takes the exact full command as one argument, not an event or script path. A native Python subprocess avoids PowerShell embedded-quote argument ambiguity. Run only after preflight review and if the doctor warning remains. Revoke does not edit configuration; capture stays approved.

~~~powershell
@'
import os
import shutil
import subprocess
from pathlib import Path

root = Path(os.environ["LOCALAPPDATA"]) / "hermes/profiles/companion"
exe = shutil.which("hermes.exe")
if not exe:
    raise SystemExit("No native Hermes launcher on PATH; stop.")
command = '"' + str(root / "iai/venv/Scripts/python.exe") + '" "' + str(root / "agent-hooks/iai-mcp-hermes-recall.py") + '"'
result = subprocess.run([exe, "-p", "companion", "hooks", "revoke", command])
raise SystemExit(result.returncode)
'@ | & $Python -
hermes -p companion hooks list
~~~

Expected exactly one recall consent entry removed; capture remains allowed. If no entry was removed, stop and reconcile exact command. Do not edit the allowlist JSON directly. Open a normal interactive companion chat:

~~~powershell
hermes -p companion chat
~~~

Approve only the exact reviewed recall command if prompted; decline unexpected commands. Do not submit a diagnostic chat yet. Exit using the supported interactive exit mechanism after approval, then run:

~~~powershell
hermes -p companion hooks list
hermes -p companion hooks doctor
~~~

Expected both allowed, recall approval refreshed, both executable, recall valid JSON exit 0, capture unchanged and exit 0, all shell hooks healthy. Doctor runs synthetic payloads through production spawn and may cause ordinary session-start telemetry/cache/lifecycle effects; not a purely read-only store test. If the multiplexed chat client does not prompt (client/gateway routing may differ), stop and use supported, explicitly scoped reapproval after inspecting exact installed CLI consent path. Do not set hooks_auto_accept or HERMES_ACCEPT_HOOKS globally; do not blindly invoke --accept-hooks. If necessary a one-process acceptance option may be considered only with explicit operator review of every configured hook and no unexpected entries. No bypass.

## 3. Controlled shared gateway restart without re-registering tasks

Relevant exact reported upstream revision a6d60eda2aa6:
- [Windows gateway implementation](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6/hermes_cli/gateway_windows.py): restart() calls stop(), then start(); start() may call reconcile_scheduled_task() which can delete/re-register drifted task from a template. Registration is not the same as on-demand run. This is a concrete manual-off preservation risk, not evidence that current task triggers have changed.
- [Gateway command guards](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6/hermes_cli/gateway.py): restart checks live sessions and Windows service path. Do not use force or introduce a second process.

Prefer the existing vendor Scheduled Task on-demand start after a controlled default-host stop, rather than vendor start/restart paths that may reconcile the task. Confirm on local status/trigger evidence before action. All routed profiles must be idle. If the host is already stopped tomorrow, skip stop; if it is already a fresh process launched after the hook modification, verify identity/timestamp and registration rather than restarting unnecessarily (OR-MEM-015 restart requirement still needs evidence). If host is stopped and acceptance requires it running, explicitly start on demand for the test only.

~~~powershell
# Gate: exactly one intended task, enabled, on-demand allowed, all triggers disabled.
$HostTasks = @(Get-ScheduledTask -TaskName "Hermes_Gateway" -ErrorAction Stop)
if ($HostTasks.Count -ne 1) { throw "Ambiguous host task" }
$HostTask = $HostTasks[0]
if (-not $HostTask.Settings.Enabled -or -not $HostTask.Settings.AllowStartOnDemand) {
    throw "Host task not enabled for on-demand start"
}
if (@($HostTask.Triggers | Where-Object Enabled).Count -ne 0) {
    throw "Unexpected enabled trigger; stop, do not change it"
}
# Snapshot only for local comparison; do not paste full XML.
$TaskXmlBefore = Export-ScheduledTask -TaskName $HostTask.TaskName -TaskPath $HostTask.TaskPath
hermes -p default gateway status
~~~

When actually running and all profiles idle, use the supported stop command:

~~~powershell
hermes -p default gateway stop
hermes -p default gateway status
hermes -p companion gateway status
~~~

Proceed only after both statuses confirm the shared host is absent, no other runtime owner intervened and the intended task is not Running. Do not force-stop known or unknown processes. If the supported stop refuses, errors, or leaves uncertainty, stop here.

~~~powershell
$TaskXmlAfterStop = Export-ScheduledTask -TaskName $HostTask.TaskName -TaskPath $HostTask.TaskPath
if ($TaskXmlAfterStop -ne $TaskXmlBefore) { throw "Task definition changed; stop" }
$HostNow = Get-ScheduledTask -TaskName $HostTask.TaskName -TaskPath $HostTask.TaskPath
if ($HostNow.State -ne "Ready") { throw "Host task is not Ready" }
Start-ScheduledTask -TaskName $HostTask.TaskName -TaskPath $HostTask.TaskPath -ErrorAction Stop
Start-Sleep -Seconds 5
hermes -p default gateway status
hermes -p companion gateway status
$TaskXmlAfter = Export-ScheduledTask -TaskName $HostTask.TaskName -TaskPath $HostTask.TaskPath
if ($TaskXmlAfter -ne $TaskXmlBefore) { throw "Task definition changed; stop" }
"Task definition unchanged: PASS"
hermes -p companion hooks list
& $MCP daemon status
~~~

Expected one healthy default host and companion routed through it, fresh PID/creation identity, unchanged task registration and trigger policy. If readiness delayed, bounded status recheck only; do not start twice. Direct local health and Ollama should be available using existing runtime, not new service installation. Do not assume HTTP 8642 is available in v0.23.6: default key/API listener and companion routes are a separate #84 gate. If Ollama is offline, use existing approved operator lifecycle path or stop at provider prerequisite; do not install/change provider. If task registration not suitable, stop and inspect; no repair without evidence.

## 4. One live conversation and metadata-only evidence

Goal: actual ambient context delivered by the recall hook into a real companion turn, not model self-report, not a new standalone semantic recall comparison.

Record authenticated iai status before the turn. If already running, keep it. If absent, do not label hibernation without proof. Use the existing daemon-independent path for the first controlled attempt if appropriate; distinguish absent daemon from daemon responding in SLEEP. If no context, isolate the daemon condition with one authorized vendor start and one new controlled turn rather than repeatedly querying/capturing. Manual daemon start is not a demand-wake test.

Open a fresh companion conversation via the existing supported CLI; reported exact revision routes classic and TUI turns through the gateway. Verify provider/model remains local before submitting. Send one unique, non-sensitive prompt in a new session (choose a fresh suffix and keep the exact text locally):

~~~
MEMUTF8-LIVE-20261215-A: Reply only with OK. Do not invoke tools or modify memory or files.
~~~

A real turn may invoke normal ambient capture/session persistence. This is intentional, not a promise of zero ordinary writes. Do not ask the model to dump injected context or memories. A correct reply establishes model completion only, not attribution.

After the completed turn, use the following metadata-only local read of the companion Hermes session DB (not the iai canonical store). No content, session ID or raw sidecar is printed. It uses SQLite mode=ro and query_only; it neither creates a database nor edits it. If schema or persistence differs, stop; don't open writable DB or dump rows. Match the exact prompt, not recent-session guesses. If repeated, choose a unique prompt rather than guessing which row was tested.

~~~powershell
@'
import os
import sqlite3
from pathlib import Path

db = Path(os.environ["LOCALAPPDATA"]) / "hermes/profiles/companion/state.db"
prompt = "MEMUTF8-LIVE-20261215-A: Reply only with OK. Do not invoke tools or modify memory or files."
if not db.is_file():
    raise SystemExit("Companion state.db not found; stop.")
with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True, timeout=2) as con:
    con.execute("PRAGMA query_only=ON")
    cols = {row[1] for row in con.execute("PRAGMA table_info(messages)")}
    needed = {"session_id", "role", "content", "api_content"}
    if not needed <= cols:
        raise SystemExit("Expected sidecar schema not present; inspect supported reader, no writable fallback.")
    rows = con.execute(
        "SELECT content, api_content FROM messages WHERE role=? AND content=? LIMIT 2",
        ("user", prompt),
    ).fetchall()
    print("Matching user rows:", len(rows))
    if len(rows) != 1:
        raise SystemExit("Need exactly one matched probe; stop.")
    typed, api = rows[0]
    extra = api[len(typed):] if isinstance(api, str) and api.startswith(typed) else ""
    print("API sidecar present:", bool(api))
    print("API sidecar matches prompt prefix:", bool(isinstance(api, str) and api.startswith(typed)))
    print("Appended context characters:", len(extra.strip()))
    print("iai-mcp marker present:", "iai-mcp" in extra.casefold())
    print("iai-mcp foresight marker:", "<iai-mcp-foresight>" in extra.casefold())
    print("Replacement character present:", "\ufffd" in extra)
    print("Unavailable marker present:", "[unavailable]" in extra.casefold())
'@ | & $Python -
& $MCP daemon status
~~~

Source anchor [turn_context.py](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6/agent/turn_context.py): compose_user_api_content, _stamp_api_content_sidecar and build_api_messages; sidecar stamps composed context for API replay. Local source inspection already corroborated. A sidecar may also contain gateway notes or other context. Positive appended length alone is NOT attribution. First-turn output may not have the per-turn foresight tag; negative marker does NOT prove failure. Locally inspect the appended region only if necessary, using known iai-rendered structural boundaries or a supported trace to establish attributable memory context, without sharing private contents. If attribution cannot be established, record delivery as unresolved; do not invent acceptance. Capture and ordinary persistence can happen even if answer is OK.

If first-turn proof succeeds, a single subsequent turn in the same session can check the existing per-turn branch if fresh cached content is expected; don't fabricate caches or refresh timestamps to force success. If no fresh pack is expected, distinguish no context from serialization failure. Do not repeatedly generate capture-producing diagnostic chats. If a Unicode failure reappears, preserve sanitized traceback and exact installed hashes before rollback decision.

## 5. Closure and rollback

MEM-UTF8 close only on installed hashes/ACLs, consent/doctor clean, restart/current process evidence, real attributable context delivery with no serialization failure, capture no new hook error, task/manual-off policy preserved. Native retrieval relevance, actual canonical capture integrity and candidate lifecycle remain separate evidence. Record status and stop if unresolved. At end of testing, return to the intended running/stopped state through existing operator controls; no unrelated task changes or broad process kills. Keep backups.

If regression requires rollback, stop active work and default host via supported lifecycle, verify both backups match original SHA256 and ACL files, restore both original byte streams in place, check both original hashes and ACLs (restore recorded ACL only if needed), then supported consent refresh for the restored script and controlled host restart as appropriate. Do not overwrite unexplained third-version drift. Partial failure is a recovery blocker; preserve backups and do not launch while inconsistent. No store repair, global encoding or ranking change.

## 6. Next engineering sequence after MEM-UTF8

- MEM-RECALL: exact installed Python adapter does not directly use the current prompt; native daemon-only recall returns the historical decision. Source review now confirms the reported Hermes shell payload carries user_message/is_first_turn in extra. Design only the minimal native recall accelerator/renderer parity correction, after live encoding acceptance and ownership check. Use existing authenticated Windows IPC and iai renderer; bounded time/size, no direct-store access while daemon up, no extra memory authority. Preserve daemon-independent fallback, session-scope validation, and explicit wake behavior. Need exact iai 3.3.0 local helper/render contract and live baseline, not another broad retrieval experiment.
- MEM-RANK: only if relevant query-aware delivery still fails. Two probes established cue sensitivity, competing failed diagnostic answers, extra results; no proof of general ranking defect. No deletion, reindex, rank tuning or capture suppression without specific evidence and authorization.
- #83 / #84: independent startup and shared gateway candidates. Requalify against actual runtime/topology; do not merge/promote solely on source CI. #84 exact-head fake-gateway source suite already passed; live real distinct-key routing/HUD/ambient recall/operator ownership remain open.
- Keep PRD v2.9 controlling, historical v0.22.5 migration closed, actual newer Hermes 0.23.6 and iai 3.3.0 separate candidate status. #86 planning not implementation.

## Source research and limitations

Read reported upstream a6d60eda2aa6 files on 2026-12-14: [shell_hooks.py](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6/agent/shell_hooks.py) (event/command consent, _payload_fields, _spawn parent pipe UTF-8, _serialize_payload, run_once), [hooks.py](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6/hermes_cli/hooks.py) (doctor/revoke and default payload), [hook CLI parser](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6/hermes_cli/subcommands/hooks.py) (exact command argument), [gateway Windows implementation](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6/hermes_cli/gateway_windows.py) (restart and registration reconciliation), [turn_context.py](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6/agent/turn_context.py) (context composition and sidecar). Source at reported revision is corroboration, not proof local checkout unmodified. Reapproval through actual multiplexed client and DB schema/marker attribution still need operator observation. Runbook commands prepared but not executed on workstation by remote reviewer. No extra dependency patches or local actions taken.
