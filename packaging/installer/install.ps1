# Per-user install, no administrator rights needed.
# Copies the app to %LOCALAPPDATA%\Programs\Trussiology, adds a Start-menu shortcut,
# opens .truss projects with Trussiology, and lists the app under Settings > Installed apps.
$ErrorActionPreference = "Stop"
$src = $PSScriptRoot
$dest = Join-Path $env:LOCALAPPDATA "Programs\Trussiology"
$exe = Join-Path $dest "Trussiology.exe"

if (Get-Process Trussiology -ErrorAction SilentlyContinue |
        Where-Object { $_.Path -eq $exe }) {
    throw "Trussiology is running. Close it, then run Install again."
}
if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item (Join-Path $src "*") $dest -Recurse -Force

# Start-menu shortcut
$lnk = Join-Path ([Environment]::GetFolderPath("Programs")) "Trussiology.lnk"
$sh = New-Object -ComObject WScript.Shell
$s = $sh.CreateShortcut($lnk)
$s.TargetPath = $exe
$s.WorkingDirectory = $dest
$s.Description = "2D truss analysis"
$s.Save()

# .truss file type (current user only)
$cls = "HKCU:\Software\Classes"
New-Item -Force "$cls\.truss" | Out-Null
Set-ItemProperty "$cls\.truss" "(default)" "Trussiology.Project"
New-Item -Force "$cls\Trussiology.Project\DefaultIcon" | Out-Null
Set-ItemProperty "$cls\Trussiology.Project" "(default)" "Trussiology project"
Set-ItemProperty "$cls\Trussiology.Project\DefaultIcon" "(default)" "`"$exe`",0"
New-Item -Force "$cls\Trussiology.Project\shell\open\command" | Out-Null
Set-ItemProperty "$cls\Trussiology.Project\shell\open\command" "(default)" "`"$exe`" `"%1`""

# Settings > Installed apps entry
$version = (Get-Content (Join-Path $dest "VERSION.txt") -ErrorAction SilentlyContinue) -join ""
$un = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Trussiology"
New-Item -Force $un | Out-Null
$unCmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$dest\uninstall.ps1`""
foreach ($kv in @{ DisplayName = "Trussiology"; DisplayVersion = $version; Publisher = "Trussiology";
                   DisplayIcon = $exe; InstallLocation = $dest; UninstallString = $unCmd;
                   NoModify = 1; NoRepair = 1 }.GetEnumerator()) {
    Set-ItemProperty $un $kv.Key $kv.Value
}

# tell Explorer that file types changed, so .truss icons update now
Add-Type -Namespace Win32 -Name Shell -MemberDefinition `
    '[DllImport("shell32.dll")] public static extern void SHChangeNotify(int e, int f, IntPtr a, IntPtr b);'
[Win32.Shell]::SHChangeNotify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)

Write-Host "Installed to $dest. Start Trussiology from the Start menu."
