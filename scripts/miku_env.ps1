# Project Miku: the PowerShell twin of scripts\miku_env.bat. Dot-source it (. .\scripts\miku_env.ps1) to keep every
# cache and temp folder inside this project's folder in the current window.
$MikuRoot = Split-Path -Parent $PSScriptRoot
if (-not $env:MIKU_CACHE_DIR) { $env:MIKU_CACHE_DIR = Join-Path $MikuRoot '.cache' }
$tmp = Join-Path $env:MIKU_CACHE_DIR 'tmp'
New-Item -ItemType Directory -Force -Path $tmp | Out-Null
$env:TEMP = $tmp
$env:TMP = $tmp
$defaults = [ordered]@{
    HF_HOME = 'huggingface'; PIP_CACHE_DIR = 'pip'; TORCH_HOME = 'torch'; MODELSCOPE_CACHE = 'modelscope';
    XDG_CACHE_HOME = ''; UV_CACHE_DIR = 'uv'; CUDA_CACHE_PATH = 'nv_compute'; TRITON_CACHE_DIR = 'triton';
    NUMBA_CACHE_DIR = 'numba'; MPLCONFIGDIR = 'matplotlib'
}
foreach ($name in $defaults.Keys) {
    if (-not [Environment]::GetEnvironmentVariable($name)) {
        $value = if ($defaults[$name]) { Join-Path $env:MIKU_CACHE_DIR $defaults[$name] } else { $env:MIKU_CACHE_DIR }
        [Environment]::SetEnvironmentVariable($name, $value, 'Process')
    }
}
