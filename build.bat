@echo off
setlocal
cd /d "%~dp0"
call Install_Dependencies.bat
if errorlevel 1 goto fail
set "PY=.venv\Scripts\python.exe"
set "QT_QPA_PLATFORM=offscreen"
"%PY%" -m unittest discover -s tests -v
if errorlevel 1 goto fail
echo Bygger Elektra Control Server - Client...
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name "Elektra Control Server - Client" ^
    --icon "ELC_client.ico" ^
    --version-file "version.txt" ^
    --add-data "ELC_client.ico;." ^
    --add-data "palett.json;." ^
    --add-data "Funksjoner_manual.txt;." ^
    --collect-all elink ^
    --hidden-import elink._native ^
    Client.py
if errorlevel 1 goto fail
set "ISCC="
for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"
for %%D in ("%ProgramFiles(x86)%" "%ProgramFiles%" "%LOCALAPPDATA%\Programs") do for %%V in (7 6) do if not defined ISCC if exist "%%~D\Inno Setup %%V\ISCC.exe" set "ISCC=%%~D\Inno Setup %%V\ISCC.exe"
if not defined ISCC (
    echo FEIL: Inno Setup 6 eller 7 er ikke installert.
    goto fail
)
"%ISCC%" installer.iss
if errorlevel 1 goto fail
if not exist "Output\Elektra_Control_Server_Client_Setup.exe" goto fail
echo Ferdig: Output\Elektra_Control_Server_Client_Setup.exe
if /I not "%GITHUB_ACTIONS%"=="true" pause
exit /b 0
:fail
echo FEIL: Byggeprosessen mislyktes.
if /I not "%GITHUB_ACTIONS%"=="true" pause
exit /b 1
