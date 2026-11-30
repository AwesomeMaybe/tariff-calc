@echo off
cd /d "%~dp0"
echo Watching for git changes...
:loop
git pull
timeout /t 15 /nobreak >nul
goto loop
