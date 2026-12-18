@echo off
rem Project Miku: keep every cache and temp folder inside this project's folder (on D:\ when the project is there),
rem so nothing large lands on C:. Called by Setup_ProjectMiku.bat, Start_ProjectMiku.bat and Update_ProjectMiku.bat.
rem Set MIKU_CACHE_DIR before calling this to use another folder. A variable you already set yourself (HF_HOME and
rem the rest) is kept, except TEMP and TMP, which always move here.
for %%I in ("%~dp0..") do set "MIKU_ROOT=%%~fI"
if not defined MIKU_CACHE_DIR set "MIKU_CACHE_DIR=%MIKU_ROOT%\.cache"
if not exist "%MIKU_CACHE_DIR%\tmp" mkdir "%MIKU_CACHE_DIR%\tmp"
set "TEMP=%MIKU_CACHE_DIR%\tmp"
set "TMP=%MIKU_CACHE_DIR%\tmp"
if not defined HF_HOME set "HF_HOME=%MIKU_CACHE_DIR%\huggingface"
if not defined PIP_CACHE_DIR set "PIP_CACHE_DIR=%MIKU_CACHE_DIR%\pip"
if not defined TORCH_HOME set "TORCH_HOME=%MIKU_CACHE_DIR%\torch"
if not defined MODELSCOPE_CACHE set "MODELSCOPE_CACHE=%MIKU_CACHE_DIR%\modelscope"
if not defined XDG_CACHE_HOME set "XDG_CACHE_HOME=%MIKU_CACHE_DIR%"
if not defined UV_CACHE_DIR set "UV_CACHE_DIR=%MIKU_CACHE_DIR%\uv"
if not defined CUDA_CACHE_PATH set "CUDA_CACHE_PATH=%MIKU_CACHE_DIR%\nv_compute"
if not defined TRITON_CACHE_DIR set "TRITON_CACHE_DIR=%MIKU_CACHE_DIR%\triton"
if not defined NUMBA_CACHE_DIR set "NUMBA_CACHE_DIR=%MIKU_CACHE_DIR%\numba"
if not defined MPLCONFIGDIR set "MPLCONFIGDIR=%MIKU_CACHE_DIR%\matplotlib"
exit /b 0
