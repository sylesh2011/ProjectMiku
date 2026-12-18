# Installers

Offline installers for giving Project Miku to another computer. "Offline" means installing needs no downloads; talking
to her still needs internet, because her brain runs on NVIDIA's servers with each person's own API key.

## Windows app

The other computer needs: 64-bit Windows 10 or 11, an NVIDIA card with about 8 GB, its driver, and roughly 25 GB free.

1. `envs\brain\Scripts\python.exe installer\pack.py --list` shows what would be packed and runs the privacy scan.
2. `envs\brain\Scripts\python.exe installer\pack.py` copies them into `D:\miku-installer\stage` (about 20 GB; delete
   it after compiling).
3. Put these in `D:\miku-installer\tools\`:
   - `python\` — a portable CPython 3.12 (python-build-standalone, `install_only`, x86_64 Windows)
   - `vc_redist.x64.exe` — Microsoft Visual C++ Redistributable
4. Compile with Inno Setup 6.3 or newer: `ISCC.exe installer\miku.iss`.
5. Copy every `ProjectMiku-Setup*` file from `D:\miku-installer\out` to one folder on a USB drive.

Never packed: your API key, `settings.json`, memories, chats, logs. Her voice and model are packed: share the
installer only as far as the permission for them reaches.

Not yet built: the installers for her eyes on a second computer (Mac and Windows).
