@echo off
rem Anaglyph Studio - Start unter Windows (IT-DUMMKOEPFEN)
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
    echo Erstelle Python-Umgebung - nur beim ersten Start ...
    %PY% -m venv .venv
    if errorlevel 1 goto nopython
)

if not exist ".venv\installed.txt" (
    echo Installiere benoetigte Pakete - nur beim ersten Start, das dauert etwas ...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto piperror
    echo ok> ".venv\installed.txt"
)

start "" ".venv\Scripts\pythonw.exe" main.py %*
exit /b 0

:nopython
echo.
echo Python 3.10 - 3.13 wurde nicht gefunden.
echo Bitte von https://www.python.org/downloads/ installieren
echo und dabei "Add python.exe to PATH" anhaken.
echo.
pause
exit /b 1

:piperror
echo.
echo Die Pakete konnten nicht installiert werden. Bitte Internetverbindung pruefen.
echo.
pause
exit /b 1
