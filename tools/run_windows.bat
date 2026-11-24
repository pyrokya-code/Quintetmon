@echo off
rem Runs Quintetmon and starts it again whenever it stops (a crash, or !reload after an update).
rem Close this window to stop the bot.
title Quintetmon
cd /d "%~dp0.."
:loop
.venv\Scripts\python -m pokebot
echo The bot stopped (code %ERRORLEVEL%). Starting it again in 5 seconds - close this window to stop it.
timeout /t 5 /nobreak >nul
goto loop
