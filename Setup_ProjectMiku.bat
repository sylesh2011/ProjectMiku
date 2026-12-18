@echo off
rem Project Miku setup for Windows, with every cache, download and temp folder kept in this folder (.cache\), so
rem nothing large lands on C:. Runs, in order:
rem   1. scripts\setup_windows.ps1 --vision off   (brain, speech recognition, memory; no camera eyes in this phase)
rem   2. scripts\setup_tts.py                      (the voice server; the character's voice and Live2D model ask you
rem                                                 to accept their own license: type yes yourself)
rem   3. launch.py --check                         (what works, what to fix)
rem The output of steps 1 and 3 also goes to logs\miku_setup_core.log and logs\miku_check.log.
cd /d "%~dp0"
chcp 65001 >nul
call "%~dp0scripts\miku_env.bat"
if not exist logs mkdir logs
echo [miku] caches, downloads and temp go to %MIKU_CACHE_DIR%
echo.
echo [miku] step 1 of 3: brain, speech recognition and memory (15 to 60 minutes)
powershell -NoProfile -ExecutionPolicy Bypass -Command "& '.\scripts\setup_windows.ps1' --vision off --no-token-prompt 2>&1 | Tee-Object -FilePath 'logs\miku_setup_core.log'"
if not exist "envs\brain\Scripts\python.exe" (
    echo [miku] step 1 did not finish: read the lines above or logs\miku_setup_core.log, then run this file again.
    pause
    exit /b 1
)
echo.
echo [miku] step 2 of 3: the voice server, the character's voice and Live2D model (10 to 30 minutes)
"envs\brain\Scripts\python.exe" -X utf8 scripts\setup_tts.py
echo.
echo [miku] step 3 of 3: checking everything (starts nothing)
powershell -NoProfile -ExecutionPolicy Bypass -Command "& '.\envs\brain\Scripts\python.exe' -X utf8 launch.py --check 2>&1 | Tee-Object -FilePath 'logs\miku_check.log'"
echo.
echo [miku] Done. Start Project Miku with Start_ProjectMiku.bat.
pause
