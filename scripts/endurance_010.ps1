# Brief 010 long-session comparison (CP 64.1). Runs the scenarios one after another with the
# real webcam; every run records UI stalls with attribution, the watchdog's own lateness and an
# independent machine pause probe. Reports go to reports\ (not committed).
param([string]$Only = "")
$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)
$python = ".venv\Scripts\python.exe"
$common = @("--pause-probe", "--stay-awake")
$runs = @(
    @{ name = "A_studio_preview_detached60"; args = @("--minutes", "60", "--steady", "--preview", "--preview-detach") },
    @{ name = "B_studio_preview_automation45"; args = @("--minutes", "45", "--preview") },
    @{ name = "C_studio_no_browser45"; args = @("--minutes", "45", "--steady") },
    @{ name = "D_broadcast_all45"; args = @("--minutes", "45", "--steady", "--ui-mode", "creator", "--optional-models", "--transparent") },
    @{ name = "E_background30"; args = @("--minutes", "30", "--steady", "--ui-mode", "background") },
    @{ name = "F_preview_eyes45"; args = @("--minutes", "45", "--steady", "--preview", "--preview-detach", "--optional-models", "--eye-overlay") }
)
foreach ($run in $runs) {
    if ($Only -and -not ($Only.Split(",") -contains $run.name)) { continue }
    $out = "reports\b10_endurance_$($run.name).json"
    "$(Get-Date -Format s) start $($run.name)" | Add-Content reports\b10_endurance.log
    & $python scripts\stability_session.py @($run.args + $common + @("--output", $out)) *> "reports\b10_endurance_$($run.name).log"
    "$(Get-Date -Format s) end $($run.name) exit $LASTEXITCODE" | Add-Content reports\b10_endurance.log
}
