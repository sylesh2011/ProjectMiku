"""Project Miku: what the installer does on the new computer, and the "Set API key" shortcut.

    python\\python.exe installer\\finish.py setup     point her environments at the Python beside them
    python\\python.exe installer\\finish.py key       ask for your NVIDIA API key and use it

Run from her folder. Nothing is downloaded.
"""
import getpass
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENVS = ("envs/brain", "envs/speech", "envs/embed", "vendor/tts-engine/.venv")
BRAIN = ROOT / "envs" / "brain" / "Scripts" / "python.exe"
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def run(command) -> None:
    subprocess.run([str(part) for part in command], cwd=ROOT, check=True)


def use_key() -> None:
    """Write the config files her brain needs and select the models, with the key already in brain\\.env."""
    import miku_brain
    env = miku_brain.read_env()
    if not env.get("NVIDIA_API_KEY"):
        print("No API key yet: use the \"Set API key\" shortcut in the Start menu before talking to her.")
        return
    run([BRAIN, "-X", "utf8", ROOT / "scripts" / "miku_brain.py", "apply"])


def setup() -> None:
    if sys.version_info[:2] != (3, 12):       # the packed libraries are built for 3.12 only
        raise SystemExit(f"Her environments need Python 3.12, not {sys.version.split()[0]}. Nothing was changed.")
    for venv in VENVS:
        # rewrites pyvenv.cfg and Scripts\python.exe for this computer; the installed packages stay
        run([sys.executable, "-m", "venv", "--upgrade", "--without-pip", ROOT / venv])
        run([ROOT / venv / "Scripts" / "python.exe", "-c", "import sys"])
    import launch
    launch.seed_personal_config(ROOT)
    use_key()


def ask_key() -> None:
    import miku_brain
    print("Your NVIDIA API key (free at build.nvidia.com). It is stored only on this computer, in brain\\.env.")
    key = getpass.getpass("Paste it and press Enter (it stays hidden): ").strip()
    if not miku_brain.KEY_RE.fullmatch(key):
        raise SystemExit("That does not look like a key: no spaces or quotes. Nothing was changed.")
    miku_brain.set_env_value("NVIDIA_API_KEY", key)
    use_key()
    print("Done. Start her again with the \"Start Project Miku\" shortcut.")


if __name__ == "__main__":
    command = sys.argv[1:] or ["setup"]
    try:
        {"setup": setup, "key": ask_key}[command[0]]()
    except subprocess.CalledProcessError as error:
        print(f"A step failed (exit code {error.returncode}). See the lines above.")
        code = 1
    except SystemExit as stop:
        print(stop)
        code = 1
    else:
        code = 0
    if command[0] == "key":
        input("Press Enter to close.")
    sys.exit(code)
