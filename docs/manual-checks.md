## Manual checks

### Installer: install, use, uninstall (2026-12-12)

Run on the build machine (Windows 11 Home, 64-bit), with the real `Trussiology-setup.exe`
of version 1.2.0, driven by a script that presses Install in the setup window.
No second laptop was available, so this is the same PC.

| Step | Result |
|---|---|
| Setup window → Install | Installed in 8 s to `%LOCALAPPDATA%\Programs\Trussiology`, no administrator prompt; it replaced the earlier 1.1.0 |
| Start-menu shortcut, `.truss` file type, Settings → Installed apps entry | all present; the Installed apps entry shows version 1.2.0 |
| Installed `Trussiology.exe --self-test` | 7 PASS, 0 FAIL |
| Double-click a `.truss` file | opens in the installed app |
| Uninstall, using the Installed apps command | folder, shortcut, file type and Installed apps entry all removed |
| Settings and logs in `%APPDATA%\Trussiology` | kept, as documented |
| Install again | works the same (8 s) |

Still worth doing by hand on a second laptop without Python: run the setup, accept
"Windows protected your PC → More info → Run anyway" (the file is not code-signed),
and open one example.
