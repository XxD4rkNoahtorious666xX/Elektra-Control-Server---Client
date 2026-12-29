@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    if /I "%GITHUB_ACTIONS%"=="true" (
        python -m venv .venv
    ) else (
        where py.exe >nul 2>&1
        if errorlevel 1 (
            python -m venv .venv
        ) else (
            py -3.12 -m venv .venv
        )
    )
    if errorlevel 1 goto fail
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto fail
if defined ELINK_WHEEL (
    "%PY%" -m pip install "%ELINK_WHEEL%"
    if errorlevel 1 goto fail
) else (
    "%PY%" -c "from elink import ELink, StreamEvent, _native; assert hasattr(ELink, 'receive_event')" >nul 2>&1
    if errorlevel 1 (
        "%PY%" -m pip install "vendor\E-Link_v0.3.0_TCP.zip"
        if errorlevel 1 goto fail
    )
)
"%PY%" -c "from PySide6.QtWidgets import QApplication; from elink import ELink, StreamEvent, _native; assert hasattr(ELink, 'receive_event'); import serial; print('Client dependencies OK')"
if errorlevel 1 goto fail
exit /b 0
:fail
echo FEIL: Kunne ikke installere avhengigheter.
exit /b 1
