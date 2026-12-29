@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
".venv\Scripts\python.exe" -c "from PySide6.QtWidgets import QApplication; from elink import ELink, _native; import serial" >nul 2>&1
if errorlevel 1 goto setup
goto start
:setup
call Install_Dependencies.bat
if errorlevel 1 goto fail
:start
".venv\Scripts\python.exe" Client.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo FEIL: Klienten kunne ikke startes.
pause
exit /b 1
