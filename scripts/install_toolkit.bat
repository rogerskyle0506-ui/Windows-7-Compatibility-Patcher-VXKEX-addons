@echo off
setlocal
set "DIR=%~dp0"
set "DESKTOP=%USERPROFILE%\Desktop"
set "SENDTO=%APPDATA%\Microsoft\Windows\SendTo"

echo ==============================================================
echo  Installing Rabbit's Windows 7 Universal Revival Patcher v3.0
echo ==============================================================
echo.

powershell -NoProfile -Command "$w=New-Object -COM WScript.Shell; $s=$w.CreateShortcut('%DESKTOP%\Rabbits Win7 Universal Revival Patcher.lnk'); $s.TargetPath='%DIR%RabbitsWin7RevivalPatcher.exe'; $s.WorkingDirectory='%DIR%'; $s.Save()"
powershell -NoProfile -Command "$w=New-Object -COM WScript.Shell; $s=$w.CreateShortcut('%DESKTOP%\Rabbit Broken App Fixer.lnk'); $s.TargetPath='%DIR%DllTriage.exe'; $s.WorkingDirectory='%DIR%'; $s.Save()"
powershell -NoProfile -Command "$w=New-Object -COM WScript.Shell; $s=$w.CreateShortcut('%DESKTOP%\Rabbit VxKex Manager.lnk'); $s.TargetPath='%DIR%VxKexManager.exe'; $s.WorkingDirectory='%DIR%'; $s.Save()"
powershell -NoProfile -Command "$w=New-Object -COM WScript.Shell; $s=$w.CreateShortcut('%DESKTOP%\Rabbit Internet Bridge (TLS 1.3).lnk'); $s.TargetPath='%DIR%TlsSidekick.exe'; $s.WorkingDirectory='%DIR%'; $s.Save()"

echo Adding "Scan with Rabbit's Win7 Broken App Fixer" to your right-click Send To menu...
powershell -NoProfile -Command "$w=New-Object -COM WScript.Shell; $s=$w.CreateShortcut('%SENDTO%\Scan with Rabbits Win7 Fixer.lnk'); $s.TargetPath='%DIR%DllTriage.exe'; $s.WorkingDirectory='%DIR%'; $s.Save()"

echo.
echo Done!
echo  - Double-click "Rabbits Win7 Universal Revival Patcher" on your Desktop to scan & patch everything in one place.
echo  - Right-click ANY broken .exe -> Send to -> "Scan with Rabbits Win7 Fixer" for instant plain-English fixes!
echo.
pause