# Project Miku: audio, measured

Measured on 2026-12-17 and 18 on one PC: Windows 11, RTX 4060 (8 GB, driver 610.88), Python 3.12.10, vision off. Re-measure
yours with `scripts\Measure_Audio.bat` and `scripts\miku_tts_bench.py`. Where a number says **not measured**, it could
not be measured yet (see the end of this page); it is not guessed.

## Memory (RAM) and the page file

Her programs reserve a lot of Windows memory ("commit"): about 8 GB the voice server, 5.5 GB the embedder, 4.5 GB
speech recognition, about **19 GB** together, on top of everything else that is open. On the 32 GB test PC, with the
page file on a nearly full C:, Windows grew the page file until C: had 0.1 GB left, and a new program could not load
("The paging file is too small", WinError 1455). Stopping her gave the space back.

**Put the page file on the drive with room** (here D:, an NVMe SSD): press Win+R, run `SystemPropertiesPerformance`,
Advanced, Virtual memory, Change; untick "Automatically manage"; D: "System managed size", Set; C: a small "Custom
size" (1024 to 2048 MB), Set; OK; restart the PC.

## What runs where

| Part | What it is | Runs on |
|---|---|---|
| Voice activity detection | Silero VAD (512-sample frames, 16 kHz; speech starts at probability 0.60, stops below 0.45) | the speech process, GPU context |
| Speech recognition | **SenseVoiceSmall** (FunAudioLLM), non-streaming: one pass per finished utterance; `speech_device` in `settings.json` (`cuda:0`, or `cpu`) | GPU |
| Memory search | BAAI/bge-m3 embedder, fp16 | GPU |
| Voice | GPT-SoVITS server (`vendor/tts-engine`), Amika's voice, one sentence at a time | GPU |
| Brain | NVIDIA Nemotron API (OpenAI-compatible) | NVIDIA's servers: no VRAM |

The browser captures the microphone with echo cancellation and noise suppression on, mono, resampled to 16 kHz
(`ui/use.js`, `startMic`). The microphone and speaker are chosen in the menus on the Use page.

## Video memory (nvidia-smi, 8188 MiB card)

| State | Used |
|---|---|
| Windows desktop only | 882-933 MiB |
| All her services loaded and idle | 5346 MiB |
| After speech recognition and voice calls (peak seen) | 6048 MiB |

Each part's share, taken by stopping the services one at a time from the 6048 MiB state:

| Part | VRAM |
|---|---|
| Voice server (GPT-SoVITS) | about 2550 MiB |
| Speech recognition + VAD (SenseVoiceSmall, CUDA context) | about 1390 MiB |
| Memory embedder (bge-m3) | about 1220 MiB |
| **Her three parts together** | **about 5.2 GB** |

With Nemotron in the cloud, about 2 GB of the card stays free. Running speech recognition on the CPU
(`"speech_device": "cpu"`) would free about 1.4 GB but is not needed on this card.
The per-process view of nvidia-smi does not work on Windows (WDDM), hence the stop-one-at-a-time method.

## Speed

Measured 2026-12-18 with NVIDIA's API: `nvidia/nemotron-3.5-bolt-e4b` for her quick first line ("surface"),
`nvidia/nemotron-3.5-lightning-30b-a3b` for the full reply and the background roles.

**From the end of your speech to her first sound: 1.45 s** (median of 5 runs, 1.32-1.60 s), a 2.8 s English question
played into the gateway in real time.

| Step | Time | Note |
|---|---|---|
| Silence before she decides you finished, plus recognition | 0.64 s | 500 ms is `LONG_PAUSE_MS` in `speech/api.py`: lower = faster, but she cuts you off at a breath |
| Speech recognition alone, a 5 s sentence | 128 ms (first call after start: 946 ms) | `/api/v1/asr` |
| Her first line arrives from the brain | about 0.97 s after you stop | |
| First sound | about 1.45 s after you stop | the first chunk is usually a very short "Senpai," |
| Voice, 10 / 32 / 72 / 129 characters | 0.50 / 0.60 / 1.04 / 1.52 s | medians, `miku_tts_bench.py`; real-time factor 0.19-0.33 |

The models on their own (streamed, one short reply, 3 calls each, `miku_brain.py test`'s call):

| Model | First text | Whole short reply |
|---|---|---|
| nemotron-3.5-bolt-e4b | 0.26-0.49 s | 0.36-0.62 s |
| nemotron-3.5-lightning-30b-a3b | 0.39-0.43 s | 0.44-0.48 s |
| nemotron-3-nano-omni-30b-a3b-reasoning | 0.36-0.40 s | 0.56-0.64 s |
| nemotron-3-ultra-550b-a55b | 0.61-1.23 s | 0.76-2.21 s |
| nemotron-3.5-super-vl-120b-a12b | did not answer in time | |

**With a real microphone** (the same day, 5 turns, her first line on `lightning-30b`): her first sound came about
1.0-1.3 s after your words were committed, so roughly 1.6-1.9 s after you stop talking. The very first turn after a
model switch took 4.3 s.

Use `lightning-30b` for the first line too: the 4B `bolt-e4b` answered nearly every turn with her character's running
joke ("Senpai, sharing is caring!").

These are NVIDIA's free endpoints: expect them to vary with load. The voice makes a whole sentence before sending it
(no audio streaming inside a sentence), so a short first sentence is what makes her answer sooner; replies are already
spoken sentence by sentence.

## Languages

| | Works? |
|---|---|
| English input | **Yes.** A Windows-synthesized test line was transcribed exactly ("Hey Miku, what did you do today, tell me something fun."), "Miku" included |
| Japanese, Chinese (Mandarin), Cantonese, Korean input | Supported by SenseVoiceSmall; **not tested here** (no test voice for them was installed) |
| Hindi, Tamil input | **Not supported.** SenseVoiceSmall knows zh, yue, en, ja, ko; the gateway's `lang` setting only accepts those (`speech/README.md`). Not tested with a real Hindi or Tamil recording: none was available. Expect wrong or empty text |
| Her voice (output) | English, Japanese, Chinese |

If you want Hindi or Tamil, the usual route is a second recognition model that supports them (for example Whisper
large-v3-turbo, about 1.6 GB in fp16: it would fit next to her parts, tightly, or run on the CPU). That is a code change
in `speech/api.py`, not a setting; it is not done.

## Not heard by herself, and interrupting

- **Interrupting works:** speaking over her stopped her voice about **0.55 s** after the second line started (3 of 3
  runs, a recorded line sent 1 s into her answer). The gateway waits for 400-600 ms of unbroken speech
  (`INTERRUPT_GATE_*` in `speech/api.py`), so a cough or a short echo does not stop her; speech broken by pauses in its
  first half second takes a little longer.
- Echo: the browser's echo cancellation is on. A real microphone works; **whether she hears herself through loudspeakers
  has not been tested**. Headphones remove the question.

## Errors you get now

- No microphone, blocked microphone, microphone busy: a message on the Use page saying what to do.
- Nemotron unreachable or no key: `scripts\miku_brain.py list|test|apply` says "Cannot reach <host>: check your
  internet connection, firewall or proxy" or "No API key: put NVIDIA_API_KEY=... in brain\.env"; the launcher's
  check names the same causes.
- Missing voice model: the launcher's voice row says to run `scripts\Setup_Voice.bat` (the voice setup) and she answers in text only.

## What is still open

1. Echo through loudspeakers, and interrupting her with your own voice.
2. Japanese, Chinese and Korean input, and Hindi/Tamil with real recordings.

The voice loop can be timed without the hosted model too: `scripts/miku_mock_llm.py` answers in her reply formats from
this PC.
