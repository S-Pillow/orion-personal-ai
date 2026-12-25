[CmdletBinding()]
param(
    [int]$HermesHealthTimeoutSeconds = 90,
    [int]$OllamaHealthTimeoutSeconds = 60,
    [int]$HudHealthTimeoutSeconds = 15,
    [int]$IaiWakeTimeoutSeconds = 60,
    [switch]$NoBrowser,
    [switch]$PauseOnFailure
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Wait-OrionFailureAcknowledgement {
    # Shortcut launches close the console on exit; keep a failure readable.
    if (!$PauseOnFailure) { return }
    try {
        Write-Host ""
        [void](Read-Host "Press Enter to close this window")
    } catch {}
}

$stateRoot = Join-Path $env:LOCALAPPDATA "Orion\operator"
$statePath = Join-Path $stateRoot "launcher-session.json"
$logRoot = Join-Path $stateRoot "logs"
$orionRoot = Split-Path -Parent $PSScriptRoot
$hudRoot = Join-Path $orionRoot "hud"
$hudHelperPath = Join-Path $PSScriptRoot "Hud-Operator.ps1"
$iaiHelperPath = Join-Path $PSScriptRoot "Iai-Operator.ps1"
$utf8NoBom = [Text.UTF8Encoding]::new($false)
$ollamaLaunchLibrary = "rocm_v7_1"

New-Item -ItemType Directory -Path $stateRoot -Force | Out-Null
New-Item -ItemType Directory -Path $logRoot -Force | Out-Null

function Test-DirectHttpEndpoint {
    param(
        [Parameter(Mandatory=$true)][string]$Uri,
        [int]$TimeoutSeconds = 2
    )

    $response = $null
    try {
        $request = [System.Net.HttpWebRequest]::Create($Uri)
        $request.Method = "GET"
        $request.Proxy = $null
        $request.KeepAlive = $false
        $request.AllowAutoRedirect = $false
        $timeoutMs = [Math]::Max(1, $TimeoutSeconds * 1000)
        $request.Timeout = $timeoutMs
        $request.ReadWriteTimeout = $timeoutMs
        $response = [System.Net.HttpWebResponse]$request.GetResponse()
        $statusCode = [int]$response.StatusCode
        return ($statusCode -ge 200 -and $statusCode -lt 300)
    }
    catch {
        return $false
    }
    finally {
        if ($null -ne $response) {
            try { $response.Close() } catch {}
        }
    }
}

function Wait-DirectHttpEndpoint {
    param(
        [Parameter(Mandatory=$true)][string]$Uri,
        [Parameter(Mandatory=$true)][bool]$ExpectedUp,
        [int]$TimeoutSeconds = 30
    )

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    do {
        $isUp = Test-DirectHttpEndpoint -Uri $Uri
        if ($isUp -eq $ExpectedUp) {
            return $true
        }
        Start-Sleep -Milliseconds 500
    } while ((Get-Date) -lt $deadline)

    return $false
}

function Get-ListenerOwnerPid {
    param([Parameter(Mandatory=$true)][int]$Port)

    try {
        $listeners = @(
            Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
        )
        if ($listeners.Count -gt 0) {
            return [int]$listeners[0].OwningProcess
        }
    }
    catch {}

    return $null
}

function Read-OrionSessionState {
    if (-not (Test-Path $statePath)) {
        return $null
    }

    try {
        return (Get-Content $statePath -Raw | ConvertFrom-Json)
    }
    catch {
        return $null
    }
}

function Write-OrionSessionState {
    param([Parameter(Mandatory=$true)]$State)

    $tmpPath = "$statePath.tmp"
    $json = $State | ConvertTo-Json -Depth 8
    [IO.File]::WriteAllText($tmpPath, $json, $utf8NoBom)
    Move-Item -LiteralPath $tmpPath -Destination $statePath -Force
}

$hermesHealthUri = "http://127.0.0.1:8642/p/companion/health"
$ollamaHealthUri = "http://127.0.0.1:11434/api/tags"
$ollamaStartedByOrion = $false
$runtimeRecorded = $false
$ollamaPid = $null
$ollamaLibraryUsed = $null
$ollamaStdoutPath = $null
$ollamaStderrPath = $null

try {
    Write-Host "=== START ORION ==="

    if (-not (Test-Path -LiteralPath $hudHelperPath)) {
        throw "Installed Orion HUD operator helper is missing: $hudHelperPath"
    }
    . $hudHelperPath
    if (-not (Test-Path -LiteralPath $iaiHelperPath)) {
        throw "Installed Orion iai operator helper is missing: $iaiHelperPath"
    }
    . $iaiHelperPath

    $priorState = Read-OrionSessionState
    if ($null -ne $priorState -and
        $priorState.PSObject.Properties.Name -contains "ollamaDescendants" -and
        $null -ne $priorState.ollamaDescendants -and
        @($priorState.ollamaDescendants).Count -gt 0) {
        throw "Pending Orion-owned Ollama descendant cleanup exists. Run Stop Orion again before Start Orion."
    }

    $priorHudOwned = $false
    if ($null -ne $priorState -and
        $priorState.PSObject.Properties.Name -contains "hudStartedByOrion" -and
        $priorState.hudStartedByOrion -eq $true) {

        foreach ($requiredHudField in @(
            "hudPid",
            "hudProcessName",
            "hudExecutablePath",
            "hudCreationDate",
            "hudBridgePath"
        )) {
            if (-not ($priorState.PSObject.Properties.Name -contains $requiredHudField) -or
                $null -eq $priorState.$requiredHudField -or
                [string]::IsNullOrWhiteSpace([string]$priorState.$requiredHudField)) {
                throw "Persisted Orion-owned HUD state is incomplete. Run Stop Orion before retrying Start Orion."
            }
        }
        $priorHudOwned = $true
    }

    if ($null -ne $priorState -and
        $priorState.PSObject.Properties.Name -contains "ollamaStartedByOrion" -and
        $priorState.ollamaStartedByOrion -eq $true -and
        $priorState.PSObject.Properties.Name -contains "ollamaPid" -and
        $null -ne $priorState.ollamaPid) {

        $priorOllama = Get-Process -Id ([int]$priorState.ollamaPid) -ErrorAction SilentlyContinue
        if ($null -ne $priorOllama -and $priorOllama.ProcessName -match '^(?i)ollama$') {
            $ollamaStartedByOrion = $true
            $ollamaPid = [int]$priorState.ollamaPid
            if ($priorState.PSObject.Properties.Name -contains "ollamaLibrary" -and
                $null -ne $priorState.ollamaLibrary) {
                $ollamaLibraryUsed = [string]$priorState.ollamaLibrary
            }
        }
    }

    if (Test-DirectHttpEndpoint -Uri $ollamaHealthUri) {
        Write-Host "Ollama: already available"
    }
    else {
        $ollamaCommand = Get-Command "ollama.exe" -CommandType Application -ErrorAction SilentlyContinue
        if ($null -eq $ollamaCommand) {
            $ollamaCommand = Get-Command "ollama" -CommandType Application -ErrorAction SilentlyContinue
        }
        if ($null -eq $ollamaCommand) {
            throw "Ollama is not running and the ollama executable was not found on PATH."
        }

        $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
        $ollamaStdoutPath = Join-Path $logRoot "ollama-$stamp.stdout.log"
        $ollamaStderrPath = Join-Path $logRoot "ollama-$stamp.stderr.log"

        Write-Host "Ollama: starting"
        Write-Host "Ollama backend: $ollamaLaunchLibrary"

        $previousOllamaLibrary = $env:OLLAMA_LLM_LIBRARY
        try {
            $env:OLLAMA_LLM_LIBRARY = $ollamaLaunchLibrary
            $ollamaProcess = Start-Process `
                -FilePath $ollamaCommand.Source `
                -ArgumentList @("serve") `
                -WindowStyle Hidden `
                -RedirectStandardOutput $ollamaStdoutPath `
                -RedirectStandardError $ollamaStderrPath `
                -PassThru
        }
        finally {
            $env:OLLAMA_LLM_LIBRARY = $previousOllamaLibrary
        }

        $ollamaPid = $ollamaProcess.Id
        $ollamaStartedByOrion = $true
        $ollamaLibraryUsed = $ollamaLaunchLibrary

        if (-not (Wait-DirectHttpEndpoint -Uri $ollamaHealthUri -ExpectedUp $true -TimeoutSeconds $OllamaHealthTimeoutSeconds)) {
            $ollamaProcess.Refresh()
            $listenerOwnerPid = Get-ListenerOwnerPid -Port 11434

            if ($ollamaProcess.HasExited) {
                throw "Ollama exited before becoming healthy (exit code $($ollamaProcess.ExitCode)). Backend: $ollamaLibraryUsed. Logs: $ollamaStdoutPath ; $ollamaStderrPath"
            }

            if ($null -ne $listenerOwnerPid) {
                throw "Ollama bound port 11434 but direct health checks failed. Listener PID: $listenerOwnerPid. Backend: $ollamaLibraryUsed. Logs: $ollamaStdoutPath ; $ollamaStderrPath"
            }

            throw "Ollama did not bind port 11434 or become healthy within $OllamaHealthTimeoutSeconds seconds. Backend: $ollamaLibraryUsed. Logs: $ollamaStdoutPath ; $ollamaStderrPath"
        }

        Write-Host "Ollama: ready ($ollamaLibraryUsed)"
    }

    # Import new notes first, while iai is asleep and nothing uses its memory.
    $notesOk = Invoke-OrionNotesImport -LogRoot $logRoot `
        -CompanionRunning (Test-DirectHttpEndpoint -Uri $hermesHealthUri)

    # Wake iai before Hermes so the first conversation already has memory.
    $iaiReady = Start-OrionIai -TimeoutSeconds $IaiWakeTimeoutSeconds

    $hermesCommand = Get-Command "hermes" -CommandType Application -ErrorAction SilentlyContinue
    if ($null -eq $hermesCommand) {
        throw "Hermes executable was not found on PATH."
    }

    $task = Get-OrionGatewayTask
    $ownedGateway = $null
    $requestedAt = $null
    if (!(Test-DirectHttpEndpoint -Uri $script:HermesHostUri)) {
        if ($task.State -eq "Ready" -and !(Get-ListenerOwnerPid -Port 8642)) {
            $requestedAt = [datetime]::UtcNow
            Start-ScheduledTask -InputObject $task -ErrorAction Stop
        }
        if (!(Wait-DirectHttpEndpoint -Uri $script:HermesHostUri -ExpectedUp $true -TimeoutSeconds $HermesHealthTimeoutSeconds)) {
            throw "The shared Hermes host did not become ready."
        }
    }
    $identity = Get-OrionGatewayIdentity
    if (($requestedAt -and (Get-OrionGatewayTask).State -eq "Running" -and
        [long]($identity.Split('/')[1]) -ge $requestedAt.Ticks) -or
        ($priorState -and $priorState.PSObject.Properties.Name -contains 'ownedGateway' -and
        $priorState.ownedGateway -eq $identity)) {
        $ownedGateway = $identity
    }
    # Preserve ownership even if the profile fails to unpark or the HUD fails.
    $state = [ordered]@{
        schemaVersion = 2
        startedAt = (Get-Date).ToString("o")
        ollamaStartedByOrion = $ollamaStartedByOrion
        ollamaPid = $ollamaPid
        ollamaLibrary = $ollamaLibraryUsed
        ollamaDescendants = @()
        hermesHealthUri = $hermesHealthUri
        ownedGateway = $ownedGateway
        hudStartedByOrion = $false
        hudPid = $null
        hudProcessName = $null
        hudExecutablePath = $null
        hudCreationDate = $null
        hudBridgePath = $null
        hudUrl = $script:OrionHudUrl
        brainStartedByOrion = $false
        brainPid = $null
        brainProcessName = $null
        brainExecutablePath = $null
        brainCreationDate = $null
    }
    if (Test-OrionBrainOwned -SessionState $priorState) {
        foreach ($name in @($state.Keys | Where-Object { $_ -like "brain*" })) {
            $state[$name] = $priorState.$name
        }
    }

    if ($priorHudOwned) {
        $state["hudStartedByOrion"] = $true
        $state["hudPid"] = [int]$priorState.hudPid
        $state["hudProcessName"] = [string]$priorState.hudProcessName
        $state["hudExecutablePath"] = [string]$priorState.hudExecutablePath
        $state["hudCreationDate"] = ([datetime]$priorState.hudCreationDate).ToString("o")
        $state["hudBridgePath"] = [string]$priorState.hudBridgePath
    }
    Write-OrionSessionState -State $state
    $runtimeRecorded = $true
    if (Test-Path -LiteralPath $script:CompanionParked) {
        if ((Get-OrionGatewayIdentity) -ne $identity) { throw "Host changed before unpark." }
        & $hermesCommand.Source -p companion gateway start
        if ($LASTEXITCODE -ne 0) { throw "Hermes could not unpark COMPANION." }
    }
    if (!(Wait-DirectHttpEndpoint -Uri $hermesHealthUri -ExpectedUp $true -TimeoutSeconds $HermesHealthTimeoutSeconds) -or
        (Get-OrionGatewayIdentity) -ne $identity -or (Test-Path -LiteralPath $script:CompanionParked)) {
        throw "COMPANION did not become ready on the verified host."
    }
    $null = Get-OrionGatewayTask
    Write-Host "Hermes COMPANION: ready"

    $hud = $null
    $hudOwnershipPersisted = $false
    try {
        $hud = Start-OrionHudBridge `
            -HudRoot $hudRoot `
            -LogRoot $logRoot `
            -PriorState $priorState `
            -TimeoutSeconds $HudHealthTimeoutSeconds

        $state["hudStartedByOrion"] = [bool]$hud.StartedByOrion
        $state["hudPid"] = $hud.ProcessId
        $state["hudProcessName"] = $hud.ProcessName
        $state["hudExecutablePath"] = $hud.ExecutablePath
        $state["hudCreationDate"] = if ($null -eq $hud.CreationDate) {
            $null
        }
        else {
            ([datetime]$hud.CreationDate).ToString("o")
        }
        $state["hudBridgePath"] = [string]$hud.BridgePath
        $state["hudUrl"] = [string]$hud.Url
        Write-OrionSessionState -State $state
        $hudOwnershipPersisted = $true

        if (!$NoBrowser) { Open-OrionHud -Uri ([string]$hud.Url) }
    }
    catch {
        $hudFailureMessage = $_.Exception.Message
        $hudRollbackFailure = $null

        if ($null -ne $hud -and $hud.StartedByOrion -eq $true) {
            $hudCleanupState = [PSCustomObject]@{
                hudStartedByOrion = $true
                hudPid = $hud.ProcessId
                hudProcessName = $hud.ProcessName
                hudExecutablePath = $hud.ExecutablePath
                hudCreationDate = if ($null -eq $hud.CreationDate) {
                    $null
                }
                else {
                    ([datetime]$hud.CreationDate).ToString("o")
                }
                hudBridgePath = $hud.BridgePath
            }

            try {
                Stop-OrionOwnedHudBridge -SessionState $hudCleanupState
            }
            catch {
                $hudRollbackFailure = $_.Exception.Message
            }
        }

        Write-Host ""
        Write-Host "START ORION FAILED"
        Write-Host "Ollama and Hermes are healthy, but the accepted HUD could not be started/opened."
        Write-Host $hudFailureMessage

        if ($null -ne $hudRollbackFailure) {
            Write-Host "HUD rollback also failed: $hudRollbackFailure"
            if (-not $hudOwnershipPersisted) {
                Write-Host "HUD ownership could not be persisted before rollback failed. Do not rerun Start Orion until the HUD process on port 8765 is reconciled."
            }
            else {
                Write-Host "Persisted HUD ownership remains available for a Stop Orion retry."
            }
        }
        elseif ($null -ne $hud -and $hud.StartedByOrion -eq $true) {
            Write-Host "Newly started Orion HUD bridge was identity-verified and rolled back."
        }

        Write-Host "Launcher session state was preserved. Run Stop Orion to return to clean-off before retrying."
        Wait-OrionFailureAcknowledgement
        exit 1
    }

    # iai Brain is optional: a failure is reported and Orion stays open.
    $brainReady = $false
    $brain = $null
    try {
        $brain = Start-OrionBrain -LogRoot $logRoot -PriorState $priorState
        foreach ($name in $brain.Keys) { $state[$name] = $brain[$name] }
        Write-OrionSessionState -State $state
        $brainReady = $true
    }
    catch {
        Write-Host "iai Brain: NOT STARTED - $($_.Exception.Message)"
        if ($null -ne $brain) {
            # Started but not recorded: Stop Orion could not find it later.
            try { Stop-OrionOwnedBrain -SessionState ([PSCustomObject]$brain) } catch {}
        }
    }

    Write-Host ""
    Write-Host "ORION READY"
    Write-Host "Ollama API: healthy"
    if ($null -ne $ollamaLibraryUsed) {
        Write-Host "Ollama backend: $ollamaLibraryUsed"
    }
    Write-Host "Hermes API: healthy"
    Write-Host "HUD: $($state['hudUrl'])"
    if ($state["hudStartedByOrion"] -eq $true) {
        Write-Host "HUD bridge ownership: Orion-owned PID $($state['hudPid'])"
    }
    else {
        Write-Host "HUD bridge ownership: pre-existing / unclaimed"
    }
    if ($iaiReady) {
        Write-Host "iai memory: awake"
    }
    else {
        Write-Host "iai memory: NOT READY. Orion is open, but it cannot search your notes until iai is running."
    }
    if ($brainReady) {
        Write-Host "iai Brain: http://127.0.0.1:$($script:OrionBrainPort)/"
    }
    else {
        Write-Host "iai Brain: not available"
    }
    if (!$notesOk) {
        # A successful start closes this window, which would hide the problem.
        Write-Host "Notes import: NEEDS ATTENTION. See the message above. Orion may not know your latest notes."
        Wait-OrionFailureAcknowledgement
    }
    exit 0
}
catch {
    Write-Host ""
    Write-Host "START ORION FAILED"
    Write-Host $_.Exception.Message
    if ($_.Exception.Message -like "*Hermes_Gateway scheduled task*") {
        Write-Host "Start Orion only adopts a gateway started by the Hermes_Gateway task. If it was started another way (for example 'hermes gateway start' or 'hermes gateway restart'), run 'hermes -p default gateway stop', confirm port 8642 is free, then run Start Orion again."
    }

    if ($runtimeRecorded) {
        Write-Host "Launcher state retained. Run Stop Orion to clean up owned processes."
    }
    elseif ($ollamaStartedByOrion -and $null -ne $ollamaPid) {
        try {
            $ownedProcess = Get-Process -Id $ollamaPid -ErrorAction SilentlyContinue
            if ($null -ne $ownedProcess -and $ownedProcess.ProcessName -match '^(?i)ollama$') {
                Stop-Process -Id $ollamaPid -ErrorAction SilentlyContinue
            }
        } catch {}
    }

    Wait-OrionFailureAcknowledgement
    exit 1
}
