# Builds the one-folder Windows release (dist\InteractiveScrolling) and a zip of it.
#     powershell -ExecutionPolicy Bypass -File scripts\build.ps1
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
$python = ".venv\Scripts\python.exe"
& $python -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "Installing the build tools failed" }
& $python scripts\download_model.py
if ($LASTEXITCODE -ne 0) { throw "Models missing or invalid" }
& $python -m PyInstaller packaging\interactive_scrolling.spec --noconfirm --clean
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }
$version = & $python -c "import interactive_scrolling as m; print(m.__version__)"
# Per-user installer (Brief 011): Install.cmd at the top, the scripts in installer\.
$release = "dist\InteractiveScrolling"
New-Item -ItemType Directory -Force "$release\installer" | Out-Null
Copy-Item packaging\installer\install.ps1, packaging\installer\uninstall.ps1 "$release\installer"
Copy-Item packaging\installer\Install.cmd $release
Set-Content -Encoding ascii "$release\VERSION" $version
$zip = "dist\InteractiveScrolling-$version-windows-x64.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path "dist\InteractiveScrolling" -DestinationPath $zip
Write-Host "Built $zip"
