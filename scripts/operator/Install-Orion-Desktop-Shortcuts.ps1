[CmdletBinding()]
param(
    [string]$InstallDirectory = (Join-Path $env:LOCALAPPDATA "Orion\operator")
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$sourceStart = Join-Path $PSScriptRoot "Start-Orion.ps1"
$sourceStop = Join-Path $PSScriptRoot "Stop-Orion.ps1"
$sourceHudHelper = Join-Path $PSScriptRoot "Hud-Operator.ps1"
$sourceIaiHelper = Join-Path $PSScriptRoot "Iai-Operator.ps1"
$sourceIaiWindow = Join-Path $PSScriptRoot "Set-OrionIaiWindow.ps1"
$sourceIaiHidden = Join-Path $PSScriptRoot "iai-hidden.vbs"
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$sourceHudRoot = Join-Path $repoRoot "hud"
$sourceHudBridge = Join-Path $sourceHudRoot "orion_hud_bridge.py"
$sourceVoiceBridge = Join-Path $sourceHudRoot "orion_phase4_voice_bridge.py"
$sourceHudProjection = Join-Path $sourceHudRoot "action_projection.py"
$sourceHudStatic = Join-Path $sourceHudRoot "static"
$sourceNotesImport = Join-Path $repoRoot "scripts\dc02"

foreach ($requiredPath in @(
    $sourceStart,
    $sourceStop,
    $sourceHudHelper,
    $sourceIaiHelper,
    $sourceIaiWindow,
    $sourceIaiHidden,
    (Join-Path $sourceNotesImport "orion_vault_start_import.py"),
    (Join-Path $sourceNotesImport "orion_vault_markdown_ingest.py"),
    $sourceHudBridge,
    $sourceVoiceBridge,
    (Join-Path $sourceHudStatic "phase4-voice.js"),
    (Join-Path $sourceHudStatic "phase4-voice.css"),
    $sourceHudProjection,
    (Join-Path $sourceHudRoot "iai_version.py"),
    (Join-Path $sourceHudRoot "reminder_adapter.py"),
    (Join-Path $sourceHudRoot "reminder_projection.py"),
    (Join-Path $sourceHudStatic "index.html")
)) {
    if (-not (Test-Path -LiteralPath $requiredPath)) {
        throw "Missing source file: $requiredPath"
    }
}

New-Item -ItemType Directory -Path $InstallDirectory -Force | Out-Null

$orionRoot = Split-Path -Parent $InstallDirectory
$hudInstallRoot = Join-Path $orionRoot "hud"
$hudStaticDest = Join-Path $hudInstallRoot "static"
New-Item -ItemType Directory -Path $hudStaticDest -Force | Out-Null

$startDest = Join-Path $InstallDirectory "Start-Orion.ps1"
$stopDest = Join-Path $InstallDirectory "Stop-Orion.ps1"
$hudHelperDest = Join-Path $InstallDirectory "Hud-Operator.ps1"
$hudBridgeDest = Join-Path $hudInstallRoot "orion_hud_bridge.py"
$hudProjectionDest = Join-Path $hudInstallRoot "action_projection.py"

Copy-Item -LiteralPath $sourceStart -Destination $startDest -Force
Copy-Item -LiteralPath $sourceStop -Destination $stopDest -Force
Copy-Item -LiteralPath $sourceHudHelper -Destination $hudHelperDest -Force
Copy-Item -LiteralPath $sourceIaiHelper -Destination $InstallDirectory -Force
Copy-Item -LiteralPath $sourceIaiWindow, $sourceIaiHidden -Destination $InstallDirectory -Force
Copy-Item -LiteralPath $sourceHudBridge -Destination $hudBridgeDest -Force
Copy-Item -LiteralPath $sourceVoiceBridge -Destination $hudInstallRoot -Force
Copy-Item -LiteralPath $sourceHudProjection -Destination $hudProjectionDest -Force
foreach ($module in @("iai_version.py", "reminder_adapter.py", "reminder_projection.py")) {
    Copy-Item -LiteralPath (Join-Path $sourceHudRoot $module) -Destination $hudInstallRoot -Force
}
Copy-Item -Path (Join-Path $sourceHudStatic "*") -Destination $hudStaticDest -Recurse -Force
$notesImportDest = Join-Path $orionRoot "dc02"
New-Item -ItemType Directory -Path $notesImportDest -Force | Out-Null
Copy-Item -Path (Join-Path $sourceNotesImport "*.py") -Destination $notesImportDest -Force

$desktop = [Environment]::GetFolderPath("Desktop")
$powershell = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
$shell = New-Object -ComObject WScript.Shell

$startShortcutPath = Join-Path $desktop "Start Orion.lnk"
$startShortcut = $shell.CreateShortcut($startShortcutPath)
$startShortcut.TargetPath = $powershell
$startShortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$startDest`" -PauseOnFailure"
$startShortcut.WorkingDirectory = $InstallDirectory
$startShortcut.Description = "Start Orion (local model, iai memory, Hermes COMPANION, then accepted HUD and iai Brain)"
$startShortcut.IconLocation = "$powershell,0"
$startShortcut.Save()

$stopShortcutPath = Join-Path $desktop "Stop Orion.lnk"
$stopShortcut = $shell.CreateShortcut($stopShortcutPath)
$stopShortcut.TargetPath = $powershell
$stopShortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -File `"$stopDest`" -PauseOnFailure"
$stopShortcut.WorkingDirectory = $InstallDirectory
$stopShortcut.Description = "Stop Orion cleanly and release Orion-owned HUD/local runtime resources"
$stopShortcut.IconLocation = "$powershell,0"
$stopShortcut.Save()

Write-Host "Installed Orion operator controls:"
Write-Host "  $startDest"
Write-Host "  $stopDest"
Write-Host "  $hudHelperDest"
Write-Host "  $(Join-Path $InstallDirectory 'Iai-Operator.ps1')"
Write-Host ""
Write-Host "Installed Orion HUD runtime:"
Write-Host "  $hudInstallRoot"
Write-Host "Installed notes import:"
Write-Host "  $notesImportDest"
Write-Host ""
Write-Host "Desktop shortcuts:"
Write-Host "  $startShortcutPath"
Write-Host "  $stopShortcutPath"
Write-Host ""
Write-Host "No background supervisor was installed."
