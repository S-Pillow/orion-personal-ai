Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

# Operator-only iai helpers. Dot-source Hud-Operator.ps1 first: iai Brain
# ownership reuses its process identity checks.
#
# iai keeps its own lifecycle. Start Orion may wake it once, on an explicit
# owner launch, and never stops it. Problems here are reported, not fatal:
# Orion still opens without memory or without iai Brain.

$script:IaiScriptsRoot = Join-Path $env:LOCALAPPDATA "hermes\profiles\companion\iai\venv\Scripts"
$script:IaiStoreRoot = Join-Path $env:USERPROFILE ".iai-mcp"
$script:IaiTaskName = "iai-mcp-daemon"
$script:IaiHiddenLauncher = Join-Path $PSScriptRoot "iai-hidden.vbs"
$script:IaiScriptHost = Join-Path $env:SystemRoot "System32\wscript.exe"
$script:OrionBrainPort = 4477
$script:OrionNotesImport = Join-Path (Split-Path -Parent $PSScriptRoot) "dc02\orion_vault_start_import.py"
$script:OrionBrainCommand = "-m iai_mcp.iai_cli brain"

function Get-OrionIaiStatusText {
    # iai's own CLI performs the authenticated status request.
    $ErrorActionPreference = "Continue"
    return (@(& (Join-Path $script:IaiScriptsRoot "iai.exe") status 2>$null) -join "`n")
}

function Test-OrionIaiReady {
    foreach ($name in @(".daemon.port", ".daemon.token")) {
        if (-not (Test-Path -LiteralPath (Join-Path $script:IaiStoreRoot $name))) {
            return $false
        }
    }
    return [bool]((Get-OrionIaiStatusText) -match '(?m)^\s*daemon\s+UP\s*$')
}

function Get-OrionIaiWindowMode {
    # "visible" is iai's own action, "hidden" is Orion's launcher around it.
    param([Parameter(Mandatory=$true)]$Action)

    $execute = ([string]$Action.Execute).Trim('"')
    $arguments = [string]$Action.Arguments
    if ($execute -eq (Join-Path $script:IaiStoreRoot "daemon-start.cmd") -and !$arguments) { return "visible" }
    if ($execute -eq $script:IaiScriptHost -and
        $arguments -eq "//B //Nologo `"$($script:IaiHiddenLauncher)`"") { return "hidden" }
    return "unknown"
}

function Get-OrionIaiTask {
    $tasks = @(Get-ScheduledTask -TaskPath "\" -TaskName $script:IaiTaskName -ErrorAction Stop)
    if ($tasks.Count -ne 1 -or !$tasks[0].Settings.Enabled -or !$tasks[0].Settings.AllowDemandStart -or
        @($tasks[0].Actions).Count -ne 1 -or
        (Get-OrionIaiWindowMode -Action $tasks[0].Actions[0]) -eq "unknown") {
        throw "the $($script:IaiTaskName) task is not the expected iai task"
    }
    return $tasks[0]
}

function Set-OrionIaiWindow {
    # Changes only what the task runs. Triggers, settings, account and working
    # directory stay as they are.
    param([Parameter(Mandatory=$true)][bool]$Hidden)

    $wanted = if ($Hidden) { "hidden" } else { "visible" }
    $task = Get-OrionIaiTask
    $original = $task.Actions[0]
    if ((Get-OrionIaiWindowMode -Action $original) -eq $wanted) {
        Write-Host "iai window: already $wanted"
        return
    }

    $new = @{}
    if ($original.WorkingDirectory) { $new.WorkingDirectory = [string]$original.WorkingDirectory }
    if ($Hidden) {
        # A PC without VBScript would otherwise leave iai unable to start.
        $check = $null
        if ((Test-Path -LiteralPath $script:IaiHiddenLauncher) -and (Test-Path -LiteralPath $script:IaiScriptHost)) {
            $check = Start-Process -FilePath $script:IaiScriptHost -Wait -PassThru `
                -ArgumentList "//B //Nologo `"$($script:IaiHiddenLauncher)`" /check"
        }
        if ($null -eq $check -or $check.ExitCode -ne 17) {
            throw "the hidden launcher does not run on this PC"
        }
        $new.Execute = $script:IaiScriptHost
        $new.Argument = "//B //Nologo `"$($script:IaiHiddenLauncher)`""
    }
    else {
        $new.Execute = Join-Path $script:IaiStoreRoot "daemon-start.cmd"
    }

    $change = @{ TaskPath = "\"; TaskName = $script:IaiTaskName; ErrorAction = "Stop" }
    $null = Set-ScheduledTask @change -Action (New-ScheduledTaskAction @new)
    if ((Get-OrionIaiWindowMode -Action (Get-ScheduledTask @change).Actions[0]) -ne $wanted) {
        $null = Set-ScheduledTask @change -Action $original
        throw "Windows did not keep the change, so the original was put back"
    }
    Write-Host "iai window: $wanted from the next time iai starts"
}

function Request-OrionIaiWake {
    # Signal first, then start. iai exits again if it starts while parked
    # without a signal. The start itself goes through iai's own command.
    $signalPath = Join-Path $script:IaiStoreRoot "wake.signal"
    $tmpPath = "$signalPath.orion-$PID.tmp"
    $json = @{
        requested_at = [datetime]::UtcNow.ToString("o")
        source = "start-orion"
    } | ConvertTo-Json -Compress
    [IO.File]::WriteAllText($tmpPath, $json, [Text.UTF8Encoding]::new($false))
    Move-Item -LiteralPath $tmpPath -Destination $signalPath -Force

    $ErrorActionPreference = "Continue"
    $null = & (Join-Path $script:IaiScriptsRoot "iai-mcp.exe") daemon start 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "iai refused to start (exit code $LASTEXITCODE)"
    }
}

function Start-OrionIai {
    # Returns $true only after iai answers its own authenticated status check.
    param([int]$TimeoutSeconds = 60)

    try {
        if (Test-OrionIaiReady) {
            Write-Host "iai memory: already awake"
            return $true
        }

        $requested = $false
        $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
        Write-Host "iai memory: waking"
        do {
            # A running task is booting or busy. Leave it alone and wait.
            if (!$requested -and (Get-OrionIaiTask).State -ne "Running") {
                Request-OrionIaiWake
                $requested = $true
            }
            Start-Sleep -Seconds 1
            if (Test-OrionIaiReady) {
                Write-Host "iai memory: ready"
                return $true
            }
        } while ((Get-Date) -lt $deadline)
        throw "iai did not answer within $TimeoutSeconds seconds"
    }
    catch {
        Write-Host "iai memory: NOT READY - $($_.Exception.Message)"
        return $false
    }
}

function Invoke-OrionNotesImport {
    # Runs before Start wakes iai: the import needs the memory store to itself.
    # iai's own stop is a forced kill on Windows, so a running iai is never
    # stopped for this. Returns $true when nothing needs the owner's attention.
    param(
        [Parameter(Mandatory=$true)][string]$LogRoot,
        [Parameter(Mandatory=$true)][bool]$CompanionRunning,
        [string]$PythonPath = (Join-Path $script:IaiScriptsRoot "python.exe")
    )

    try {
        if ($CompanionRunning) {
            Write-Host "Notes import: skipped, Orion is already running"
            return $true
        }
        if ((Get-OrionIaiTask).State -eq "Running" -or (Test-OrionIaiReady)) {
            Write-Host "Notes import: skipped, iai is awake. New notes are imported at the next start with iai asleep."
            return $true
        }

        Write-Host "Notes import: checking for new and changed notes. If there are any, this can take a few minutes; keep this window open."
        $logPath = Join-Path $LogRoot ("notes-import-{0}.log" -f (Get-Date -Format "yyyyMMdd-HHmmss"))
        $ErrorActionPreference = "Continue"
        $lines = @(& $PythonPath $script:OrionNotesImport 2>$logPath)
        $ErrorActionPreference = "Stop"
        if ($lines.Count -eq 0) { throw "the importer gave no answer. Log: $logPath" }
        $result = [string]$lines[-1] | ConvertFrom-Json
        Add-Content -LiteralPath $logPath -Value ([string]$lines[-1])

        $counts = "$($result.new) new, $($result.changed) edited, $($result.removed) removed"
        switch ([string]$result.status) {
            "current" { Write-Host "Notes import: already up to date"; return $true }
            "imported" { Write-Host "Notes import: done in $($result.seconds) seconds ($counts)"; return $true }
            "busy" { Write-Host "Notes import: iai's memory is in use. It will be tried again at the next start."; return $true }
            "review" {
                Write-Host "Notes import: NOT DONE. That is more change than usual ($counts), so nothing was imported."
                Write-Host "If those numbers are right, run Stop Orion, wait until iai is asleep, then run:"
                Write-Host "  & '$PythonPath' '$($script:OrionNotesImport)' --allow-large"
                return $false
            }
            default { throw "$($result.error). Log: $logPath" }
        }
    }
    catch {
        Write-Host "Notes import: FAILED - $($_.Exception.Message)"
        return $false
    }
}

function Test-OrionBrainEndpoint {
    param([int]$TimeoutSeconds = 2)

    $response = $null
    $reader = $null
    try {
        $request = [System.Net.HttpWebRequest]::Create("http://127.0.0.1:$($script:OrionBrainPort)/")
        $request.Method = "GET"
        $request.Proxy = $null
        $request.KeepAlive = $false
        $request.AllowAutoRedirect = $false
        $request.Timeout = $TimeoutSeconds * 1000
        $request.ReadWriteTimeout = $TimeoutSeconds * 1000
        $response = [System.Net.HttpWebResponse]$request.GetResponse()
        if ([int]$response.StatusCode -ne 200) { return $false }
        $reader = New-Object System.IO.StreamReader($response.GetResponseStream())
        # The title separator is not ASCII, so match around it.
        return [bool]($reader.ReadToEnd() -match '<title>IAI [^<]{1,4} cybernetic brain</title>')
    }
    catch {
        return $false
    }
    finally {
        if ($null -ne $reader) { try { $reader.Dispose() } catch {} }
        if ($null -ne $response) { try { $response.Close() } catch {} }
    }
}

function Get-OrionBrainListenerPid {
    $listeners = @(Get-NetTCPConnection -LocalPort $script:OrionBrainPort -State Listen -ErrorAction SilentlyContinue)
    if ($listeners.Count -gt 0) { return [int]$listeners[0].OwningProcess }
    return $null
}

function Test-OrionBrainOwned {
    param($SessionState = $null)
    return ($null -ne $SessionState -and
        $SessionState.PSObject.Properties.Name -contains "brainStartedByOrion" -and
        $SessionState.brainStartedByOrion -eq $true)
}

function ConvertTo-OrionBrainIdentity {
    # Shape the recorded Brain process for the shared Hud-Operator checks:
    # PID, name, executable, creation time and command must all still match.
    param([Parameter(Mandatory=$true)]$SessionState)
    return [PSCustomObject]@{
        hudStartedByOrion = $true
        hudPid = $SessionState.brainPid
        hudProcessName = $SessionState.brainProcessName
        hudExecutablePath = $SessionState.brainExecutablePath
        hudCreationDate = $SessionState.brainCreationDate
        hudBridgePath = $script:OrionBrainCommand
    }
}

function Start-OrionBrain {
    # Returns session-state fields. Ownership is claimed only for a process
    # this launcher started or already recorded.
    param(
        [Parameter(Mandatory=$true)][string]$LogRoot,
        $PriorState = $null,
        [int]$TimeoutSeconds = 20,
        [string]$PythonPath = (Join-Path $script:IaiScriptsRoot "python.exe")
    )

    $result = [ordered]@{
        brainStartedByOrion = $false
        brainPid = $null
        brainProcessName = $null
        brainExecutablePath = $null
        brainCreationDate = $null
    }

    if (Test-OrionBrainEndpoint) {
        if ((Test-OrionBrainOwned -SessionState $PriorState) -and
            $null -ne (Get-OrionHudMatchingProcess -SessionState (ConvertTo-OrionBrainIdentity -SessionState $PriorState))) {
            foreach ($name in @($result.Keys)) { $result[$name] = $PriorState.$name }
            Write-Host "iai Brain: already available (Orion-owned PID $($result.brainPid))"
        }
        else {
            Write-Host "iai Brain: already available (pre-existing; ownership not claimed)"
        }
        return $result
    }

    $listenerPid = Get-OrionBrainListenerPid
    if ($null -ne $listenerPid) {
        throw "port $($script:OrionBrainPort) is used by PID $listenerPid, which is not a responding iai Brain"
    }
    if (-not (Test-Path -LiteralPath $PythonPath)) {
        throw "the iai runtime was not found: $PythonPath"
    }

    $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
    $stderrPath = Join-Path $LogRoot "iai-brain-$stamp.stderr.log"
    Write-Host "iai Brain: starting"
    $process = Start-Process `
        -FilePath $PythonPath `
        -ArgumentList "$($script:OrionBrainCommand) --no-open --port $($script:OrionBrainPort)" `
        -WorkingDirectory (Split-Path -Parent $PythonPath) `
        -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $LogRoot "iai-brain-$stamp.stdout.log") `
        -RedirectStandardError $stderrPath `
        -PassThru

    $serverPid = $null
    try {
        $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
        while (-not (Test-OrionBrainEndpoint)) {
            $process.Refresh()
            if ($process.HasExited) { throw "iai Brain exited during startup. Log: $stderrPath" }
            if ((Get-Date) -ge $deadline) { throw "iai Brain was not ready within $TimeoutSeconds seconds. Log: $stderrPath" }
            Start-Sleep -Milliseconds 250
        }

        # A Windows venv python.exe starts the real interpreter as a child, so
        # record the process that serves the port, not the one just launched.
        $listenerPid = Get-OrionBrainListenerPid
        $server = Get-CimInstance Win32_Process -Filter "ProcessId = $([int]$listenerPid)" -ErrorAction Stop
        if ($null -eq $server -or
            ($server.ProcessId -ne $process.Id -and $server.ParentProcessId -ne $process.Id) -or
            [string]::IsNullOrWhiteSpace([string]$server.ExecutablePath) -or
            ([string]$server.CommandLine).IndexOf($script:OrionBrainCommand, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
            throw "the process serving iai Brain could not be verified as the one Orion started"
        }
        $serverPid = [int]$server.ProcessId

        $result.brainStartedByOrion = $true
        $result.brainPid = $serverPid
        $result.brainProcessName = [string]$server.Name
        $result.brainExecutablePath = [string]$server.ExecutablePath
        $result.brainCreationDate = ([datetime]$server.CreationDate).ToString("o")
        Write-Host "iai Brain: ready (PID $serverPid)"
        return $result
    }
    catch {
        # Ending the launched process also ends its venv child.
        if (-not $process.HasExited) {
            try { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue } catch {}
        }
        throw
    }
}

function Stop-OrionOwnedBrain {
    param($SessionState = $null)

    if (-not (Test-OrionBrainOwned -SessionState $SessionState)) {
        Write-Host "iai Brain: not started by this Orion session; leaving it alone"
        return
    }

    $handle = Get-OrionHudVerifiedProcessHandle -SessionState (ConvertTo-OrionBrainIdentity -SessionState $SessionState)
    if ($null -eq $handle) {
        Write-Host "iai Brain: recorded process is gone or no longer matches; leaving other processes alone"
        return
    }
    try {
        $handle.Kill()
        if (-not $handle.WaitForExit(5000)) {
            throw "Orion-owned iai Brain PID $($SessionState.brainPid) did not exit within 5 seconds."
        }
    }
    finally {
        $handle.Dispose()
    }
    Write-Host "iai Brain: stopped"
}
