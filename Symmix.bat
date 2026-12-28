@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Symmix

rem Symmix launcher.
rem - already installed -> start python.exe (hidden console) instead of pythonw.exe:
rem   on machines with Windows Smart App Control enabled, the unsigned
rem   .venv\Scripts\pythonw.exe can be blocked before main.py even starts.
rem - first run -> find Python, create .venv and pip install requirements.txt.
rem Symmix.bat --shortcut = create a desktop shortcut named Symmix.

if /I "%~1"=="--shortcut" goto :shortcut

set "PY=.venv\Scripts\python.exe"
if exist "%PY%" goto :launch
set "PY=.venv312\Scripts\python.exe"
if exist "%PY%" goto :launch

echo ==============================================================
echo  First run: create a private Python environment (one time only)
echo  Dependencies are downloaded from the network (about 1-3 min). Keep this window open.
echo ==============================================================
echo.

set "BOOTSTRAP_PY="
py -3.12 -c "import sys" >nul 2>nul
if not errorlevel 1 set "BOOTSTRAP_PY=py -3.12"
if not defined BOOTSTRAP_PY (
    python -c "import sys" >nul 2>nul
    if not errorlevel 1 set "BOOTSTRAP_PY=python"
)
if defined BOOTSTRAP_PY if /I not "%BOOTSTRAP_PY%"=="py -3.12" (
    echo Python 3.12 was not found; using %BOOTSTRAP_PY% instead.
    echo Installing Python 3.12 is recommended: 3.13 / 3.14 are more often blocked by Smart App Control, see T1.
)
if not defined BOOTSTRAP_PY goto :no_python

echo Using Python: %BOOTSTRAP_PY%
echo Creating .venv ...
%BOOTSTRAP_PY% -m venv .venv
if not exist ".venv\Scripts\python.exe" goto :venv_failed

echo Installing dependencies (requirements.txt) ...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto :pip_failed

set "PY=.venv\Scripts\python.exe"
echo Installation complete. Starting Symmix ...
goto :launch

:launch
if not exist "%PY%" goto :no_python
set "SYMMIX_DIR=%~dp0"
set "SYMMIX_PY=%SYMMIX_DIR%%PY%"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath $env:SYMMIX_PY -ArgumentList 'main.py' -WorkingDirectory $env:SYMMIX_DIR -WindowStyle Hidden"
exit /b 0

:no_python
echo.
echo [Symmix] Python was not found on this machine.
echo   Please install Python 3.12 (the default install is fine; it includes the py launcher):
echo   https://www.python.org/downloads/windows/
echo   Then double-click Symmix.bat again (dependencies are installed automatically).
echo.
echo   If you do not want Python, use the packaged Symmix.exe instead.
echo.
pause
exit /b 1

:venv_failed
echo.
echo [Symmix] Failed to create .venv.
echo   Common causes: incomplete Python install, or no write permission in this folder.
echo   Try moving the whole Symmix folder to a writable place such as D:\ and run again.
echo.
pause
exit /b 1

:pip_failed
echo.
echo [Symmix] Failed to install dependencies.
echo   Common causes: no network / a corporate proxy is needed / antivirus blocked pip.
echo   To see the full error, run this by hand in a terminal:
echo     .venv\Scripts\python.exe -m pip install -r requirements.txt
echo.
pause
exit /b 1

:shortcut
powershell -NoProfile -ExecutionPolicy Bypass -Command "$desktop=[Environment]::GetFolderPath('Desktop'); $lnk=[IO.Path]::Combine($desktop,'Symmix.lnk'); $ws=New-Object -ComObject WScript.Shell; $s=$ws.CreateShortcut($lnk); $s.TargetPath='%~dp0Symmix.bat'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%~dp0assets\symmix.ico,0'; $s.Description='Symmix'; $s.Save(); Write-Host $lnk"
exit /b %errorlevel%
