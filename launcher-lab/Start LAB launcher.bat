@echo off
rem Starts the LAB launcher (launcher-lab): live themes, PLAY is a mock-up. Close the usual launcher first: only one runs at a time.
start "" "%~dp0..\build\venv\Scripts\pythonw.exe" "%~dp0launcher_gui.pyw"
