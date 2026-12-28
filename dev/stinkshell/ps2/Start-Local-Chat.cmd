@echo off
setlocal
set "SERVER=C:\ffxi-local\server"
if not exist "%SERVER%\modules\custom\late\ps2_menu.lua" (
    echo Install the PS2 module first or follow README.md for a different server path.
    pause
    exit /b 1
)
echo This enables public StinkShell on the local world for players who opt in.
echo No connection is made until someone joins. Press Ctrl+C to stop.
python -B "%~dp0ps2_stinkshell.py" --spool "%SERVER%\ps2chat"
if errorlevel 1 (
    echo Check that Python 3.9 or later is installed and another worker is not running.
    pause
    exit /b 1
)
endlocal
