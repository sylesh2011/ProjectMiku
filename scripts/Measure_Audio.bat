@echo off
rem Project Miku: measure video memory, speech recognition and the voice loop on this PC.
rem Stop her first (Stop_ProjectMiku.bat). This file starts her, waits until she is up, runs scripts\miku_audio_bench.py
rem and leaves her running. Do not press the power button on her page while it runs.
rem Results: logs\miku_audio_bench.txt, logs\miku_voice_test.jsonl, logs\miku_vram.csv.
cd /d "%~dp0.."
chcp 65001 >nul
call "%~dp0miku_env.bat"
set "PY=envs\speech\Scripts\python.exe"
if not exist "%PY%" (
    echo The speech environment is missing: run Setup_ProjectMiku.bat first.
    pause
    exit /b 1
)
"%PY%" -X utf8 scripts\miku_audio_bench.py vram-start
"%PY%" -X utf8 scripts\miku_audio_bench.py mark "desktop only (before start)"
ping -n 9 127.0.0.1 >nul
"%PY%" -X utf8 scripts\miku_audio_bench.py mark "starting (services loading)"
call "%~dp0..\Start_ProjectMiku.bat"
echo Waiting for her speech gateway...
powershell -NoProfile -Command "$p=(Get-Content settings.json -Raw | ConvertFrom-Json).chat_port; for($i=0;$i -lt 300;$i++){ try { Invoke-RestMethod ('http://127.0.0.1:'+$p+'/health') -TimeoutSec 2 | Out-Null; exit 0 } catch { Start-Sleep 2 } }; exit 1"
if errorlevel 1 (
    echo She did not come up in 10 minutes: read logs\launcher.log
    "%PY%" -X utf8 scripts\miku_audio_bench.py vram-stop
    pause
    exit /b 1
)
ping -n 21 127.0.0.1 >nul
"%PY%" -X utf8 scripts\miku_audio_bench.py mark "idle (all loaded)"
ping -n 16 127.0.0.1 >nul
"%PY%" -X utf8 scripts\miku_audio_bench.py run
"%PY%" -X utf8 scripts\miku_audio_bench.py vram-stop
echo.
echo Done: logs\miku_audio_bench.txt
pause
