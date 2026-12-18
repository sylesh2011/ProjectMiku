"""Project Miku: the audio bench. Video memory, speech recognition and the voice loop, measured on this PC.

    envs\\speech\\Scripts\\python.exe scripts\\miku_audio_bench.py vram-start   start logging nvidia-smi (logs/miku_vram.csv)
    envs\\speech\\Scripts\\python.exe scripts\\miku_audio_bench.py mark <name>  write a named moment into that log
    envs\\speech\\Scripts\\python.exe scripts\\miku_audio_bench.py run          the tests below, while she is running
    envs\\speech\\Scripts\\python.exe scripts\\miku_audio_bench.py vram-stop    stop logging and summarize

`run` makes test lines with Windows' own speech voices (System.Speech: English, plus Japanese / Chinese / Hindi / Tamil
when such a voice is installed), sends each to her speech recognition (POST /api/v1/asr) three times, then plays the
English line into the voice loop (scripts/miku_voice_test.py) three times and once with a barge-in. Results go to
logs/miku_audio_bench.txt and logs/miku_voice_test.jsonl. Close the Use page's connection first (power off).
"""
import csv
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
VRAM_CSV = LOGS / "miku_vram.csv"
VRAM_PID = LOGS / "miku_vram.pid"
MARKS = LOGS / "miku_vram_marks.csv"
REPORT = LOGS / "miku_audio_bench.txt"
WAVS = Path(os.environ.get("MIKU_CACHE_DIR") or ROOT / ".cache") / "miku_test"
LINES = {
    "en": ("en", "Hey Miku can you tell me what fun thing you did today"),
    "ja": ("ja", "ミクちゃん、今日は何をしていたの？"),
    "zh": ("zh", "未来，你今天做了什么？"),
    "hi": ("hi", "मिकू, आज तुमने क्या किया?"),
    "ta": ("ta", "மிகு, இன்று நீ என்ன செய்தாய்?"),
}


def say(text):
    print(text, flush=True)
    with REPORT.open("a", encoding="utf-8") as f:
        f.write(text + "\n")


def vram_start():
    LOGS.mkdir(exist_ok=True)
    out = VRAM_CSV.open("w", encoding="utf-8")
    proc = subprocess.Popen(["nvidia-smi", "--query-gpu=timestamp,memory.used,memory.total,utilization.gpu",
                             "--format=csv,noheader,nounits", "-lms", "500"], stdout=out, stderr=subprocess.DEVNULL,
                            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
    VRAM_PID.write_text(str(proc.pid))
    MARKS.write_text("time,mark\n", encoding="utf-8")
    mark("logging started")
    print(f"[miku-bench] logging video memory to {VRAM_CSV} (pid {proc.pid})")


def mark(name):
    with MARKS.open("a", encoding="utf-8") as f:
        f.write(f"{datetime.now().strftime('%Y/%m/%d %H:%M:%S.%f')[:-3]},{name}\n")


def read_vram():
    rows = []
    with VRAM_CSV.open(encoding="utf-8") as f:
        for row in csv.reader(f):
            try:
                ts = datetime.strptime(row[0].strip(), "%Y/%m/%d %H:%M:%S.%f")
                rows.append((ts, int(row[1]), int(row[2]), int(row[3])))
            except (ValueError, IndexError):
                continue
    return rows


def vram_stop():
    try:
        pid = int(VRAM_PID.read_text())
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True) if os.name == "nt" else os.kill(pid, 15)
    except (OSError, ValueError):
        pass
    mark("logging stopped")
    rows = read_vram()
    if not rows:
        say("[miku-bench] !! no nvidia-smi samples")
        return
    marks = []
    with MARKS.open(encoding="utf-8") as f:
        for row in list(csv.reader(f))[1:]:
            try:
                marks.append((datetime.strptime(row[0], "%Y/%m/%d %H:%M:%S.%f"), row[1]))
            except (ValueError, IndexError):
                continue
    total = rows[0][2]
    say(f"\n[miku-bench] video memory ({len(rows)} samples, card has {total} MiB)")
    for (start, name), (end, _) in zip(marks, marks[1:] + [(rows[-1][0], "")]):
        inside = [r for r in rows if start <= r[0] <= end]
        if inside:
            used = [r[1] for r in inside]
            util = [r[3] for r in inside]
            say(f"  {name:<28} used {min(used):>5}–{max(used):>5} MiB (median {sorted(used)[len(used) // 2]:>5})"
                f" · GPU busy up to {max(util)}%")


def make_wavs():
    """Test lines from Windows' installed speech voices; returns {language: wav}."""
    WAVS.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        return {p.stem: p for p in WAVS.glob("*.wav")}
    made = {}
    for lang, (culture, text) in LINES.items():
        wav = WAVS / f"{lang}.wav"
        script = (
            "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$v = $s.GetInstalledVoices() | Where-Object {{ $_.Enabled -and $_.VoiceInfo.Culture.Name -like '{culture}*' }} "
            "| Select-Object -First 1; if (-not $v) { exit 3 }; $s.SelectVoice($v.VoiceInfo.Name); "
            f"$s.SetOutputToWaveFile('{wav}'); $s.Speak([IO.File]::ReadAllText('{WAVS / (lang + '.txt')}', "
            "[Text.Encoding]::UTF8)); $s.Dispose(); Write-Output $v.VoiceInfo.Name")
        (WAVS / f"{lang}.txt").write_text(text, encoding="utf-8")
        p = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True)
        if p.returncode == 0 and wav.is_file():
            made[lang] = wav
            say(f"  test line {lang}: {p.stdout.strip()} → {text}")
        else:
            say(f"  test line {lang}: no Windows voice for this language installed (skipped)")
    return made


def run():
    try:
        port = json.loads((ROOT / "settings.json").read_text("utf-8-sig")).get("chat_port", 53000)
    except (OSError, ValueError):
        port = 53000
    REPORT.write_text(f"Project Miku audio bench, {datetime.now():%Y-%m-%d %H:%M}\n", encoding="utf-8")
    import requests
    try:
        health = requests.get(f"http://127.0.0.1:{port}/health", timeout=5).json()
        say(f"[miku-bench] speech gateway: {json.dumps({k: health.get(k) for k in ('device', 'cuda_available', 'gpu_name')})}")
    except Exception as error:      # noqa: BLE001
        say(f"[miku-bench] !! her speech gateway does not answer at port {port} ({error}): start her first")
        return 1
    wavs = make_wavs()
    say("\n[miku-bench] speech recognition (POST /api/v1/asr; 3 calls each, the first may include warm-up)")
    mark("speech recognition")
    for lang, wav in wavs.items():
        times, text = [], ""
        for _ in range(3):
            with wav.open("rb") as f:
                t0 = time.perf_counter()
                r = requests.post(f"http://127.0.0.1:{port}/api/v1/asr", files={"files": (wav.name, f, "audio/wav")},
                                  data={"lang": "auto"}, timeout=120)
                times.append(time.perf_counter() - t0)
            res = r.json().get("result") or [{}]
            text, raw = res[0].get("text", ""), res[0].get("raw_text", "")
        tag = raw[:24] if raw else ""
        say(f"  {lang}: {min(times) * 1000:.0f}–{max(times) * 1000:.0f} ms · detected {tag!r} · heard {text!r}")
    mark("idle (connected)")
    time.sleep(5)
    if "en" not in wavs:
        say("[miku-bench] !! no English test line: the voice loop test needs one")
        return 1
    sys.path.insert(0, str(ROOT / "scripts"))
    import miku_voice_test
    say("\n[miku-bench] voice loop: end of my speech → her first audio (3 runs)")
    mark("voice loop (listen+talk)")
    miku_voice_test.main(["--wav", str(wavs["en"]), "--runs", "3"])
    say("\n[miku-bench] barge-in: speaking again one second into her answer")
    mark("barge-in")
    miku_voice_test.main(["--wav", str(wavs["en"]), "--barge-in"])
    mark("after tests")
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("vram-start", "vram-stop", "mark", "run"):
        print(__doc__)
        return 2
    if argv[0] == "vram-start":
        vram_start()
    elif argv[0] == "vram-stop":
        vram_stop()
    elif argv[0] == "mark":
        mark(" ".join(argv[1:]) or "mark")
    else:
        return run()
    return 0


if __name__ == "__main__":
    sys.exit(main())
