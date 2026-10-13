@echo off
rem Anaglyph Studio - start on Windows (IT-DUMMKOEPFEN)
cd /d "%~dp0"

set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY (
    where python >nul 2>nul
    if not errorlevel 1 set "PY=python"
)
if not defined PY goto nopython

if not exist ".venv\Scripts\python.exe" (
    echo Creating Python environment - first start only ...
    %PY% -m venv .venv
    if errorlevel 1 goto nopython
)

if not exist ".venv\installed.txt" (
    echo Installing required packages - first start only, this takes a moment ...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto piperror
    echo ok> ".venv\installed.txt"
)

start "" ".venv\Scripts\pythonw.exe" main.py %*
exit /b 0

:nopython
echo.
echo Python 3.10 - 3.13 was not found.
echo Please install it from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" during installation.
echo.
pause
exit /b 1

:piperror
echo.
echo The packages could not be installed. Please check your internet connection.
echo.
pause
exit /b 1
