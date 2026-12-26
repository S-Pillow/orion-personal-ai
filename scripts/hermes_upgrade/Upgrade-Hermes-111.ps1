# Moves Orion's Hermes from 1.0.4 to 1.1.1, with the original kept whole.
#
#   -Check     Read only. Says whether this PC is ready. The default.
#   -Prepare   Builds and tests 1.1.1 in a separate folder. Orion can stay open.
#   -Apply     Orion must be stopped and iai asleep. Sets the original Hermes
#              folder aside by renaming it, upgrades a copy, and puts the
#              original back if any step fails.
#   -Verify    Read only. Run after Start Orion.
#   -Undo      Puts the original folder back. The upgraded one is kept beside it.
#
# Run it from a checkout or download of the Orion repository. It never runs
# `hermes update`, never starts or stops Orion or iai, and deletes nothing but
# its own test build.
[CmdletBinding(DefaultParameterSetName = "Check")]
param(
    [Parameter(ParameterSetName = "Check")][switch]$Check,
    [Parameter(ParameterSetName = "Prepare", Mandatory = $true)][switch]$Prepare,
    [Parameter(ParameterSetName = "Apply", Mandatory = $true)][switch]$Apply,
    [Parameter(ParameterSetName = "Verify", Mandatory = $true)][switch]$Verify,
    [Parameter(ParameterSetName = "Undo", Mandatory = $true)][switch]$Undo
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$FromCommit = "3158e0779add50282a6fa69e16e4eb2a26a9a623"
$ToCommit = "4f19896848cf7d09d934ec99c12f1c2e6c7de6ec"
$ToVersion = "1.1.1"
$PatchHash = "54d42698420f69de6b371a2b5b8f6bab0ddf436ca25ec57b2238abc8be05ed82"
$TaskNames = "Hermes_Gateway", "iai-mcp-daemon"
# Rebuilt by the installer, so not worth copying. The original keeps its own.
$Rebuilt = "hermes-agent", "cache"

$Repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$HermesHome = Join-Path $env:LOCALAPPDATA "hermes"
$OrionRoot = Join-Path $env:LOCALAPPDATA "Orion"
$Work = Join-Path $OrionRoot "hermes-upgrade"
$Source = Join-Path $Work "source-$ToVersion"
$StatePath = Join-Path $Work "state.json"

function Say([string]$Text) { Write-Host $Text }

function Invoke-Tool {
    # Runs a program, logs all its output and stops on a nonzero exit code.
    param([string]$What, [string]$File, [string[]]$Arguments, [int]$MaxExit = 0)
    $log = Join-Path $Work "log.txt"
    Add-Content -LiteralPath $log -Value "`n=== $(Get-Date -Format s) $What"
    $ErrorActionPreference = "Continue"
    & $File @Arguments 2>&1 | ForEach-Object { "$_" } | Add-Content -LiteralPath $log
    $code = $LASTEXITCODE
    $ErrorActionPreference = "Stop"
    if ($code -lt 0 -or $code -gt $MaxExit) { throw "$What failed (exit $code). Details: $log" }
}

function Get-Git {
    $git = Get-Command git -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($git) { return $git.Source }
    $own = Get-ChildItem -Path (Join-Path $HermesHome "tools\*git*\cmd\git.exe") -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($own) { return $own.FullName }
    throw "Git was not found on this PC"
}

function Get-Commit([string]$Tree) {
    $ErrorActionPreference = "Continue"
    return [string](& (Get-Git) -C $Tree rev-parse HEAD 2>$null)
}

function Get-EnvironmentPython([string]$Root) {
    # The newest dependency environment that Hermes' installer built.
    $python = Get-ChildItem -Path (Join-Path $Root "installs\*\environments\*\venv\Scripts\python.exe") -ErrorAction SilentlyContinue |
        Sort-Object { $_.Directory.Parent.CreationTimeUtc } | Select-Object -Last 1
    if (!$python) { throw "No Hermes Python environment under $Root" }
    return $python.FullName
}

function Get-Size([string]$Root, [string[]]$Skip = @()) {
    # Files, bytes and links, without following links.
    $total = @{ Files = 0; Bytes = [long]0; Links = @() }
    $queue = New-Object System.Collections.Queue
    $queue.Enqueue((New-Object IO.DirectoryInfo $Root))
    while ($queue.Count) {
        $folder = $queue.Dequeue()
        foreach ($item in $folder.GetFileSystemInfos()) {
            if ($folder.FullName -eq $Root -and $Skip -contains $item.Name) { continue }
            if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { $total.Links += $item.FullName }
            elseif ($item -is [IO.DirectoryInfo]) { $queue.Enqueue($item) }
            else { $total.Files++; $total.Bytes += $item.Length }
        }
    }
    return $total
}

function Get-Blockers {
    # Anything still using the Hermes folder. Renaming it needs everything closed.
    $blockers = @()
    foreach ($process in Get-CimInstance Win32_Process) {
        if ($process.ProcessId -eq $PID) { continue }
        if ("$($process.ExecutablePath) $($process.CommandLine)" -like "*$HermesHome\*") {
            $blockers += "$($process.Name) (PID $($process.ProcessId))"
        }
    }
    foreach ($port in 8642, 8765) {
        if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) { $blockers += "port $port is in use" }
    }
    foreach ($name in $TaskNames) {
        $task = Get-ScheduledTask -TaskPath "\" -TaskName $name -ErrorAction SilentlyContinue
        if ($task -and $task.State -eq "Running") { $blockers += "scheduled task $name is running" }
    }
    return $blockers
}

function Get-TaskDefinitions {
    $tasks = [ordered]@{}
    foreach ($name in $TaskNames) {
        $task = Get-ScheduledTask -TaskPath "\" -TaskName $name -ErrorAction SilentlyContinue
        $tasks[$name] = if ($task) { [string](Export-ScheduledTask -TaskPath "\" -TaskName $name) } else { "" }
    }
    return $tasks
}

function Read-State {
    if (!(Test-Path -LiteralPath $StatePath)) { return $null }
    return Get-Content -LiteralPath $StatePath -Raw | ConvertFrom-Json
}

function Write-State([hashtable]$State) {
    # Swapped in whole: this file is how -Undo finds the original after a power cut.
    $new = "$StatePath.new"
    $bytes = (New-Object Text.UTF8Encoding $false).GetBytes(($State | ConvertTo-Json -Depth 5))
    $stream = New-Object IO.FileStream($new, [IO.FileMode]::Create)
    try { $stream.Write($bytes, 0, $bytes.Length); $stream.Flush($true) }
    finally { $stream.Dispose() }
    if (Test-Path -LiteralPath $StatePath) { [IO.File]::Replace($new, $StatePath, [NullString]::Value) }
    else { [IO.File]::Move($new, $StatePath) }
}

function Copy-Tree([string]$What, [string]$From, [string]$To, [string[]]$SkipTop = @()) {
    $arguments = @($From, $To, "/E", "/COPY:DATS", "/DCOPY:DAT", "/XJ", "/R:2", "/W:2", "/NFL", "/NDL", "/NP", "/NJH")
    if ($SkipTop) { $arguments += "/XD"; $arguments += @($SkipTop | ForEach-Object { Join-Path $From $_ }) }
    Invoke-Tool $What "robocopy.exe" $arguments -MaxExit 7
}

function Install-Stage([string]$Name, [string]$Tree, [string]$Root) {
    Say "  $Name..."
    Invoke-Tool "Hermes installer: $Name" "powershell.exe" @(
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", (Join-Path $Tree "scripts\install.ps1"),
        "-Stage", $Name, "-NonInteractive", "-InstallDir", $Tree, "-HermesHome", $Root)
}

function Test-Ready {
    # Returns the reasons this PC cannot be upgraded, and prints what it found.
    $problems = @()
    if (!(Test-Path -LiteralPath (Join-Path $HermesHome "hermes-agent\.git"))) { return @("No Hermes install at $HermesHome") }
    $commit = Get-Commit (Join-Path $HermesHome "hermes-agent")
    if ($commit -eq $FromCommit) { Say "Hermes: 1.0.4, as expected" }
    elseif ($commit -eq $ToCommit) { return @("Hermes $ToVersion is already installed") }
    else { $problems += "Hermes is at an unexpected version ($commit)" }

    $copy = Get-Size $HermesHome $Rebuilt
    $drive = New-Object IO.DriveInfo ([IO.Path]::GetPathRoot($HermesHome))
    $free = $drive.AvailableFreeSpace
    # The copy, plus room for the test build and the new install.
    $need = $copy.Bytes + 8GB
    Say ("Disk: {0:N0} GB free, about {1:N0} GB needed" -f ($free / 1GB), ($need / 1GB))
    if ($free -lt $need) { $problems += "Not enough free disk space" }
    elseif (($free - $need) / $drive.TotalSize -lt 0.1) {
        Say "Note: the drive would end up more than 90% full, and Hermes then reports DEGRADED."
    }
    if ($copy.Links.Count) { $problems += "Links inside the Hermes folder need a manual look: $($copy.Links -join ', ')" }
    foreach ($name in $TaskNames) {
        $task = Get-ScheduledTask -TaskPath "\" -TaskName $name -ErrorAction SilentlyContinue
        if (!$task) { $problems += "Scheduled task $name was not found" }
        elseif (@($task.Triggers | Where-Object { $_ -and $_.Enabled }).Count) { $problems += "Scheduled task $name starts at sign-in" }
    }
    return $problems
}

function Invoke-Prepare {
    $problems = @(Test-Ready)
    if ($problems) { throw ($problems -join "; ") }
    $patch = Join-Path $Repo "compat\hermes\v1.1.1-orion.patch"
    if ((Get-FileHash -LiteralPath $patch -Algorithm SHA256).Hash -ne $PatchHash) { throw "Orion's patch file is not the reviewed one" }

    $git = Get-Git
    if (Test-Path -LiteralPath $Source) { Remove-Item -LiteralPath $Source -Recurse -Force }
    Say "Downloading Hermes $ToVersion..."
    # Exact line endings matter: Orion checks these files byte for byte.
    Invoke-Tool "Download" $git @("clone", "-q", "--depth", "1", "--branch", "v$ToVersion", "-c", "core.autocrlf=false", "-c", "core.eol=lf",
        "https://github.com/NousResearch/hermes-agent", $Source)
    if ((Get-Commit $Source) -ne $ToCommit) { throw "The download is not the reviewed Hermes commit" }
    Invoke-Tool "Apply Orion's patch" $git @("-C", $Source, "apply", "--whitespace=nowarn", $patch)

    # A throwaway install, so a problem shows up here and not in the live folder.
    $test = Join-Path $Work "test"
    if (Test-Path -LiteralPath $test) { Remove-Item -LiteralPath $test -Recurse -Force }
    $tree = Join-Path $test "hermes-agent"
    Copy-Tree "Copy the source for testing" $Source $tree
    Say "Building it in a test folder. This takes several minutes:"
    Install-Stage "venv" $tree $test
    Install-Stage "python-deps" $tree $test
    $python = Get-EnvironmentPython $test
    Say "Testing it on this PC..."
    Invoke-Tool "Qualification" $python @("-I", "-B", "-X", "utf8", (Join-Path $Repo "compat\hermes\qualify.py"), $tree)
    foreach ($extra in @(), @("--save-failure")) {
        Invoke-Tool "Reminder recovery $extra" $python (@("-I", "-B", "-X", "utf8", (Join-Path $Repo "compat\hermes\probe_reminder_recovery.py"), $tree) + $extra)
    }
    Remove-Item -LiteralPath $test -Recurse -Force
    Write-State @{ stage = "prepared"; preparedAt = (Get-Date -Format o); commit = $ToCommit }
    Say ""
    Say "PREPARED. Hermes $ToVersion passed its tests on this PC. Nothing live was changed."
}

function Restore-Original([string]$Original, [string]$Aside) {
    if (!(Test-Path -LiteralPath $Original)) { throw "The original Hermes folder is missing: $Original" }
    if (Test-Path -LiteralPath $HermesHome) { [IO.Directory]::Move($HermesHome, $Aside) }
    [IO.Directory]::Move($Original, $HermesHome)
}

function Invoke-Apply {
    $state = Read-State
    if (!$state -or $state.stage -ne "prepared" -or $state.commit -ne $ToCommit -or (Get-Commit $Source) -ne $ToCommit) {
        throw "Run -Prepare first"
    }
    $problems = @(Test-Ready)
    if ($problems) { throw ($problems -join "; ") }
    $blockers = @(Get-Blockers)
    if ($blockers) {
        throw ("Still in use: " + ($blockers -join ", ") + ". Restart the PC, do not start Orion, and run -Apply again")
    }

    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $backups = Join-Path $OrionRoot "backups"
    New-Item -ItemType Directory -Force -Path $backups | Out-Null
    $original = Join-Path $backups "hermes-1.0.4-$stamp"
    $aside = Join-Path $backups "hermes-$ToVersion-failed-$stamp"
    $tasks = Get-TaskDefinitions
    $hudBefore = Join-Path $backups "reminder_adapter-$stamp.py"
    $adapter = Join-Path $OrionRoot "hud\reminder_adapter.py"
    if (!(Test-Path -LiteralPath $adapter)) { throw "Orion's HUD is not installed" }

    # Written first, so -Undo works even after a power cut from here on.
    Write-State @{ stage = "applying"; original = $original; startedAt = (Get-Date -Format o); tasks = $tasks }
    Say "Setting the original Hermes folder aside..."
    try { [IO.Directory]::Move($HermesHome, $original) }
    catch {
        Write-State @{ stage = "prepared"; preparedAt = $state.preparedAt; commit = $ToCommit }
        throw "Windows would not rename the Hermes folder, so nothing was changed. Something still has it open: $($_.Exception.Message)"
    }
    try {
        Say "Copying your settings, chats and reminders..."
        Copy-Tree "Copy the Hermes home" $original $HermesHome $Rebuilt
        $a = Get-Size $original $Rebuilt
        $b = Get-Size $HermesHome $Rebuilt
        if ($a.Files -ne $b.Files -or $a.Bytes -ne $b.Bytes) { throw "The copy is incomplete ($($b.Files) of $($a.Files) files)" }
        $tree = Join-Path $HermesHome "hermes-agent"
        Copy-Tree "Copy Hermes $ToVersion" $Source $tree

        Say "Installing Hermes $ToVersion. This takes several minutes:"
        foreach ($stage in "venv", "python-deps", "products") { Install-Stage $stage $tree $HermesHome }
        Say "  discord..."
        Invoke-Tool "Discord support" (Join-Path $HermesHome "bin\hermes.exe") @("pm", "install", "--extra", "discord")

        Say "Checking the result..."
        $python = Get-EnvironmentPython $HermesHome
        $validate = "import sys;sys.path.insert(0,sys.argv[1]);import reminder_adapter as r;from pathlib import Path;" +
            "assert r.validate_hermes_compatibility(Path(sys.argv[2]))[1]=='$ToVersion'"
        Invoke-Tool "Orion's version check" $python @("-I", "-X", "utf8", "-c", $validate, (Join-Path $Repo "hud"), $tree)
        Invoke-Tool "Discord check" $python @("-I", "-c", "import discord, nacl")
        Invoke-Tool "Settings check" $python @("-I", "-X", "utf8", (Join-Path $PSScriptRoot "check_settings_kept.py"), $original, $HermesHome)
        $after = Get-TaskDefinitions
        foreach ($name in $TaskNames) {
            if ($after[$name] -ne $tasks[$name]) { throw "The installer changed the $name scheduled task" }
        }
        # The HUD must accept both versions. The new file still accepts 1.0.4.
        Copy-Item -LiteralPath $adapter -Destination $hudBefore
        Copy-Item -LiteralPath (Join-Path $Repo "hud\reminder_adapter.py") -Destination $adapter -Force
    }
    catch {
        $why = $_.Exception.Message
        Say "FAILED: $why"
        Say "Putting the original back..."
        try { Restore-Original $original $aside }
        catch {
            throw ("The upgrade failed, and the original could not be put back yet: $($_.Exception.Message) " +
                "It is safe in $original. Restart the PC, do not start Orion, and run this script with -Undo")
        }
        Write-State @{ stage = "prepared"; preparedAt = $state.preparedAt; commit = $ToCommit; lastFailure = $why }
        throw "The upgrade did not go through. Your original Hermes 1.0.4 is back in place. The failed copy is in $aside"
    }
    Write-State @{ stage = "applied"; original = $original; appliedAt = (Get-Date -Format o); tasks = $tasks }
    Say ""
    Say "APPLIED. Hermes $ToVersion is installed. The original is kept in $original"
    Say "Next: Start Orion, then run this script with -Verify."
}

function Invoke-Verify {
    $problems = @()
    $commit = Get-Commit (Join-Path $HermesHome "hermes-agent")
    if ($commit -ne $ToCommit) { $problems += "the installed Hermes is not $ToVersion" }
    foreach ($name in $TaskNames) {
        $task = Get-ScheduledTask -TaskPath "\" -TaskName $name -ErrorAction SilentlyContinue
        if (!$task -or @($task.Triggers | Where-Object { $_ -and $_.Enabled }).Count) { $problems += "scheduled task $name is missing or starts at sign-in" }
    }
    try {
        $health = Invoke-RestMethod -Uri "http://127.0.0.1:8642/health" -TimeoutSec 10
        Say "Running Hermes: $($health.version)"
        if ($health.version -ne $ToVersion) { $problems += "the running Hermes is $($health.version)" }
    }
    catch { $problems += "Hermes is not answering. Is Orion started?" }
    try { $null = Invoke-RestMethod -Uri "http://127.0.0.1:8642/p/companion/health" -TimeoutSec 10; Say "Companion profile: answering" }
    catch { $problems += "the companion profile is not answering" }
    if ($problems) { throw ($problems -join "; ") }
    Say "VERIFIED. Now try a chat, a note, a reminder and Discord."
}

function Invoke-Undo {
    $state = Read-State
    if (!$state -or $state.stage -notin "applied", "applying") { throw "There is no upgrade to undo" }
    if (!(Test-Path -LiteralPath $state.original)) {
        # A power cut can land between recording the plan and the rename.
        if ((Get-Commit (Join-Path $HermesHome "hermes-agent")) -eq $FromCommit) {
            Write-State @{ stage = "undone"; undoneAt = (Get-Date -Format o) }
            Say "UNDONE. Hermes 1.0.4 was never moved."
            return
        }
        throw "The original Hermes folder is missing: $($state.original)"
    }
    $blockers = @(Get-Blockers)
    if ($blockers) { throw ("Still in use: " + ($blockers -join ", ") + ". Stop Orion or restart the PC first") }
    $aside = Join-Path $OrionRoot ("backups\hermes-$ToVersion-undone-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
    Restore-Original $state.original $aside
    Write-State @{ stage = "undone"; undoneAt = (Get-Date -Format o); aside = $aside }
    Say "UNDONE. Hermes 1.0.4 is back exactly as it was before the upgrade."
    Say "Chats and reminders made since then are only in $aside"
}

try {
    if ([Environment]::Is64BitProcess -eq $false) { throw "Use 64-bit PowerShell" }
    switch ($PSCmdlet.ParameterSetName) {
        "Prepare" { New-Item -ItemType Directory -Force -Path $Work | Out-Null; Invoke-Prepare }
        "Apply" { New-Item -ItemType Directory -Force -Path $Work | Out-Null; Invoke-Apply }
        "Verify" { Invoke-Verify }
        "Undo" { Invoke-Undo }
        default {
            $problems = @(Test-Ready)
            $blockers = @(Get-Blockers)
            if ($blockers) { Say "In use now (fine for -Prepare, must be closed for -Apply): $($blockers -join ', ')" }
            if ($problems) { throw ($problems -join "; ") }
            Say "READY for -Prepare. Nothing was changed."
        }
    }
    exit 0
}
catch {
    Say ""
    Say "STOPPED: $($_.Exception.Message)"
    exit 1
}
