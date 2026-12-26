# Orion HUD

The accepted Core identity is the [Astra glass-orb baseline](../docs/design/astra-core-baseline.md).
Read that contract before changing Core artwork or eye rendering.

This directory contains the loopback interface for the COMPANION profile.

## What this build does

- serves a local HUD at `http://127.0.0.1:8765`
- observes Hermes liveness without starting it
- keeps `API_SERVER_KEY` out of browser JavaScript
- lists Hermes sessions, skills, a job count, and advertised capabilities
- shows Orion reminder state and history, with scoped creation, pause, resume and cancellation
- creates a named persisted Hermes session
- loads persisted Hermes message history
- streams a typed turn from `/api/sessions/{id}/chat/stream`
- renders live assistant deltas and tool lifecycle events
- captures the active Hermes `run_id` for STOP
- sends STOP through Hermes `/v1/runs/{run_id}/stop`
- renders approval requests and sends canonical `once|session|always|deny` choices

## What it cannot do

The bridge contains no process-management or shell-execution facility. It cannot:

- start or stop Hermes
- start or stop Ollama
- start or stop iai
- create/modify Scheduled Tasks
- install or update dependencies
- kill processes
- run jobs on demand or edit arbitrary Hermes jobs
- delete/fork/model-switch Hermes sessions
- steer arbitrary runs
- expose an arbitrary upstream proxy path

It is a foreground client process only.

## Requirements

- Windows 11 accepted Orion environment
- Hermes accepted pin running through the normal **Start Orion** lifecycle when live chat is desired
- Python 3.11+; no third-party Python packages are required by the bridge
- COMPANION profile `API_SERVER_KEY` available from `%LOCALAPPDATA%\hermes\profiles\companion\.env`, or explicitly supplied in process environment as `ORION_HERMES_API_KEY`

The bridge does not modify the Hermes `.env` file.

## Phase 6 reminder qualification

This port of [#59](https://github.com/S-Pillow/orion-personal-ai/pull/59) uses the authenticated COMPANION jobs API. Hermes owns scheduling, writes, recovery and delivery. The bridge verifies the installed release stamp, checkout and source hashes of a qualified release (1.0.4 or 1.1.1) at startup. Source drift disables the reminder adapter. The jobs discovery route returns a count only.

Only jobs marked `ORION_REMINDER_V1 :: ` appear in the workspace. The form treats `30m` and `in 30m` as a single reminder and requires `every 30m` for recurrence. Supported units are minutes, hours and days. Creation requires an approved Discord channel ID in the private file `%LOCALAPPDATA%\Orion\operator\reminder-discord-channel.txt`. The installer leaves this file alone. The bridge reads a single numeric ID at startup and checks format only. Verify the intended audience before configuration. Restarting without the file disables new creation. Existing Hermes jobs retain their delivery targets. No global Discord home channel is set.

History uses read-only queries against the profile execution ledger because the jobs endpoint lacks full history. It orders runs by instant and exposes bounded fields. A retired missed one-shot requires Hermes' diagnostic to establish ownership. The actual run ID takes precedence when available. A diagnostic alone cannot prove a delivery. If both the job and identifying diagnostic disappear, the bridge cannot safely attribute an orphan ledger row. Execution success and delivery success are separate. An interrupted send can remain unknown. The recovery evidence in [#95](https://github.com/S-Pillow/orion-personal-ai/pull/95) supports duplicate suppression, with no exactly-once guarantee. An uncertain mutation triggers a fresh read. Verify the result before retrying.

The live read-only check matched COMPANION's job IDs and excluded unrelated jobs. A network-denied disposable profile exercised installed handlers for creation, pause, resume, cancellation, recurring versus single schedules, delivery failure and missed retirement. Chromium exercised a stale read during uncertain creation, explicit refresh, reload, read-only history and unavailable state. No live mutation or Discord delivery was part of this HUD qualification.

Run the native probe with `python -I -B hud/tests/probe_reminder_104.py <Hermes-PM-python.exe>`. For the isolated browser check, use a Python environment with Playwright and run `python hud/tests/capture_reconnect_hydration.py --reminders <chromium.exe>`. Both checks use synthetic inputs. Install only the integrated build containing the voice launcher changes if preserving Phase 4 on the workstation.

## Run unit tests

From the repository root:

```powershell
python -m unittest discover -s hud\tests -p "test_*.py" -v
```

The tests use an in-process fake Hermes server and consume no model calls, no VT/API quota, and no external network access.

## Start the bridge manually

From the repository root:

```powershell
python .\hud\orion_hud_bridge.py
```

Then open:

```text
http://127.0.0.1:8765
```

The bridge prints only its local URL, Hermes loopback target, whether a credential was found, and lifecycle-authority status. It never prints the credential value.

Press `Ctrl+C` to stop the HUD bridge. Stopping the bridge issues **no** Hermes/Ollama/iai stop action.

## Manual-off behavior

You may open the HUD bridge while Hermes is off. The UI should show `HERMES OFFLINE`. It must not start the accepted runtime.

For a live typed proof, start Orion only through the already-accepted Start Orion control. The HUD bridge then connects as a client.

## Configuration

Defaults:

```text
HUD bind:    127.0.0.1:8765
Hermes API:  http://127.0.0.1:8642
```

Optional bridge arguments:

```text
--port <port>
--hermes-url http://<loopback-host>:<port>
--hermes-env <path-to-companion-.env>
```

`--host` exists for explicit validation but Phase 2A rejects any value other than `127.0.0.1`.

The Hermes URL is also restricted to a bare HTTP loopback origin. LAN/public targets are intentionally rejected in 2A.

## Browser security boundary

- same-origin static UI and bridge API
- random per-process HttpOnly + SameSite=Strict UI cookie
- state-changing requests require matching `Origin`
- restrictive Content Security Policy
- no browser CORS requirement on Hermes
- no Hermes bearer key in HTML/JS responses
- explicit route construction instead of arbitrary-path proxying

This is not a claim that later LAN/mobile serving can reuse the same trust model. Remote clients require a separate authenticated design gate.

## Source contract

See:

- `docs/phase2/hermes-v0206-api-contract.md`
- `docs/phase2/phase2a-hud-bridge-design.md`

## Current Phase 5 approval display check

The P5-02A candidate displays the complete Hermes command and description as literal text in a scrollable, keyboard-focusable approval region. Earlier source preferred the command over the description and truncated it to 1,000 characters; neither behavior is suitable for exact vault diffs.

Local verification passes 74/74 Python HUD tests and 3/3 executable renderer tests. Run the latter with Node.js (no npm packages required):

```text
node --test hud/tests/test_approval_rendering.cjs
```

For the next Windows browser check, run `hud/tests/probe_approval_surface.py` with the existing Hermes venv's Python. It serves this HUD and bridge against a disposable in-memory fake API, using random loopback ports and a dummy credential. It does not load Hermes, read the COMPANION profile, or access the vault. Open the printed URL, **select `orion-hud-main` under SESSION**, then send `probe`. Inspect the complete diff through `END-OF-DIFF-100`, and choose DENY. Repeat with ALLOW ONCE, then close with Ctrl+C. The normal HUD requires a selected session before Send works. All results are simulated.

Full instructions and evidence limits: [P5-02A approval integrity](../docs/phase5/p5-02a-approval-integrity.md#next-operator-check-isolated-hud-fixture). Windows browser confirmation remains pending. The fixture does not prove a real Hermes approval or safe file mutation.
