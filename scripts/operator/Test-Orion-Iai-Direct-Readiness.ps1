[CmdletBinding()]
param(
    [string]$RecallCue = ""
)

# Readiness/optional direct recall only. No gateway start/stop, hook install,
# daemon install, memory migration, capture, config write, or Task Scheduler edit.
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$companionHome = Join-Path $env:LOCALAPPDATA "hermes\profiles\companion"
$bin = Join-Path $companionHome "iai\venv\Scripts"
$iaiMcp = Join-Path $bin "iai-mcp.exe"
$iaiCli = Join-Path $bin "iai.exe"
$hookRoot = Join-Path $companionHome "agent-hooks"
$hooks = @(
    Join-Path $hookRoot "iai-mcp-hermes-recall.py"
    Join-Path $hookRoot "iai-mcp-hermes-capture.py"
)
$python = Join-Path $bin "python.exe"

Write-Host "=== ORION IAI DIRECT READINESS (NO HUD) ==="
$required = @($iaiMcp, $python) + $hooks
foreach ($path in $required) {
    $exists = Test-Path -LiteralPath $path -PathType Leaf
    Write-Host "$([IO.Path]::GetFileName($path)): $exists"
    if (-not $exists) {
        throw "Required iai/Hermes component missing: $path"
    }
}

$hermes = Get-Command hermes -CommandType Application -ErrorAction Stop
Write-Host "Hermes companion shell-hook registration:"
& $hermes.Source -p companion hooks list
if ($LASTEXITCODE -ne 0) {
    throw "Hermes hook list returned exit code $LASTEXITCODE"
}
Write-Host "iai daemon status:"
& $iaiMcp daemon status
if ($LASTEXITCODE -ne 0) {
    throw "iai daemon status returned exit code $LASTEXITCODE"
}

if (-not [string]::IsNullOrWhiteSpace($RecallCue)) {
    if (-not (Test-Path -LiteralPath $iaiCli -PathType Leaf)) {
        throw "iai.exe is not installed at $iaiCli"
    }
    Write-Host "Direct iai recall (may display personal memory; redact before sharing):"
    & $iaiCli recall $RecallCue
    if ($LASTEXITCODE -ne 0) {
        throw "Direct iai recall returned exit code $LASTEXITCODE"
    }
}
else {
    Write-Host "Direct recall: NOT RUN (pass -RecallCue to run a store-read test)."
}

Write-Host "PRECONDITION_CHECKS=PASS"
Write-Host "HERMES_AMBIENT_RECALL=NOT_TESTED (requires a new Hermes companion conversation)"
