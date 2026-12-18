"""Project Miku: measure her voice loop without a person at the microphone.

Plays a recorded line (a WAV file) into her dialog socket the way the Use page streams the microphone (16 kHz mono
PCM16 in 32 ms frames, in real time), then keeps sending silence, and times what comes back:

    end of speech → commit (speech recognition final) → ai_begin → first surface line → first audio (tts_audio)

"first audio" is when her first sentence's audio arrives here; the page would start playing it at that moment. The
gateway's own number for the same span (round_summary.latency_to_surface_ms of its ai_timeline) is printed too.
It acknowledges each clip as the page does (tts_playing, then tts_finished after the clip's length), so the turn
runs as with a person listening. With --barge-in it plays the line again one second into her answer and reports
whether she stopped (stop_audio) and heard the new line.

Close the Use page's connection first (power button off, or close the tab): she talks to one page at a time.
Run with her speech environment, from her folder, while she is running:

    envs\\speech\\Scripts\\python.exe scripts\\miku_voice_test.py --wav tests\\audio\\hello_en.wav --runs 3
    envs\\speech\\Scripts\\python.exe scripts\\miku_voice_test.py --wav tests\\audio\\hello_en.wav --barge-in

Results are printed and appended to logs/miku_voice_test.jsonl. The WAV may be any rate and channel count.
"""
import argparse
import asyncio
import base64
import json
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import wave

ROOT = Path(__file__).resolve().parent.parent
RATE = 16000
FRAME = 512
FRAME_S = FRAME / RATE


def load_pcm(path):
    with wave.open(str(path), "rb") as w:   # 16-bit PCM WAV, any rate and channel count (no extra packages)
        if w.getsampwidth() != 2:
            raise SystemExit(f"{path}: needs a 16-bit PCM WAV (this one has {8 * w.getsampwidth()}-bit samples)")
        rate, channels = w.getframerate(), w.getnchannels()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    audio = raw.reshape(-1, channels).mean(axis=1)
    if rate != RATE:
        n = int(round(len(audio) * RATE / rate))
        audio = np.interp(np.linspace(0, len(audio) - 1, n), np.arange(len(audio)), audio).astype(np.float32)
    audio = np.clip(audio, -1, 1)
    loud = np.flatnonzero(np.abs(audio) > 0.015)
    if loud.size:           # cut the trailing silence, so "end of speech" is when the words stop, not the file
        audio = audio[:loud[-1] + int(0.04 * RATE)]
    pcm = (audio * 32767).astype("<i2").tobytes()
    pad = (-len(pcm)) % (FRAME * 2)
    return pcm + b"\0" * pad


async def stream(ws, pcm, t_ref):
    """Send pcm in real time; returns the moment the last frame went out."""
    start = time.perf_counter()
    for i in range(0, len(pcm), FRAME * 2):
        await ws.send_bytes(pcm[i:i + FRAME * 2])
        due = start + (i // (FRAME * 2) + 1) * FRAME_S
        await asyncio.sleep(max(0.0, due - time.perf_counter()))
    return time.perf_counter()


async def one_turn(url, pcm, barge_in, wait_s):
    import aiohttp
    silence = b"\0" * (FRAME * 2)
    out = {"events": []}
    async with aiohttp.ClientSession() as http:
        async with http.ws_connect(url, max_msg_size=64 * 1024 * 1024) as ws:
            ready = json.loads((await ws.receive(timeout=30)).data)
            if ready.get("type") != "ready":
                raise RuntimeError(f"no ready from {url}: {ready}")
            if not ready.get("brain") or not ready.get("tts"):
                print(f"  !! brain connected: {ready.get('brain')}, voice server connected: {ready.get('tts')}")
            await ws.send_str(json.dumps({"type": "hello", "sample_rate": RATE, "source_rate": RATE}))
            marks = {}
            done = asyncio.Event()
            barge = {"sent": None, "stopped": None, "second_commit": None}

            async def ack(msg):
                await ws.send_str(json.dumps({"type": "tts_playing", "turn_id": msg.get("turn_id"), "idx": msg.get("idx")}))
                await asyncio.sleep(float(msg.get("audio_duration") or 0))
                if not ws.closed:
                    await ws.send_str(json.dumps({"type": "tts_finished", "turn_id": msg.get("turn_id"),
                                                  "idx": msg.get("idx")}))

            async def reader():
                async for raw in ws:
                    if raw.type != aiohttp.WSMsgType.TEXT:
                        continue
                    msg = json.loads(raw.data)
                    kind, now = msg.get("type"), time.perf_counter()
                    out["events"].append((round(now - marks.get("speech_end", now), 3), kind))
                    if kind == "commit" and msg.get("text"):
                        if "commit" not in marks:
                            marks["commit"], out["heard"] = now, msg.get("text")
                        elif barge["sent"] and barge["second_commit"] is None:
                            barge["second_commit"] = msg.get("text")
                    elif kind == "ai_begin":
                        marks.setdefault("ai_begin", now)
                    elif kind == "ai_surface_chunk":
                        marks.setdefault("surface_chunk", now)
                    elif kind == "ai_deep_chunk":
                        marks.setdefault("deep_chunk", now)
                    elif kind == "tts_audio":
                        if "first_audio" not in marks:
                            marks["first_audio"] = now
                            out["first_sentence"] = msg.get("text")
                        out.setdefault("sentences", []).append({"t": round(now - marks["speech_end"], 3),
                                                                "kind": msg.get("kind"), "text": msg.get("text"),
                                                                "seconds": msg.get("audio_duration"),
                                                                "bytes": len(base64.b64decode(msg.get("audio_b64") or ""))})
                        asyncio.create_task(ack(msg))
                    elif kind in ("speech_start", "stop_audio") and barge["sent"] and barge["stopped"] is None:
                        # the page stops her voice on speech_start: the gateway sends it once your voice passed its gate
                        barge["stopped"] = now
                    elif kind == "ai_timeline":
                        summary = msg.get("round_summary") or {}
                        if summary.get("latency_to_surface_ms") is not None:
                            out.setdefault("gateway_latency_ms", summary["latency_to_surface_ms"])
                    elif kind in ("ai_error", "tts_error"):
                        out.setdefault("errors", []).append(msg.get("message") or msg.get("error"))
                    elif kind == "ai_end" and not barge["sent"]:
                        marks["end"] = now
                        if not barge_in:    # (with --barge-in her audio is still playing: speak over it first)
                            done.set()

            task = asyncio.create_task(reader())
            await asyncio.sleep(0.5)
            marks["speech_end"] = await stream(ws, pcm, None)
            deadline = time.perf_counter() + wait_s
            while time.perf_counter() < deadline and not done.is_set():
                if barge_in and barge["sent"] is None and "first_audio" in marks \
                        and time.perf_counter() - marks["first_audio"] >= 1.0:
                    barge["sent"] = time.perf_counter()
                    await stream(ws, pcm, None)
                    barge["sent_end"] = time.perf_counter()
                if barge["sent"] and barge["second_commit"] is not None and time.perf_counter() - barge["sent_end"] > 8:
                    break
                await ws.send_bytes(silence)
                await asyncio.sleep(FRAME_S)
            task.cancel()
            await ws.close()
    t0 = marks.get("speech_end")
    rel = lambda name: round(marks[name] - t0, 3) if name in marks and t0 else None
    out.update({"commit_s": rel("commit"), "ai_begin_s": rel("ai_begin"), "surface_text_s": rel("surface_chunk"),
                "deep_text_s": rel("deep_chunk"), "first_audio_s": rel("first_audio"), "end_s": rel("end")})
    if barge_in:
        out["barge_in"] = {"sent_after_first_audio_s": round(barge["sent"] - marks["first_audio"], 3) if barge["sent"] else None,
                           "stopped": barge["stopped"] is not None,
                           "stop_after_s": round(barge["stopped"] - barge["sent"], 3) if barge["stopped"] else None,
                           "heard_second_line": barge["second_commit"]}
    del out["events"]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--wav", required=True, type=Path)
    ap.add_argument("--url", default=None, help="default: ws://127.0.0.1:<chat_port>/ws/dialog from settings.json")
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--barge-in", action="store_true")
    ap.add_argument("--wait", type=float, default=45.0, help="seconds to wait for her answer to end")
    args = ap.parse_args(argv)
    url = args.url
    if not url:
        try:
            port = json.loads((ROOT / "settings.json").read_text("utf-8-sig")).get("chat_port", 53000)
        except (OSError, ValueError):
            port = 53000
        url = f"ws://127.0.0.1:{port}/ws/dialog"
    if not args.wav.is_file():
        print(f"[miku-voice] !! {args.wav} not found")
        return 1
    pcm = load_pcm(args.wav)
    print(f"[miku-voice] {args.wav.name}: {len(pcm) / 2 / RATE:.2f} s of speech → {url}")
    results = []
    log = ROOT / "logs" / "miku_voice_test.jsonl"
    log.parent.mkdir(exist_ok=True)
    for run in range(1, args.runs + 1):
        try:
            res = asyncio.run(one_turn(url, pcm, args.barge_in, args.wait))
        except Exception as error:      # noqa: BLE001 - reported in words
            text = str(error)
            if "Cannot connect" in text or "Connect call failed" in text:
                text = f"nothing answers at {url}: start her first (Start_ProjectMiku.bat)"
            elif "1008" in text or "another tab" in text:
                text = "her page holds the conversation: switch its power off (or close the tab) and run this again"
            print(f"[miku-voice] run {run}: !! {text}")
            return 1
        res.update({"run": run, "wav": args.wav.name, "at": time.strftime("%Y-%m-%d %H:%M:%S")})
        results.append(res)
        with log.open("a", encoding="utf-8") as f:
            f.write(json.dumps(res, ensure_ascii=False) + "\n")
        print(f"[miku-voice] run {run}: heard {res.get('heard')!r}")
        print(f"    end of speech → commit {res['commit_s']} s · ai_begin {res['ai_begin_s']} s · surface text "
              f"{res['surface_text_s']} s · FIRST AUDIO {res['first_audio_s']} s (gateway: "
              f"{res.get('gateway_latency_ms')} ms) · deep text {res['deep_text_s']} s · end {res['end_s']} s")
        if res.get("first_sentence"):
            print(f"    first sentence: {res['first_sentence']!r}")
        for problem in res.get("errors") or []:
            print(f"    !! {problem}")
        if "barge_in" in res:
            print(f"    barge-in: {res['barge_in']}")
        time.sleep(2)
    firsts = [r["first_audio_s"] for r in results if r.get("first_audio_s") is not None]
    if len(firsts) > 1:
        print(f"[miku-voice] first audio over {len(firsts)} runs: median {statistics.median(firsts):.2f} s, "
              f"min {min(firsts):.2f} s, max {max(firsts):.2f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
