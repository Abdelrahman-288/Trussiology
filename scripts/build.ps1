# Build the standalone Windows app: dist\Trussiology\ and dist\Trussiology-windows.zip
# Needs 64-bit Python 3.12. Pass -Python to choose the interpreter, e.g.
#   .\scripts\build.ps1 -Python "C:\Python312\python.exe"
param([string]$Python = "python")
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

& $py -m PyInstaller --noconfirm --clean packaging\trussiology.spec
if ($LASTEXITCODE) { throw "PyInstaller failed" }

$zip = "dist\Trussiology-windows.zip"
if (Test-Path $zip) { Remove-Item $zip }
Compress-Archive -Path dist\Trussiology -DestinationPath $zip
Write-Host "Built dist\Trussiology\Trussiology.exe and $zip"
