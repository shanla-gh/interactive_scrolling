# Interactive Scrolling - per-user installer (Brief 011, CP 77.2).
#
# No administrator rights. Installs the application folder this script ships in to
#   %LOCALAPPDATA%\Programs\InteractiveScrolling
# adds a Start Menu shortcut (and, if asked, a desktop shortcut) and an "Apps" entry for the
# current user so it can be uninstalled from Windows Settings.
#
# Settings, statistics and calibration live in %LOCALAPPDATA%\interactive_scrolling and are never
# touched: an upgrade or reinstall keeps them, and uninstalling keeps them unless asked.
#
# Upgrade: running a newer installer replaces the program files (the application must be
# closed); nothing else changes.
#
# Every location can be overridden, so the installer can be tested in an isolated folder
# without touching the real Start Menu, desktop or registry:
#   install.ps1 -InstallDir X -StartMenuDir Y -DesktopDir Z -RegistryKey HKCU:\Software\Test\Uninstall
param(
    [string]$SourceDir = "",
    [string]$InstallDir = "$env:LOCALAPPDATA\Programs\InteractiveScrolling",
    [string]$StartMenuDir = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs",
    [string]$DesktopDir = [Environment]::GetFolderPath("Desktop"),
    [string]$RegistryKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\InteractiveScrolling",
    [switch]$DesktopShortcut,
    [switch]$Quiet
)
$ErrorActionPreference = "Stop"
if (-not $SourceDir) { $SourceDir = Split-Path -Parent $PSScriptRoot }  # the release folder
$exe = Join-Path $SourceDir "InteractiveScrolling.exe"
if (-not (Test-Path $exe)) { throw "InteractiveScrolling.exe not found in $SourceDir" }
$marker = Join-Path $SourceDir "VERSION"  # written by scripts\build.ps1
$version = if (Test-Path $marker) { (Get-Content $marker -Raw).Trim() } else { "unknown" }

function Say($text) { if (-not $Quiet) { Write-Host $text } }

# The application must not be running from the install folder (its files would be locked).
$target = [IO.Path]::GetFullPath($InstallDir)
$running = Get-Process InteractiveScrolling -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -and $_.Path.StartsWith($target, [StringComparison]::OrdinalIgnoreCase) }
if ($running) { throw "Interactive Scrolling is running. Close it, then run the installer again." }

$previous = $null
$previousShortcuts = @()
$manifest = Join-Path $InstallDir "install.json"
if (Test-Path $manifest) {
    $old = Get-Content $manifest -Raw | ConvertFrom-Json
    $previous = $old.version
    # Shortcuts of the earlier installation stay (and are removed by the uninstaller).
    $previousShortcuts = @($old.shortcuts | Where-Object { $_ -and (Test-Path $_) })
}

# Copy into a fresh folder next to the target, then swap: a failed copy leaves the old version.
$staging = "$InstallDir.new"
if (Test-Path $staging) { Remove-Item -Recurse -Force $staging }
New-Item -ItemType Directory -Force (Split-Path -Parent $InstallDir) | Out-Null
Copy-Item -Recurse $SourceDir $staging
if (Test-Path $InstallDir) { Remove-Item -Recurse -Force $InstallDir }
Move-Item $staging $InstallDir

$installedExe = Join-Path $InstallDir "InteractiveScrolling.exe"
$shell = New-Object -ComObject WScript.Shell
function New-Shortcut($folder) {
    New-Item -ItemType Directory -Force $folder | Out-Null
    $link = $shell.CreateShortcut((Join-Path $folder "Interactive Scrolling.lnk"))
    $link.TargetPath = $installedExe
    $link.WorkingDirectory = $InstallDir
    $link.Description = "Interactive Scrolling (beta)"
    $link.Save()
}
New-Shortcut $StartMenuDir
$shortcuts = @((Join-Path $StartMenuDir "Interactive Scrolling.lnk"))
if ($DesktopShortcut) {
    New-Shortcut $DesktopDir
    $shortcuts += (Join-Path $DesktopDir "Interactive Scrolling.lnk")
}
foreach ($link in $previousShortcuts) {
    if ($shortcuts -notcontains $link) { $shortcuts += $link }
}

$uninstall = Join-Path $InstallDir "installer\uninstall.ps1"
@{
    version = $version
    installed = (Get-Date -Format s)
    previous_version = $previous
    shortcuts = $shortcuts
    registry_key = $RegistryKey
} | ConvertTo-Json | Set-Content -Encoding utf8 $manifest

# "Apps" entry for this user only (HKCU; no administrator rights).
New-Item -Force $RegistryKey | Out-Null
$command = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$uninstall`" -InstallDir `"$InstallDir`""
Set-ItemProperty $RegistryKey DisplayName "Interactive Scrolling (beta)"
Set-ItemProperty $RegistryKey DisplayVersion $version
Set-ItemProperty $RegistryKey Publisher "Interactive Scrolling"
Set-ItemProperty $RegistryKey InstallLocation $InstallDir
Set-ItemProperty $RegistryKey DisplayIcon $installedExe
Set-ItemProperty $RegistryKey UninstallString $command
Set-ItemProperty $RegistryKey NoModify 1 -Type DWord
Set-ItemProperty $RegistryKey NoRepair 1 -Type DWord

if ($previous) { Say "Updated Interactive Scrolling $previous -> $version in $InstallDir" }
else { Say "Installed Interactive Scrolling $version in $InstallDir" }
Say "Start it from the Start Menu: Interactive Scrolling."
Say "Your settings in $env:LOCALAPPDATA\interactive_scrolling were not changed."
Say "Browser extension: edge://extensions -> Developer mode -> Load unpacked ->"
Say "  $InstallDir\_internal\browser_extension"
