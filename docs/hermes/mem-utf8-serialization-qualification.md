# MEM-UTF8 — exact-artifact serialization correction

Status: source implementation, synthetic regression and isolated exact-artifact Windows serialization qualification PASS; merge-readiness review and deployment pending. Authorized scope: source-controlled implementation and regression qualification, not live installation. Base main b1843aaaaf59f952c8495194fadd1a8d282cf1e3. Diagnostic evidence: [PR #85](https://github.com/S-Pillow/orion-personal-ai/pull/85).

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
