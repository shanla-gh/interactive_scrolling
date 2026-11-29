# Interactive Scrolling - per-user uninstaller (Brief 011, CP 77.2).
#
# Removes the program folder, its shortcuts and the "Apps" entry recorded by install.ps1.
# Keeps your settings, statistics and calibration (%LOCALAPPDATA%\interactive_scrolling) unless
# -RemoveUserData is given. The browser extension is removed in the browser itself
# (edge://extensions or chrome://extensions -> Remove).
param(
    [string]$InstallDir = "$env:LOCALAPPDATA\Programs\InteractiveScrolling",
    [switch]$RemoveUserData,
    [string]$UserDataDir = "$env:LOCALAPPDATA\interactive_scrolling",
    [switch]$Quiet
)
$ErrorActionPreference = "Stop"
function Say($text) { if (-not $Quiet) { Write-Host $text } }

$manifestPath = Join-Path $InstallDir "install.json"
if (-not (Test-Path $manifestPath)) {
    throw "No Interactive Scrolling installation found in $InstallDir (install.json missing)."
}
$manifest = Get-Content $manifestPath -Raw | ConvertFrom-Json
$target = [IO.Path]::GetFullPath($InstallDir)
$running = Get-Process InteractiveScrolling -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -and $_.Path.StartsWith($target, [StringComparison]::OrdinalIgnoreCase) }
if ($running) { throw "Interactive Scrolling is running. Close it, then uninstall again." }

foreach ($link in $manifest.shortcuts) {
    if ($link -and (Test-Path $link)) { Remove-Item -Force $link }
}
if ($manifest.registry_key -and (Test-Path $manifest.registry_key)) {
    Remove-Item -Recurse -Force $manifest.registry_key
}
# This script runs from inside the folder it removes: copy out first when that is the case.
$here = [IO.Path]::GetFullPath($PSScriptRoot)
if ($here.StartsWith($target, [StringComparison]::OrdinalIgnoreCase) -and -not $env:IS_UNINSTALL_COPY) {
    $copy = Join-Path $env:TEMP "interactive_scrolling_uninstall.ps1"
    Copy-Item $PSCommandPath $copy -Force
    $env:IS_UNINSTALL_COPY = "1"
    $arguments = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $copy, "-InstallDir", $InstallDir, "-Quiet")
    if ($RemoveUserData) { $arguments += @("-RemoveUserData", "-UserDataDir", $UserDataDir) }
    # Shortcuts and the Apps entry are already gone; the copy removes the folder.
    Set-Content -Encoding utf8 $manifestPath (@{ shortcuts = @(); registry_key = $null } | ConvertTo-Json)
    & powershell.exe @arguments
    Say "Interactive Scrolling was uninstalled."
    exit $LASTEXITCODE
}
Remove-Item -Recurse -Force $InstallDir
if ($RemoveUserData -and (Test-Path $UserDataDir)) {
    Remove-Item -Recurse -Force $UserDataDir
    Say "Removed your settings and statistics ($UserDataDir)."
} else {
    Say "Your settings and statistics were kept in $UserDataDir."
}
Say "Interactive Scrolling was uninstalled."
if ($env:IS_UNINSTALL_COPY) {
    # The temporary copy made to remove the program folder removes itself.
    Remove-Item -Force $PSCommandPath -ErrorAction SilentlyContinue
}
