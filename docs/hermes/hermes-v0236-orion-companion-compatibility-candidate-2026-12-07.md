# Hermes v0.23.6 / Orion COMPANION compatibility candidate — 2026-12-07

**Disposition:** IMPLEMENTATION CANDIDATE / NOT DEPLOYED / NOT ACCEPTED. This is a source-only follow-up to the observed Windows startup failure. Orion Master PRD v2.9, including manual-off and profile credential ownership, remains controlling. No host configuration or iai store changes are authorized by this document.

## Observed host facts (operator output)

- Hermes v0.23.6: default-profile host gateway PID 34908 serves both `default` and `companion`.
- `hermes -p companion gateway start` refuses a second gateway with exit 78, as designed for a served named profile.
- Default gateway registered task `Hermes_Gateway` showed `Ready`; neither listener owned by PID 34908 (ports 54819 and 54796) was the Orion HTTP API on 8642.
- `GET http://127.0.0.1:8642/health` failed to connect.
- Neither profile had explicit `platforms.api_server.enabled/host/port` in `config.yaml`. Default `.env` lacked `API_SERVER_KEY` and `API_SERVER_ENABLED`; companion `.env` contained both. **Values of secrets were not collected.**
- iai-pme 3.3.0 daemon answered `ok: True`, `state: WAKE`. Orion's two **Python** shell-hook commands for `pre_llm_call` and `on_session_end` are registered and approved; their `.py` files and venv Python exist. iai's standard `.sh` installer status does **not** describe these custom Windows hooks.

## Source-level corrective design

1. **Gateway start**: `Start-Orion.ps1` unparks a companion only when `gateway.parked` is present; otherwise it uses Hermes v0.23.6 `gateway ensure --json` to discover/ensure the shared owner. Only a ready receipt passes. No `--force`, `gateway.standalone`, new service, or second gateway is installed.
2. **HTTP readiness**: independently require `http://127.0.0.1:8642/p/companion/health`. This is the **HUD** dependency, **not** proof of iai function. When unavailable, Start fails closed with a configuration-specific error; it never writes a default-profile key or starts an independent listener.
3. **HUD proxy**: the published bridge explicitly targets `companion`; all upstream request/stream routes are rewritten under `/p/companion` on the shared listener and use **only the existing companion API_SERVER_KEY** loaded server-side. Browser-visible requests never receive the credential. Test fixtures retain a route-less mode for legacy unit tests.
4. **Stop**: `hermes -p companion gateway stop` parks only the companion in multiplex mode; the launcher checks the vendor-owned `gateway.parked` marker before reporting companion shutdown. The shared default host is untouched; Orion-owned HUD and Ollama ownership checks remain in place. No mass process kill.
5. **Memory**: no modifications to the iai venv, Task Scheduler task, `.iai-mcp` encrypted store/key, hook scripts, or MCP registration. Memory verification is independent of the HUD path.

## Separate iai verification — on the operator's Windows host only

The source review and static registration checks do **not** prove real recall. With the existing daemon and CLI:

```powershell
$Base = "$env:LOCALAPPDATA\hermes\profiles\companion\iai\venv\Scripts"
& (Join-Path $Base "iai-mcp.exe") daemon status
hermes -p companion hooks list
$Cli = Join-Path $Base "iai.exe"
if (Test-Path -LiteralPath $Cli) {
    & $Cli recall "REPLACE-WITH-A-NON-SENSITIVE-KNOWN-MEMORY-CUE"
}
```

The `iai recall` operation is store read-only. It tests the iai data path, **not** whether Hermes injected a memory. Next, in a **new companion Hermes conversation**, ask for a previously stored fact without including its answer (for example through `hermes -p companion chat`, bypassing the Orion HUD). That turn invokes the configured ambient hooks and may append new capture evidence; only do this as an approved live smoke. Record the answer and, if needed, sanitized hook execution evidence, not private memory data. Never use the `.sh` hook installer as a repair for the existing `.py` hooks.

## Host HTTP prerequisites — NOT changed by this branch

The shared API listener belongs to `default`. With multiplexing, the companion's API_SERVER_KEY authenticates requests to `/p/companion/...`, but does not itself activate a second listener. Hermes source requires a usable host listener key. Before any host edit, the operator must approve:

- A **new distinct strong** `default` API key, `API_SERVER_ENABLED=true`, and a loopback-only listener at `127.0.0.1:8642`; do **not** copy the companion key.
- A protected backup and rollback target for `default` `.env` or equivalent `config.yaml` values. Do not print keys in terminal output, logs, tests, or PR text.
- Whether the shared host can reconcile the listener live; verify metadata and `/health` before considering a controlled host restart.
- Distinct-key test: companion key works on `/p/companion/v1/capabilities`, default key is rejected on the companion prefix, companion key is rejected on unprefixed default routes; no user chat needed for these GET requests.

**Do not enable `gateway.standalone`, use `--force`, or restart/stop the existing shared host merely to pass the old launcher.**

## Manual-off lifecycle decision still required

The accepted Orion contract includes **no Hermes login auto-start** and a clean Stop Orion. Multiplexing makes the default gateway a shared host resource, potentially used by profiles outside Orion. The candidate therefore deliberately parks `companion` on Stop but does **not** claim the host gateway was shut down.

Before deployment acceptance, the owner must approve one consistent host-owner policy and verify it after reboot/logoff:

- If the default host was already running before Start Orion, Stop must never terminate it; companion should remain parked, with other profiles unaffected.
- If Start Orion causes a previously absent host to start, leaving that host running after Stop may violate the strict manual-off expectation. This is **OPEN / BLOCKING** pending host ownership, other-profile activity, and Task Scheduler trigger reconciliation. Do not silently call a parked companion equivalent to a completely stopped Hermes host.
- Stop must also behave safely if the gateway is unavailable, a turn is in progress, or the profile is already parked. A failed park keeps launcher state for diagnosis; it must not tear down the shared host.

## Validation and release gates

- CI: cross-platform Python HUD/unit tests, operator lifecycle static tests, and JS tests. A passing static test is not Windows runtime acceptance.
- Windows source checks: parse-check both PowerShell operator scripts with `System.Management.Automation.Language.Parser`; run candidate tests in a fresh PowerShell process with recorded exit code. Do not paste long repair scripts directly into the interactive console.
- API: verify a single shared gateway and `GET /p/companion/health`, then authenticated companion capabilities, session list, stream, action/approval paths. Confirm browser never receives keys. Run an explicit distinct-key negative case.
- UI: check the installed source and active deployed `orion_hud_bridge.py` match; render and inspect the actual HUD; verify its session and approval functions.
- Lifecycle: cold Start/Stop, repeated Start, repeated Stop, default already active, default absent, task trigger policy, and a real manual-off reboot/logon. Confirm no second gateway/PID and no unintended host shutdown.
- Memory: read-only iai recall, then separately approved ambient capture/recall smoke; verify daemon/store/key unchanged by the code deployment itself.
- Rollback: snapshot installed `Start-Orion.ps1`, `Stop-Orion.ps1`, `Hud-Operator.ps1`, HUD bridge + baseline config and hashes before replacement. Restore the **entire coherent operator/HUD set**, not individual mismatched files, and prove the previous path is functional under a compatible Hermes baseline. Do not roll back the iai database/key.

**Deployment, default-host configuration change, and functional acceptance have NOT occurred.** This branch must remain draft until the host policy and required live tests are resolved.
