# Build the standalone Windows app: $Out\Trussiology\ and $Out\Trussiology-windows.zip
# Needs 64-bit Python 3.12. Pass -Python to choose the interpreter, e.g.
#   .\scripts\build.ps1 -Python "C:\Python312\python.exe"
# -Out builds somewhere else, e.g. while a copy in dist is still open
param([string]$Python = "python", [string]$Out = "dist")
$ErrorActionPreference = "Stop"

Set-Location (Split-Path -Parent $PSScriptRoot)

$bits = & $Python -c "import struct; print(struct.calcsize('P') * 8)"
if ($bits -ne "64") { throw "64-bit Python is required (found $bits-bit)." }

if (-not (Test-Path .venv)) { & $Python -m venv .venv }
$py = ".venv\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -e ".[dev]"
if ($LASTEXITCODE) { throw "install failed" }

& $py -m pytest
if ($LASTEXITCODE) { throw "tests failed" }

& $py -m PyInstaller --noconfirm --clean --distpath $Out packaging\trussiology.spec
if ($LASTEXITCODE) { throw "PyInstaller failed" }
& "$PSScriptRoot\sign.ps1" "$Out\Trussiology\Trussiology.exe"  # only if a certificate is set

# per-user installer scripts go inside the app folder, next to the exe
Copy-Item packaging\installer\Install.cmd, packaging\installer\install.ps1, packaging\installer\uninstall.ps1 $Out\Trussiology
$version = & $py -c "import trussiology; print(trussiology.__version__)"
Set-Content $Out\Trussiology\VERSION.txt $version -Encoding ascii
# read by the opt-in update check: upload it as a release asset named version.txt
Set-Content $Out\version.txt $version -Encoding ascii

# optional single-file setup.exe, only if Inno Setup 6 is installed
$iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe") |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if ($iscc) {
    $env:TRUSSIOLOGY_VERSION = $version
    & $iscc /Q packaging\installer\trussiology.iss
    if ($LASTEXITCODE) { throw "Inno Setup failed" }
}

$zip = "$Out\Trussiology-windows.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path $Out\Trussiology -DestinationPath $zip
Write-Host "Built $Out\Trussiology\Trussiology.exe and $zip"

# Without Inno Setup: a one-file setup window (PyInstaller) that carries the zip inside
if (-not $iscc) {
    $src = "build\setup_app.py"
    New-Item -ItemType Directory -Force build | Out-Null
    (Get-Content packaging\installer\setup_app.py -Raw -Encoding UTF8) -replace "@VERSION@", $version |
        Set-Content $src -Encoding utf8
    & $py -m PyInstaller --noconfirm --clean --onefile --windowed --name Trussiology-setup `
        --icon "$((Resolve-Path 'assets\icon\trussiology.ico').Path)" `
        --add-data "$((Resolve-Path 'assets\icon\trussiology.png').Path);." `
        --add-data "$((Resolve-Path $zip).Path);." --distpath $Out --workpath build\setup --specpath build $src
    if ($LASTEXITCODE) { throw "setup build failed" }
    Write-Host "Built $Out\Trussiology-setup.exe"
}
# last, because the setup file carries the zip (which carries the signed exe)
if (Test-Path "$Out\Trussiology-setup.exe") { & "$PSScriptRoot\sign.ps1" "$Out\Trussiology-setup.exe" }
