@echo off
rem Project Miku: set up her brain on NVIDIA Nemotron from brain\.env (NVIDIA_API_KEY, MIKU_LLM_MODEL; see .env.example).
rem Lists the Nemotron models your key can use; when MIKU_LLM_MODEL is set, tests it and selects it for her four roles.
rem Stop her first (Stop_ProjectMiku.bat). Output also goes to logs\miku_brain.log (the key is never written there).
cd /d "%~dp0.."
chcp 65001 >nul
call "%~dp0miku_env.bat"
if not exist logs mkdir logs
if not exist "envs\brain\Scripts\python.exe" (echo Run Setup_ProjectMiku.bat first. & pause & exit /b 1)
if not exist "brain\.env" copy ".env.example" "brain\.env" >nul
powershell -NoProfile -ExecutionPolicy Bypass -Command "& { $py = '.\envs\brain\Scripts\python.exe'; & $py -X utf8 scripts\miku_brain.py list; $m = Select-String -Path 'brain\.env' -Pattern '^MIKU_LLM_MODEL=\S'; if ($m) { & $py -X utf8 scripts\miku_brain.py test; if ($LASTEXITCODE -eq 0) { & $py -X utf8 scripts\miku_brain.py apply } } else { Write-Host '[miku-brain] Put MIKU_LLM_MODEL= in brain\.env (one of the ids above), then run this again.' } } 2>&1 | Tee-Object -FilePath 'logs\miku_brain.log'"
pause
