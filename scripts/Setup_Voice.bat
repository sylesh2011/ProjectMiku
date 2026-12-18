@echo off
rem Project Miku: download her voice server, the character's voice and Live2D model (about 5.5 GB), with every cache,
rem download and temp folder kept in this project's folder (not on C:). It shows the character's license and asks you
rem to type yes yourself. Run Setup_ProjectMiku.bat (or the core setup) first.
cd /d "%~dp0.."
chcp 65001 >nul
call "%~dp0miku_env.bat"
if not exist logs mkdir logs
if not exist "envs\brain\Scripts\python.exe" (echo Run Setup_ProjectMiku.bat first. & pause & exit /b 1)
"envs\brain\Scripts\python.exe" -X utf8 scripts\setup_tts.py
echo.
echo Finished with exit code %ERRORLEVEL%. You can close this window.
pause
