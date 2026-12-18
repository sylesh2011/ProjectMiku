"""Project Miku: gather what the Windows installer carries into a staging folder.

    envs\\brain\\Scripts\\python.exe installer\\pack.py --list     sizes and the privacy scan, nothing written
    envs\\brain\\Scripts\\python.exe installer\\pack.py            make the staging folder (D:\\miku-installer\\stage)

Only what is listed here goes in: the files git tracks, and the folders in EXTRA_DIRS (her environments, voice and
looks). API keys, memories, chats, settings and logs of this PC are not listed, so they cannot slip in. settings.json,
brain\\.env and the four pyvenv.cfg files are written fresh. The result is scanned for this PC's secrets before it is
handed to the installer.

The staging folder holds real copies (about 20 GB). Never make them hard links: a linked file counts two names, and
her voice engine (NLTK) then refuses to read the original.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MARKER = ".miku-stage"                      # only a folder that carries this is ever deleted
EXTRA_DIRS = ("envs/brain", "envs/speech", "envs/embed", "vendor/tts-engine", "speech/models",
              "avatar/models/Miku", "avatar/models/MikuCasual", "avatar/models/Host", "avatar/stage",
              ".cache/huggingface")
VENVS = ("envs/brain", "envs/speech", "envs/embed", "vendor/tts-engine/.venv")
SKIP_PREFIXES = ("tests/", ".github/", "vendor/tts-engine/cache/", "vendor/tts-engine/downloads/",
                 "vendor/tts-engine/GPT-SoVITS/TEMP/", "vendor/tts-engine/GPT-SoVITS/logs/",
                 "vendor/tts-engine/GPT-SoVITS/output/", "vendor/tts-engine/GPT-SoVITS/.git/")
GENERATED = ("settings.json", "brain/.env") + tuple(v + "/pyvenv.cfg" for v in VENVS)
NVAPI = re.compile(rb"nvapi-[A-Za-z0-9_-]{20,}")
SCAN_LIMIT = 8 * 1024 * 1024                # bigger files are model weights and libraries


def wanted(rel: str) -> bool:
    """Whether a file (path from her folder, forward slashes) may be packed as it is."""
    parts = rel.split("/")
    if "__pycache__" in parts or rel.endswith(".pyc") or rel in GENERATED:
        return False
    if parts[-1].endswith("openamika-verified.json"):     # download bookkeeping, full of this PC's paths
        return False
    if parts[-1] == ".env" or parts[-1].endswith(".env"):
        return False
    return not rel.startswith(SKIP_PREFIXES)


def collect(root: Path, tracked) -> list:
    files = {rel for rel in tracked if wanted(rel) and (root / rel).is_file()}
    for extra in EXTRA_DIRS:
        for folder, _dirs, names in os.walk(root / extra):
            for name in names:
                rel = Path(folder, name).relative_to(root).as_posix()
                if wanted(rel):
                    files.add(rel)
    return sorted(files)


def tracked_files(root: Path) -> list:
    out = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, check=True).stdout
    return [name for name in out.decode("utf-8").split("\0") if name]


def env_values(path: Path) -> dict:
    out = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            name, sep, value = line.strip().partition("=")
            if sep and not name.startswith("#"):
                out[name.strip()] = value.strip().strip("\"'")
    return out


def secrets_of(root: Path) -> list:
    """What must appear in no packed file: the keys of this PC, and how it reaches the owner's other computer."""
    found = [value for name, value in env_values(root / "brain" / ".env").items()
             if re.search(r"KEY|TOKEN|SECRET", name) and len(value) >= 8]
    email = subprocess.run(["git", "-C", str(root), "config", "user.email"], capture_output=True).stdout.decode().strip()
    if "@" in email and not email.endswith((".invalid", ".local", "noreply.github.com")):
        found.append(email)
    try:
        eyes = json.loads((root / "settings.json").read_text(encoding="utf-8-sig"))["services"]["eyes"]["command"]
        found += [str(part) for part in eyes if "@" in str(part) or "\\.ssh\\" in str(part)]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return found


def scan(root: Path, files, secrets) -> list:
    """The files that carry one of the secrets (or anything shaped like an NVIDIA key)."""
    needles = [s.encode("utf-8") for s in secrets]
    bad = []
    for rel in files:
        path = root / rel
        if path.stat().st_size > SCAN_LIMIT:
            continue
        data = path.read_bytes()
        if any(n in data for n in needles) or (b"nvapi-" in data and NVAPI.search(data)
                                                and not rel.startswith("tests/")):
            bad.append(rel)
    return bad


def fresh_files(root: Path) -> dict:
    """The files written for the person who installs her: their own settings, no key, no path of this PC."""
    settings = json.loads((root / "settings.example.json").read_text(encoding="utf-8-sig"))
    settings.update(language="en", avatar_model="Miku")
    model = env_values(root / "brain" / ".env").get("MIKU_LLM_MODEL", "")       # a model id, not a secret
    env = (root / ".env.example").read_text(encoding="utf-8-sig")
    env = re.sub(r"(?m)^MIKU_LLM_MODEL=.*$", lambda _: "MIKU_LLM_MODEL=" + model, env)
    out = {"settings.json": json.dumps(settings, indent=2, ensure_ascii=False) + "\n", "brain/.env": env}
    for venv in VENVS:
        if (root / venv / "pyvenv.cfg").is_file():
            # finish.py points these at the Python the installer brings
            out[venv + "/pyvenv.cfg"] = "home = .\ninclude-system-site-packages = false\n"
    return out


def stage(root: Path, out: Path, files) -> None:
    if out.exists():
        if not (out / MARKER).is_file():
            raise SystemExit(f"{out} exists and was not made by this script: remove it yourself or use --out")
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / MARKER).write_text("made by installer/pack.py\n", encoding="utf-8")
    for rel in files:
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(root / rel, target)
    for rel, text in fresh_files(root).items():
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT.parent / "miku-installer" / "stage")
    ap.add_argument("--list", action="store_true", help="show sizes and run the privacy scan; write nothing")
    args = ap.parse_args(argv)
    missing = [d for d in EXTRA_DIRS if not (ROOT / d).is_dir()]
    if missing:
        print("Missing, set her up first:", ", ".join(missing))
        return 1
    files = collect(ROOT, tracked_files(ROOT))
    sizes = {}
    for rel in files:
        top = next((d for d in EXTRA_DIRS if rel.startswith(d + "/")), "her own files")
        sizes[top] = sizes.get(top, 0) + (ROOT / rel).stat().st_size
    for name, size in sorted(sizes.items(), key=lambda item: -item[1]):
        print(f"{size / 2**30:8.2f} GB  {name}")
    print(f"{sum(sizes.values()) / 2**30:8.2f} GB  total, {len(files)} files")
    bad = scan(ROOT, files, secrets_of(ROOT))
    bad += [rel for rel, text in fresh_files(ROOT).items()
            if NVAPI.search(text.encode()) or any(s in text for s in secrets_of(ROOT))]
    if bad:
        print("STOPPED: these files carry a key or a private address of this PC:")
        print("\n".join("  " + rel for rel in bad[:40]))
        return 2
    print("Privacy scan: no key and no private address found.")
    if not args.list:
        stage(ROOT, args.out, files)
        print("Staged in", args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
