# Removes what install.ps1 added. Projects you saved elsewhere are never touched, and
# neither are settings and logs in %APPDATA%\Trussiology.
$ErrorActionPreference = "Continue"
$dest = Join-Path $env:LOCALAPPDATA "Programs\Trussiology"
Remove-Item (Join-Path ([Environment]::GetFolderPath("Programs")) "Trussiology.lnk") -ErrorAction SilentlyContinue
foreach ($k in "HKCU:\Software\Classes\.truss", "HKCU:\Software\Classes\Trussiology.Project",
               "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Trussiology") {
    Remove-Item $k -Recurse -ErrorAction SilentlyContinue
}
# this script lives inside the folder, so delete the folder once it has exited
Start-Process cmd.exe -WindowStyle Hidden -ArgumentList "/c timeout /t 2 >nul & rmdir /s /q `"$dest`""
Write-Host "Trussiology was removed."
