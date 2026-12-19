@echo off
setlocal
set "DIR=%~dp0"
set "DESKTOP=%USERPROFILE%\Desktop"
set "SENDTO=%APPDATA%\Microsoft\Windows\SendTo"

echo ==================================================
echo  Installing Win7 Revival ^& VxKex Toolkit v2.0
echo ==================================================
echo.

powershell -NoProfile -Command "$w=New-Object -COM WScript.Shell; $s=$w.CreateShortcut('%DESKTOP%\Win7 Revival Hub.lnk'); $s.TargetPath='%DIR%Win7RevivalHub.exe'; $s.WorkingDirectory='%DIR%'; $s.Save()"
powershell -NoProfile -Command "$w=New-Object -COM WScript.Shell; $s=$w.CreateShortcut('%DESKTOP%\DLL Triage Fixer.lnk'); $s.TargetPath='%DIR%DllTriage.exe'; $s.WorkingDirectory='%DIR%'; $s.Save()"
powershell -NoProfile -Command "$w=New-Object -COM WScript.Shell; $s=$w.CreateShortcut('%DESKTOP%\VxKex Manager.lnk'); $s.TargetPath='%DIR%VxKexManager.exe'; $s.WorkingDirectory='%DIR%'; $s.Save()"
powershell -NoProfile -Command "$w=New-Object -COM WScript.Shell; $s=$w.CreateShortcut('%DESKTOP%\TLS 1.3 Sidekick.lnk'); $s.TargetPath='%DIR%TlsSidekick.exe'; $s.WorkingDirectory='%DIR%'; $s.Save()"

echo Adding "Scan with Win7 DLL Triage" to your right-click Send To menu...
powershell -NoProfile -Command "$w=New-Object -COM WScript.Shell; $s=$w.CreateShortcut('%SENDTO%\Scan with Win7 DLL Triage.lnk'); $s.TargetPath='%DIR%DllTriage.exe'; $s.WorkingDirectory='%DIR%'; $s.Save()"

echo.
echo Done!
echo  - Open "Win7 Revival Hub" on your Desktop for the all-in-one control center.
echo  - Right-click ANY .exe on your PC -> Send to -> "Scan with Win7 DLL Triage"
echo    to instantly diagnose missing DLLs and see step-by-step fixes!
echo.
pause
