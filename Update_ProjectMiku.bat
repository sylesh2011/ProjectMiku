@echo off
rem Updates Project Miku and keeps her memory: a backup zip of memory_f, brain\memories and your settings goes into
rem backups\ first, then git pulls the update and the setup installs what changed (scripts\update_projectmiku.ps1).
rem Stop her first (Stop_ProjectMiku.bat). A ZIP folder (not a git clone) gets the steps to update it by hand.
rem Project Miku: caches and temp stay in this folder (scripts\miku_env.bat)
call "%~dp0scripts\miku_env.bat"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\update_projectmiku.ps1" %*
pause
