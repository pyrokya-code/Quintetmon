@echo off
rem Sets Quintetmon up on Windows: the virtual environment, its requirements, and a shortcut in the Startup folder so
rem the bot starts by itself when you log in. Double-click it (or run it again to repair). Needs Python 3.13 installed
rem from python.org with "Add python.exe to PATH" ticked. Your tokens stay in .env, which you create yourself.
setlocal
cd /d "%~dp0.."
if not exist pokebot (
    echo Run this from the bot's tools folder: pokebot was not found.
    pause & exit /b 1
)
where py >nul 2>nul && (set "PY=py -3.13") || (set "PY=python")
echo == Python
%PY% --version || (echo Python 3.13 is not installed: get it from python.org and tick "Add python.exe to PATH". & pause & exit /b 1)
if not exist .venv (
    echo == Creating the virtual environment
    %PY% -m venv .venv || (pause & exit /b 1)
)
echo == Installing the requirements
.venv\Scripts\python -m pip install -q --upgrade pip
.venv\Scripts\python -m pip install -q -r requirements.txt || (pause & exit /b 1)
echo == Start with Windows
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
> "%STARTUP%\Quintetmon.bat" echo @start "Quintetmon" /min "%CD%\tools\run_windows.bat"
if not exist .env echo Note: there is no .env yet. Create it (copy yours from the old host) before starting the bot.
echo.
echo Done. Start the bot now with tools\run_windows.bat - from now on it also starts by itself when you log in.
pause
