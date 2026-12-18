<div align="center">

# Project Miku

**Miku, a snarky AI companion that talks with you by voice and lives on your own PC**

*A TechMindMerge product*

[![License: MIT](https://img.shields.io/badge/code-MIT-43b581)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D6)](#install-windows)
[![GPU](https://img.shields.io/badge/GPU-NVIDIA%208%20GB-76B900)](#what-you-need)

</div>

Miku is a Live2D companion that listens to your microphone, remembers you, and answers out loud with expressions to
match. She is a sharp-tongued gamer girl from Yokohama who calls you "senpai". Her ears, memory and voice run on your
own graphics card; her thinking runs on **NVIDIA's free Nemotron API** with your own key.

- **Talk to her** by voice or text, and interrupt her whenever you like.
- **She remembers** what you tell her, and can speak up on her own.
- **Change her look:** outfits, hairstyles and hair colours, plus a desktop pet mode.
- **Optional eyes:** a camera, with the vision model running on a second machine ([docs/MAC_EYES.md](docs/MAC_EYES.md)).

## What you need

- 64-bit Windows 10 or 11
- An NVIDIA graphics card with 8 GB of video memory (RTX 20-series or newer) and a current driver
- About 25 GB of free disk space for the installed app, plus 12 GB for the downloaded installer
- A microphone, and an internet connection while she is running
- A free API key from [build.nvidia.com](https://build.nvidia.com)

## Install (Windows)

1. Open the [latest release](../../releases/latest) and download **all eight files** (`ProjectMiku-Setup.exe` and
   the seven `.bin` files, about 12 GB) into **one folder**.
2. Run `ProjectMiku-Setup.exe`. The installer is not code-signed, so Windows may show "Windows protected your PC":
   choose **More info**, then **Run anyway**.
3. Paste your NVIDIA API key when the installer asks. It stays on your computer.
4. Start **Project Miku** from the desktop or Start menu. Your browser opens http://localhost:53000. Click the page,
   press the power button, then the **mic button** (or M), and talk.

To change the key later, use **Set API key** in the Start menu. The installer contains no API key, memories or chats:
every install starts fresh.

## Run from source

For developers. Source code here does not include her voice or model files.

1. Install Python 3.11 and Git, and clone this repository to a short path such as `D:\ProjectMiku`.
2. Run `Setup_ProjectMiku.bat`. It installs her brain, speech recognition, memory and voice server, and offers to
   download her voice and Live2D model after you accept their license.
3. Copy `.env.example` to `brain\.env`, fill in `NVIDIA_API_KEY=` and `MIKU_LLM_MODEL=`, then apply them:

   ```powershell
   envs\brain\Scripts\python.exe scripts\miku_brain.py apply
   ```

4. Run `Start_ProjectMiku.bat`. `envs\brain\Scripts\python.exe launch.py --check` checks everything without starting.

## How the voice loop works

Microphone (browser, echo cancellation on) → Silero VAD → **SenseVoiceSmall** speech recognition on your GPU →
the brain's fast "surface" line and the full "deep" reply from Nemotron, streamed → split into sentences → each
sentence with its emotion tag (`[casual_playful]"…"`) to the **GPT-SoVITS** voice server → audio and the matching
Live2D expression in the browser. You can interrupt her mid-sentence (barge-in).

- **Languages she understands:** SenseVoiceSmall recognizes English, Chinese, Japanese, Korean and Cantonese. Hindi
  and Tamil are not supported. Her voice speaks English, Japanese and Chinese.
- **Measured numbers** (VRAM, latency) for an RTX 4060 8 GB are in [docs/MIKU_AUDIO.md](docs/MIKU_AUDIO.md).

## Credits
- [GPT-SoVITS](https://github.com/RVC-Boss/GPT-SoVITS), [SenseVoice](https://github.com/FunAudioLLM/SenseVoice),
  [Silero VAD](https://github.com/snakers4/silero-vad), [bge-m3](https://huggingface.co/BAAI/bge-m3),
  [pixi-live2d-display](https://github.com/guansss/pixi-live2d-display) with the
  [Live2D Cubism SDK](https://www.live2d.com/en/sdk/about/), and [NVIDIA Nemotron](https://build.nvidia.com).

## Licenses

- The code is **MIT** ([LICENSE](LICENSE)), © 2026 Sylesh (Project Miku). Third-party parts keep their own licenses
  ([THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)); the Live2D Cubism Core in `ui/vendor/` is **not** MIT.
- **The voice and Live2D model are not covered by the MIT license.** They belong to MekaHime Inc. and stay under
  [MekaHime's license](https://huggingface.co/MekaHime/MekaHime_Amika/blob/main/LICENSE): personal, non-commercial
  use, 18+, no re-sharing and no training other models on them. Installing does not give you any further right to them.
- Models and services (SenseVoiceSmall, bge-m3, GPT-SoVITS pretrained models, Nemotron) are under their own terms.

---

## More

### Setting up by hand, and Linux

`Setup_ProjectMiku.bat` runs these for you on Windows. By hand, in her folder:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
```

```powershell
envs\brain\Scripts\python.exe scripts\setup_tts.py
```

On Linux (Ubuntu or Arch; not tried with Project Miku): `./scripts/setup_linux.sh`, then
`envs/brain/bin/python scripts/setup_tts.py`, then `./start_projectmiku.sh`.

### Starting, stopping, updating

| | Windows | Linux |
|---|---|---|
| Start | `Start_ProjectMiku.bat` | `./start_projectmiku.sh` |
| Stop | `Stop_ProjectMiku.bat` | `./stop_projectmiku.sh` |
| Desktop pet | `Start_ProjectMiku_Pet.bat` | `./start_projectmiku_pet.sh` |
| Update (a git clone) | `Update_ProjectMiku.bat` | `./update_projectmiku.sh` |

Your name, city, model choice and her memory are never in git: `config/build_f.json`, `config/llm_roles.json` and
`config/word_replace.json` are made from `config/defaults/` on the first run, and her memory is in `memory_f/` and
`brain/memories/`.

### If something goes wrong

- **She types but does not hear you:** press the **mic button** beside the power button (or M), allow the microphone,
  and pick your microphone under Settings on the page (not a virtual one).
- **"The paging file is too small", or C: fills up while she runs:** she reserves about 19 GB of Windows memory; put
  the page file on a drive with room ([docs/MIKU_AUDIO.md](docs/MIKU_AUDIO.md)).
- **No answer at all:** `envs\brain\Scripts\python.exe scripts\miku_brain.py test` says whether NVIDIA's API is
  reachable and whether the key and model are right.
- **Anything else:** `envs\brain\Scripts\python.exe launch.py --check`; logs are in `logs\`.

The desktop pet, the helpers, Discord and Telegram, local models and the rest are described in [docs/](docs/).
