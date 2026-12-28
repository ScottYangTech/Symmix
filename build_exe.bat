@echo off
chcp 65001 >nul
rem Symmix: pack everything into one standalone exe, output dist\Symmix.exe
rem (needs Python 3.12 once; the exe itself needs no Python at all)
setlocal
cd /d "%~dp0"

set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo [1/5] .venv not found, creating it with Python 3.12 ...
    py -3.12 -m venv .venv
)
if not exist "%PY%" (
    echo ERROR: Python 3.12 not found. Install it, then run this again:
    echo        https://www.python.org/downloads/release/python-3129/
    echo        ^(tick "Add python.exe to PATH" during setup^)
    exit /b 1
)

echo [2/5] installing runtime dependencies ...
"%PY%" -m pip install -q -r requirements.txt
if errorlevel 1 exit /b 1

echo [3/5] installing build tool ^(PyInstaller, build-only^) ...
"%PY%" -m pip install -q -r requirements-build.txt
if errorlevel 1 exit /b 1

echo [4/5] rendering assets\symmix.ico ...
"%PY%" tools\make_icon.py
if errorlevel 1 exit /b 1

echo [5/5] packaging dist\Symmix.exe ^(1-3 minutes, ~60 MB^) ...
"%PY%" -m PyInstaller --noconfirm --clean symmix.spec
if errorlevel 1 exit /b 1

echo.
echo Done: dist\Symmix.exe
echo Self-check it:  dist\Symmix.exe --selftest     ^(exit code 0 = OK^)
echo Give it away:   copy Symmix.exe alone; no Python, no .venv, no Symmix.bat needed.
