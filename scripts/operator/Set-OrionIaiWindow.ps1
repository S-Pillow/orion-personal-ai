# Hides the console window of iai's background task, or brings it back.
#   Set-OrionIaiWindow.ps1          hide it
#   Set-OrionIaiWindow.ps1 -Show    undo
# Takes effect the next time iai starts. A running iai is not touched.
# If it says "Access is denied", run it as administrator.
[CmdletBinding()]
param([switch]$Show)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

try {
    . (Join-Path $PSScriptRoot "Iai-Operator.ps1")
    Set-OrionIaiWindow -Hidden (!$Show)
    exit 0
}
catch {
    Write-Host "iai window: NOT CHANGED - $($_.Exception.Message)"
    exit 1
}
