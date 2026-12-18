# Her eyes on a second computer (a Mac with Apple silicon)

The camera stays on the PC. The Mac only reads the pictures, so the PC's graphics card is not used for it.
Both directions go through one SSH connection; the camera service and the speech gateway keep answering
this computer only.

## On the Mac

1. System Settings → General → Sharing → **Remote Login** on.
2. Add the PC's public key to `~/.ssh/authorized_keys`.
3. Copy `vision/` and `scripts/` into `~/miku-vision`, then install:

   ```sh
   cd ~/miku-vision
   uv venv --python 3.12 envs/vision
   uv pip install --python envs/vision/bin/python torch==2.10.0 torchvision==0.25.0 -r vision/requirements.txt
   HF_HOME="$PWD/hf" envs/vision/bin/python vision/vlm_service.py --download --model qwen3-vl-2b
   ```

4. Save as `~/miku-vision/run.sh`:

   ```sh
   cd "$HOME/miku-vision" || exit 1
   pkill -f 'vision/vlm_service.py' && sleep 1
   export HF_HOME="$PWD/hf" HF_HUB_OFFLINE=1 MIKU_VLM_PATCHES=384   # sharper than the default 128
   exec envs/vision/bin/python -u vision/vlm_service.py --port 8014 --model qwen3-vl-2b --device mps \
       --feed-url ws://127.0.0.1:53000/ws/vlm_feed --max-tokens 90 --change-threshold 2
   ```

## On the PC (`settings.json`)

Leave `"vision": {"enabled": false}` as it is, and add:

```json
"vision_url": "http://127.0.0.1:8014",
"services": {
  "eyes": {
    "command": ["C:\\Windows\\System32\\OpenSSH\\ssh.exe", "-tt", "-i", "C:\\Users\\you\\.ssh\\your_key",
                "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes", "-o", "ServerAliveInterval=30",
                "-L", "8014:127.0.0.1:8014", "-R", "53000:127.0.0.1:53000",
                "you@your-mac.local", "bash miku-vision/run.sh"],
    "health": "http://127.0.0.1:8014/api/health",
    "timeout_s": 180
  }
}
```

(Put `"eyes"` next to the entries already in `"services"`.)
