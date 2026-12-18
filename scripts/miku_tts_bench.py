"""Project Miku: how long her voice takes to make one sentence (the part of the voice loop after the brain).

    envs\\speech\\Scripts\\python.exe scripts\\miku_tts_bench.py [--runs 3]

Sends sentences of different lengths and emotions to her speech gateway's /api/tts_say (the same synthesis request a
conversation sends the voice server) and prints, for each, the time until the finished audio arrives, the length of the
audio, and the real-time factor (synthesis time / audio length: below 1 means faster than she speaks). Her voice makes
a whole sentence before sending it, so "time to first audio" of a reply = the brain's first sentence + this number
for that sentence: a short first sentence is the cheapest way to make her answer sooner. She must be running.
Results are appended to logs/miku_tts_bench.txt.
"""
import argparse
import json
import statistics
import time
from datetime import datetime
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
REPORT = ROOT / "logs" / "miku_tts_bench.txt"
LINES = [
    ("casual_playful", "Hmm, okay."),
    ("casual_playful", "Oh, you're back already, senpai?"),
    ("casual_happy", "I was in the middle of a ranked match, but fine, I can pause it for you."),
    ("casual_happy", "Okay, so first I beat the boss on my third try, then I fell off the same cliff twice, "
                     "and now I am never telling anyone about it."),
]


def say(text):
    print(text, flush=True)
    REPORT.parent.mkdir(exist_ok=True)
    with REPORT.open("a", encoding="utf-8") as f:
        f.write(text + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()
    try:
        port = json.loads((ROOT / "settings.json").read_text("utf-8-sig")).get("chat_port", 53000)
    except (OSError, ValueError):
        port = 53000
    base = f"http://127.0.0.1:{port}"
    say(f"\nProject Miku voice bench, {datetime.now():%Y-%m-%d %H:%M}")
    try:
        requests.get(base + "/health", timeout=5)
    except requests.RequestException as error:
        say(f"!! her speech gateway does not answer at {base} ({error}): start her first (Start_ProjectMiku.bat)")
        return 1
    for emotion, text in LINES:
        times, secs = [], 0.0
        for _ in range(args.runs):
            t0 = time.perf_counter()
            r = requests.post(base + "/api/tts_say", json={"text": text, "emotion": emotion},
                              headers={"Origin": base}, timeout=60)
            times.append(time.perf_counter() - t0)
            if r.status_code != 200:
                say(f"!! {r.status_code}: {r.text[:200]}")
                return 1
            secs = float(r.json().get("duration") or 0)
        best, med = min(times), statistics.median(times)
        say(f"  {len(text):>3} chars [{emotion}] audio {secs:.1f} s · made in {best:.2f}-{max(times):.2f} s "
            f"(median {med:.2f}, first call includes warm-up) · real-time factor {med / secs:.2f}" if secs else
            f"  {len(text):>3} chars: made in {best:.2f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
