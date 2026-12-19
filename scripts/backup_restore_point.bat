@echo off
echo Creating Windows 7 System Restore Point before patching...
echo (Make sure you right-click this file and choose "Run as administrator".)
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Checkpoint-Computer -Description 'Win7 VxKex Toolkit Backup' -RestorePointType 'MODIFY_SETTINGS'"
echo.
if %errorlevel%==0 (
    echo Restore point created successfully!
) else (
    echo Could not create restore point. Make sure you ran as Administrator and System Protection is turned on for C:.
)
pause
