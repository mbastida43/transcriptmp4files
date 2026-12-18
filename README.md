# Free Transcription MP4

[![English](https://img.shields.io/badge/lang-EN-blue?style=for-the-badge)](README.md)
[![Português](https://img.shields.io/badge/lang-PT-green?style=for-the-badge)](README.pt-BR.md)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow?style=for-the-badge)](LICENSE)
[![Website](https://img.shields.io/badge/site-GitHub%20Pages-6ee7b7?style=for-the-badge)](https://mbastida43.github.io/transcriptmp4files/)

Turn MP4 videos into text (**TXT**) and subtitles (**SRT**), **100% locally and for free**. Nothing leaves your computer: audio extraction runs on `ffmpeg` and transcription on [whisper.cpp](https://github.com/ggml-org/whisper.cpp) with GGML models, the same stack used by [OpenWhispr](https://github.com/OpenWhispr/openwhispr).

The whole app is two files: `server.py` (Python standard library only, no `pip install`) and `index.html` (the web UI).

![Free Transcription MP4](docs/screenshot.png)

---

## How it works

```
 Browser (index.html)                      server.py (localhost:8000)
 ───────────────────                       ──────────────────────────
 1. Pick / drop .mp4   ── POST /convert ──▶ saves MP4 → ffmpeg → MP3 (mono, 128k)
                       ◀── progress % ────  deletes the MP4, returns job id
 2. Click "Transcribe"  ─ POST /transcribe ▶ MP3 → WAV 16 kHz → whisper-cli
                       ◀── progress % ────  writes .txt and .srt
 3. Download           ── GET /file ──────▶ MP3 / TXT / SRT
```

**Stage 1 — MP4 to MP3.** The video is uploaded to the local server (max **2 GB**), converted to mono MP3 with `ffmpeg`, and the original MP4 is deleted. Progress is streamed live to the progress bar.

**Stage 2 — Transcribe.** The MP3 is converted to 16 kHz mono WAV (the format whisper.cpp expects) and passed to `whisper-cli` using all CPU cores. Progress is streamed live, with the estimated time left (based on the real pace of the transcription) and the total time when it finishes.

**Stage 3 — Download.** The text is shown on the page and can be downloaded as TXT or SRT. The intermediate MP3 is also downloadable.

### Options (⚙ menu)

| Option | What it does |
|---|---|
| **Whisper model** | `tiny`, `base`, `small`, `medium` (default), `large`, `large-q5`, `turbo`, `turbo-q5`, each shown with a ★ accuracy rating and a speed label (e.g. `★★★★☆ Medium · High accuracy · Slow · 1.5GB · recommended`). Each model is downloaded the first time you pick it (✓ = already downloaded). |
| **Audio language** | Auto-detect or one of ~70 languages. Setting it explicitly is faster and more accurate. |
| **Translate to English** | Outputs an English translation instead of the original language (`-tr`). |
| **Custom dictionary** | Names and technical terms, comma separated (max 500 chars). Passed to Whisper as a prompt to improve spelling. |

Options and the interface language (**EN / PT** buttons at the top, English by default) are remembered in the browser (`localStorage`).

### First run

On the first start, `server.py` automatically:

1. Checks that `ffmpeg` is in the `PATH` (exits with an install hint if not).
2. **Windows:** downloads the whisper.cpp binaries (release `b5907`, `whisper-bin-x64.zip`) into `./bin`.
3. Downloads the default model (`medium`, ~1.5 GB, so the first start takes a few minutes) from Hugging Face into `~/.cache/openwhispr/whisper-models/`. This is the same folder OpenWhispr uses, so if you already use it, models are not downloaded again.

---

## Requirements

### Operating system

| OS | Support |
|---|---|
| **Windows 10/11 x64** | Full. whisper.cpp is downloaded automatically. |
| **macOS** | Manual: install whisper.cpp (`brew install whisper-cpp`) and place/symlink the `whisper-cli` binary inside `./bin` (subfolders are fine). |
| **Linux** | Manual: build whisper.cpp ([instructions](https://github.com/ggml-org/whisper.cpp#quick-start)) and place `whisper-cli` inside `./bin`, with execute permission (`chmod +x`). |

### Software

| Requirement | Version | Notes |
|---|---|---|
| **Python** | **3.8 or newer** | Standard library only, no packages to install. Check with `python --version`. |
| **ffmpeg + ffprobe** | any recent | Must be in the `PATH`. `ffprobe` (ships with ffmpeg) is used to compute the progress %. |
| **Modern browser** | Chrome, Edge, Firefox, Safari | Needs `fetch` streaming support (any browser from the last few years). |
| **Microsoft Visual C++ Redistributable** | 2015–2022 x64 | Windows only, if `whisper-cli.exe` fails to start with a missing DLL error. |

Installing ffmpeg:

```bash
# Windows
winget install Gyan.FFmpeg
# macOS
brew install ffmpeg
# Debian / Ubuntu
sudo apt install ffmpeg
```

> After installing ffmpeg on Windows, open a **new** terminal so the `PATH` is updated.

### Hardware

Transcription runs on the **CPU**. Disk and RAM depend on the model:

| Model | Download / disk | RAM (approx.) | Speed / quality |
|---|---|---|---|
| tiny | 75 MB | ~0.4 GB | fastest, lowest quality |
| base | 142 MB | ~0.5 GB | balanced |
| small | 466 MB | ~1 GB | better quality, slower |
| medium | 1.5 GB | ~2.5 GB | high quality, slower (**default / recommended**) |
| large | 3 GB | ~4.5 GB | best quality, slowest |
| large-q5 | 1.1 GB | ~2 GB | large with 1/3 of the download |
| turbo | 1.6 GB | ~2.5 GB | fast with good quality |
| turbo-q5 | 574 MB | ~1.2 GB | turbo with 1/3 of the download |

Also plan for:

- **Temporary disk space:** roughly the size of the MP4 during upload, plus the MP3/WAV (a 1 h video ≈ 60 MB MP3 + ~115 MB WAV). Files go to the system temp folder (`%TEMP%\free-transcription-mp4` on Windows, `/tmp/free-transcription-mp4` on Linux/macOS).
- **CPU:** any x64 CPU works; more cores = faster (all cores are used). As a rough guide, on a modern 4–8 core CPU `base` transcribes faster than real time and `medium` takes about as long as the video itself.
- **Internet:** only on the first run (binaries) and the first time each model is chosen. After that it works fully offline.

---

## Installation and usage

```bash
git clone https://github.com/mbastida43/transcriptmp4files.git
cd transcriptmp4files
python server.py
```

Then open **http://localhost:8000** in your browser.

1. Drag an `.mp4` onto the page (or click to choose one) and wait for Stage 1.
2. Optionally adjust the options in the ⚙ menu.
3. Click **Transcribe** and wait for Stage 2.
4. Download the **TXT** or **SRT** (or the MP3).

### Environment variables

| Variable | Default | Description |
|---|---|---|
| `PORT` | `8000` | Server port. |
| `WHISPER_MODEL` | `medium` | Model downloaded at startup and used when the UI sends none. |

```bash
# Windows (PowerShell)
$env:PORT=9000; $env:WHISPER_MODEL="small"; python server.py
# macOS / Linux
PORT=9000 WHISPER_MODEL=small python server.py
```

---

## Privacy and security

- The server listens only on `127.0.0.1`: it is not reachable from other machines on the network.
- No audio or text is sent to any external service. The only network access is downloading whisper.cpp and the models.
- Job ids are UUIDs validated on every request (prevents path traversal).

## Troubleshooting

| Problem | Fix |
|---|---|
| `ffmpeg not found in PATH` | Install ffmpeg (see above) and open a new terminal. |
| `Not on Windows: install whisper.cpp...` | On macOS/Linux, put `whisper-cli` in `./bin` (see Requirements). |
| `whisper-cli.exe` fails to start (missing DLL) | Install the Visual C++ Redistributable x64. |
| "model download failed" | No internet or Hugging Face unreachable; check your connection and try again. |
| Progress stuck at 0% on Stage 2 | The model is being downloaded on first use; check the terminal. |
| "file is empty or larger than 2 GB" | The file exceeds the 2 GB limit; trim or compress the video. |
| Port 8000 already in use | Use another port: `PORT=9000`. |
| Temp folder growing | MP3/TXT/SRT files from previous jobs stay in the temp folder; delete it whenever you like. |

## Project structure

```
server.py   local HTTP server, ffmpeg + whisper.cpp orchestration
index.html  web UI (3 stages, options menu, progress bars)
bin/        whisper.cpp binaries (created automatically, git-ignored)
```

## Credits

- [whisper.cpp](https://github.com/ggml-org/whisper.cpp) (MIT) — transcription engine
- [OpenWhispr](https://github.com/OpenWhispr/openwhispr) (MIT) — model and language lists, models folder
- [FFmpeg](https://ffmpeg.org) — audio conversion

## License

[MIT](LICENSE) © 2026 Marlon Bastida
