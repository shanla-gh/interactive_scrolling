# Brief 011 resumable long-session queue (CP 76.2). The Brief 010 scenarios A-F with the real
# webcam (scripts\stability_session.py), plus the automated gaze endurance (G).
#
# * Runs one scenario at a time, in order.
# * A scenario with a complete report (reports\<prefix>_<name>.json with measured_seconds) is
#   skipped: completed results are never run again.
# * A scenario that started but left no complete report is marked "interrupted" and run again
#   on the next start (only that scenario).
# * Before each scenario: available memory must be at least -MinFreeMB, otherwise the queue
#   stops safely and marks the remaining scenarios "blocked (low memory)". Nothing else on the
#   computer is closed or changed.
# * Create reports\<prefix>.stop to stop after the running scenario.
# * State: reports\<prefix>_state.json; log: reports\<prefix>.log. Reports are not committed.
#
# Long sessions run only when the Director has authorized them (Brief 011, CP 76.3).
#
# Usage:
#   powershell -File scripts\endurance_011.ps1 -Only B_studio_preview_automation45
#   powershell -File scripts\endurance_011.ps1 -Status
#   powershell -File scripts\endurance_011.ps1 -Minutes 0.5 -Prefix b11_endurance_smoke
param(
    [string]$Only = "",
    [string]$Prefix = "b11_endurance",
    [int]$MinFreeMB = 3000,
    [double]$Minutes = 0,
    [switch]$Status
)
$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)
$python = ".venv\Scripts\python.exe"
$common = @("--pause-probe", "--stay-awake")
$runs = @(
    @{ name = "A_studio_preview_detached60"; minutes = 60; kind = "stability"; args = @("--steady", "--preview", "--preview-detach") },
    @{ name = "B_studio_preview_automation45"; minutes = 45; kind = "stability"; args = @("--preview") },
    @{ name = "C_studio_no_browser45"; minutes = 45; kind = "stability"; args = @("--steady") },
    @{ name = "D_broadcast_all45"; minutes = 45; kind = "stability"; args = @("--steady", "--ui-mode", "creator", "--optional-models", "--transparent") },
    @{ name = "E_background30"; minutes = 30; kind = "stability"; args = @("--steady", "--ui-mode", "background") },
    @{ name = "F_preview_eyes45"; minutes = 45; kind = "stability"; args = @("--steady", "--preview", "--preview-detach", "--optional-models", "--eye-overlay") },
    @{ name = "G_gaze_automated20"; minutes = 20; kind = "gaze"; args = @() }
)
$statePath = "reports\$($Prefix)_state.json"
$logPath = "reports\$Prefix.log"
$stopPath = "reports\$Prefix.stop"
New-Item -ItemType Directory -Force reports | Out-Null

function Read-State {
    $state = @{}
    if (Test-Path $statePath) {
        $loaded = Get-Content $statePath -Raw | ConvertFrom-Json
        foreach ($p in $loaded.PSObject.Properties) { $state[$p.Name] = $p.Value }
    }
    return $state
}

function Write-State($state) {
    $state | ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 $statePath
}

function Test-Complete($name) {
    # Brief 010 results count: a scenario completed then is not run again.
    foreach ($path in @("reports\$($Prefix)_$name.json", "reports\b10_endurance_$name.json")) {
        if (-not (Test-Path $path)) { continue }
        try {
            $report = Get-Content $path -Raw | ConvertFrom-Json
            if ($null -ne $report.measured_seconds -and $report.measured_seconds -gt 0) { return $true }
        } catch { }
    }
    return $false
}

function Write-Log($text) {
    "$(Get-Date -Format s) $text" | Add-Content $logPath
    Write-Output $text
}

$state = Read-State
foreach ($run in $runs) {
    $entry = $state[$run.name]
    if (Test-Complete $run.name) {
        $state[$run.name] = @{ status = "complete"; report = "reports\$($Prefix)_$($run.name).json" }
    } elseif ($entry -and $entry.status -eq "running") {
        $state[$run.name] = @{ status = "interrupted"; since = $entry.started }
    } elseif (-not $entry) {
        $state[$run.name] = @{ status = "pending" }
    }
}
Write-State $state
if ($Status) {
    foreach ($run in $runs) { "{0,-32} {1}" -f $run.name, $state[$run.name].status }
    exit 0
}

$blocked = $false
foreach ($run in $runs) {
    $name = $run.name
    if ($Only -and -not ($Only.Split(",") -contains $name)) { continue }
    if ($state[$name].status -eq "complete") { Write-Log "skip $name (complete)"; continue }
    if ($blocked) { $state[$name] = @{ status = "blocked (low memory)" }; continue }
    if (Test-Path $stopPath) {
        Write-Log "stop requested ($stopPath); $name not started"
        break
    }
    $os = Get-CimInstance Win32_OperatingSystem
    $freeMB = [math]::Round($os.FreePhysicalMemory / 1024)
    if ($freeMB -lt $MinFreeMB) {
        Write-Log "blocked ${name}: $freeMB MB available, $MinFreeMB MB required; queue stopped safely"
        $state[$name] = @{ status = "blocked (low memory)"; free_mb = $freeMB }
        $blocked = $true
        continue
    }
    $minutes = if ($Minutes -gt 0) { $Minutes } else { $run.minutes }
    $out = "reports\$($Prefix)_$name.json"
    $state[$name] = @{ status = "running"; started = (Get-Date -Format s); free_mb_at_start = $freeMB }
    Write-State $state
    Write-Log "start $name ($minutes min, $freeMB MB available)"
    if ($run.kind -eq "gaze") {
        & $python scripts\gaze_endurance.py --minutes $minutes --output $out *> "reports\$($Prefix)_$name.log"
    } else {
        & $python scripts\stability_session.py @($run.args + $common + @("--minutes", "$minutes", "--output", $out)) *> "reports\$($Prefix)_$name.log"
    }
    $code = $LASTEXITCODE
    # Clean up: no Python child of this run may outlive it (pause probe, browser helpers).
    Get-CimInstance Win32_Process -Filter "Name = 'python.exe'" |
        Where-Object { $_.CommandLine -like "*pause_probe.py*" -and $_.CommandLine -like "*is-pauses-*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
    if (Test-Complete $name) {
        $state[$name] = @{ status = "complete"; exit = $code; report = $out }
    } else {
        $state[$name] = @{ status = "interrupted"; exit = $code; log = "reports\$($Prefix)_$name.log" }
    }
    Write-State $state
    Write-Log "end $name exit $code -> $($state[$name].status)"
}
Write-State $state
foreach ($run in $runs) { "{0,-32} {1}" -f $run.name, $state[$run.name].status }
