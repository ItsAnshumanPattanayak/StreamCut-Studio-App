# StreamCut Studio

Turn YouTube livestreams into horizontal highlight videos and vertical shorts from a local web interface. StreamCut Studio combines a React editor, FastAPI backend, yt-dlp section downloads, and FFmpeg processing. Select exact times yourself or use AI to turn editing instructions into an editable plan.

**Developer:** Anshuman Pattanayak

**GitHub:** [ItsAnshumanPattanayak](https://github.com/ItsAnshumanPattanayak)

**Repository:** [StreamCut-Studio-App](https://github.com/ItsAnshumanPattanayak/StreamCut-Studio-App)

## Key features

- **Horizontal highlights:** select start/end times, optionally add subtitles, review the selection, and export an MP4.
- **Vertical batches:** create **1–10 shorts** from one YouTube link. Each has separate timing, layout, title banner, and subtitles. Clips run in sequence; download completed MP4s individually or collect successful clips in a ZIP.
- **Portrait layouts:** a centered video over a blurred background, or a center crop that fills the phone screen, with adjustable zoom.
- **AI editing instructions:** describe cuts, subtitles, inserted clips, overlays, zooms, speed changes, fades, and volume adjustments. Review the generated plan before rendering.
- **Editing tools:** editable cards, a timeline visualization, and an advanced JSON editor.
- **Media tray:** tagged pictures, video clips, GIFs, and sounds for horizontal edits, including green screen overlays.
- **Animated subtitles:** four horizontal styles; per-clip vertical word highlights, colors, backgrounds, and positions.
- **Export quality:** 1080p, 1440p, and 4K presets at 30 or 60 fps, with optional scaling, sharpening, GPU shader processing, or external AI enhancement.
- **Progress and playback:** processing stages, technical logs, previews, and downloads.

## Technology stack

| Area | Technology |
| --- | --- |
| Frontend | React 19, TypeScript, Vite 6, Tailwind CSS 4, Lucide icons |
| Backend | Python, FastAPI, Uvicorn, Pydantic 2, HTTPX |
| Video processing | FFmpeg, ffprobe, ASS subtitles, Pillow |
| Source retrieval | yt-dlp command line tool |
| Cloud AI integration | Google Gen AI Python SDK (Gemini) |
| Local AI | Ollama for planning; faster-whisper for transcription |
| Optional enhancement | Vulkan/libplacebo, FSRCNNX, Real-ESRGAN NCNN Vulkan, RIFE NCNN Vulkan |
| Tests | pytest, pytest-asyncio, FastAPI TestClient, FFmpeg sample renders |

Frontend dependencies are declared in `frontend/package.json` and locked in `frontend/package-lock.json`. Backend dependencies use minimum versions in `backend/requirements.txt`.

## Project structure

~~~text
StreamCut-Studio-App/
├── .env.example                  # Safe configuration template
├── .gitignore
├── README.md
├── backend/
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py               # REST API and progress events
│   │   ├── config.py             # Settings and runtime paths
│   │   ├── models.py             # Validated editing/render requests
│   │   └── services/
│   │       ├── ai_parser.py      # Gemini / Ollama planning
│   │       ├── youtube.py        # Metadata and section downloads
│   │       ├── transcriber.py    # Gemini / faster-whisper
│   │       ├── ass_generator.py  # Animated subtitles
│   │       ├── ffmpeg_engine.py  # Horizontal timeline/rendering
│   │       ├── vertical_engine.py # Portrait composition and banners
│   │       ├── enhancer.py       # Quality and enhancement tools
│   │       └── job_manager.py    # Jobs, batches, and ZIP creation
│   ├── bin/shaders/              # Small shader source in the repo
│   └── tests/
├── frontend/
│   ├── package.json
│   ├── package-lock.json
│   ├── index.html
│   ├── tsconfig.json
│   ├── vite.config.ts            # /api proxy to 127.0.0.1:8000
│   └── src/
│       ├── App.tsx
│       ├── api.ts
│       ├── types.ts
│       ├── index.css
│       └── components/
├── bin/                         # Optional downloaded tools; ignored
└── storage/                     # Auto-created runtime media; ignored
    ├── uploads/
    ├── downloads/
    ├── outputs/
    └── temp/
~~~

## System requirements

- **Windows 10/11**, with PowerShell for these instructions.
- **Python 3.11 or newer**, with pip. Dependency wheels vary by Python version; a broadly supported Python release is easiest to set up.
- **Node.js 20 or newer** and npm. Use a Node release supported by the installed Vite version.
- **Git** for cloning.
- **FFmpeg and ffprobe on PATH**, with H.264 encoding, AAC audio, and the `ass`/libass subtitle filter. NVENC and Vulkan/libplacebo support are optional.
- Internet for installation, YouTube downloads, cloud AI, and initial local model/tool downloads.
- Free disk space for source sections and exported videos. 4K and deep enhancement require substantially more resources and time.
- Optional: a Gemini API key or Ollama with a downloaded model for planning. Compatible NVIDIA hardware can accelerate NVENC encoding/CUDA transcription; Vulkan enhancement requires compatible hardware and drivers.

## Windows installation

### 1. Clone the project

~~~powershell
git clone https://github.com/ItsAnshumanPattanayak/StreamCut-Studio-App.git
Set-Location .\StreamCut-Studio-App
~~~

For an existing checkout, open PowerShell in its directory instead.

### 2. Install and check system tools

Install Python, Node.js, and an FFmpeg build for Windows. Add their executable directories to PATH and reopen PowerShell after changes.

~~~powershell
py --version
node --version
npm --version
ffmpeg -version
ffprobe -version
ffmpeg -filters | Select-String 'ass|libplacebo'
~~~

### 3. Configure the environment

From the project root, create a local configuration file if one does not exist:

~~~powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
notepad .env
~~~

Keep `.env` private. Commit only `.env.example`, which contains placeholders. The settings loader reads an optional `.env` in the project's parent directory followed by the project root `.env`; the root file takes priority over that parent file. Process environment variables override both. `backend/.env` is not a configured lookup location.

### 4. Backend setup

~~~powershell
Set-Location .\backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
~~~

Activation is optional when using the environment's Python directly. The backend launches `yt-dlp` by executable name, so add the environment's Scripts directory to this terminal's PATH:

~~~powershell
$env:Path = "$((Resolve-Path .\.venv\Scripts).Path);$env:Path"
yt-dlp --version
~~~

Alternatively, activate it with `.\.venv\Scripts\Activate.ps1` if your PowerShell policy permits activation. Activation also updates PATH for that terminal.

### 5. Frontend setup

Open a second PowerShell terminal in the project root:

~~~powershell
Set-Location .\frontend
npm ci
~~~

## Environment configuration

Defaults below match `.env.example` and the backend settings:

| Variable | Default / example | Purpose |
| --- | --- | --- |
| `DEFAULT_AI_MODE` | `gemini` | Default planning mode: `gemini` or `ollama` |
| `GEMINI_API_KEY` | `your_gemini_api_key_here` | Replace locally for cloud AI, or enter a key in the UI |
| `GEMINI_PLANNER_MODEL` | `gemini-3.5-flash-lite` | Backend fallback when a request omits the planning model |
| `GEMINI_TRANSCRIBE_MODEL` | `gemini-3.5-transcribe` | Cloud transcription model |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama service |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Default local planning model |
| `WHISPER_MODEL_SIZE` | `base` | faster-whisper model name or supported local model path |
| `WHISPER_DEVICE` | `auto` | `auto`, `cpu`, or `cuda`; GPU initialization failure falls back to CPU |
| `PREFER_NVENC` | `true` | Probe NVIDIA encoding; `false` prefers CPU encoding |
| `MAX_UPLOAD_MB` | `500` | Maximum accepted media upload size |
| `HOST` | `127.0.0.1` | Settings value; pass the desired bind address to Uvicorn explicitly |
| `PORT` | `8000` | Settings value; pass the desired port to Uvicorn explicitly |

Model names are **application defaults**, not a guarantee of current provider availability or account access. The UI explicitly sends its selected planner model; `GEMINI_PLANNER_MODEL` is the backend fallback. Cloud planning/transcription depend on the selected model and API being supported. Select an accessible model where supported or use local AI if cloud access is unavailable. Cloud transcription failures fall back to faster-whisper.

### Optional local AI setup

With Ollama installed, download the planning model:

~~~powershell
ollama pull qwen2.5:7b
~~~

Ensure Ollama is running. If it is not already an active app/service, run this in another terminal:

~~~powershell
ollama serve
~~~

Set `DEFAULT_AI_MODE=ollama` in your local `.env`, or choose **Local AI (Ollama)** under **AI & subtitle settings**. Choose local transcription for subtitles. Local models may download on first use. YouTube retrieval still requires internet when planning and transcription run locally.

## Launch the application

In the backend terminal, from `backend/`:

~~~powershell
$env:Path = "$((Resolve-Path .\.venv\Scripts).Path);$env:Path"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
~~~

In the frontend terminal, from `frontend/`:

~~~powershell
npm run dev -- --host 127.0.0.1
~~~

- Application: **http://127.0.0.1:5173/**
- Backend health: **http://127.0.0.1:8000/api/health**
- Interactive API documentation: **http://127.0.0.1:8000/docs**

Keep both terminals open. Use `Ctrl+C` to stop a process. Use Uvicorn's `--reload` only for development: reloading restarts the backend and clears in-memory jobs.

Vite proxies `/api` to `127.0.0.1:8000`. Change the proxy and launch commands together if changing ports. FastAPI does not serve the built frontend automatically.

## Using StreamCut Studio

### Horizontal video

1. Choose **Horizontal video**, paste a YouTube link, and click **Load video**.
2. Enter times as `hours:minutes:seconds`. For example, `01:32:16` means 1 hour, 32 minutes, 16 seconds into the original video.
3. Optionally add subtitles and choose their style. Click **Review this selection**.
4. Review the summary and timeline. Optional editing tools let you remove sections, insert clips, add overlays, and adjust zoom, speed, fades, and volume.
5. Optionally choose video quality, then click **Create video**.
6. Follow progress, preview the finished video, and download the MP4.

For AI instructions, open **Describe extra edits with AI**, configure cloud or local AI, and click **Plan my edits**. Example:

> Keep 00:10:00 to 00:12:00. Remove 00:10:30 to 00:10:40. Add Gaming Pop subtitles from 00:11:00 to 00:11:20. Zoom in 1.2x from 00:11:05 to 00:11:10.

AI planning uses your instructions, duration, and uploaded tags. It does not automatically watch the livestream, discover highlights, or detect every pause. Review generated times. Applying a new simple time selection replaces the existing editing plan.

Supported media uploads: videos (`mp4`, `mov`, `gif`, `webm`, `mkv`), pictures (`png`, `jpg`, `jpeg`, `webp`), and audio (`mp3`, `wav`, `m4a`, `aac`, `ogg`). Reference assigned tags such as `@meme1` in instructions and editing cards.

### Vertical shorts

1. Choose **Vertical shorts**, paste a YouTube link, and load its information.
2. Choose **1–10 clips**. Select each numbered clip to edit it; cards show its times and subtitle status.
3. Set a start time and either a length in seconds/minutes or an end time.
4. Choose that clip's layout, zoom, optional title, and subtitles. Highlight colors include red, yellow, blue, green, cyan, and purple.
5. Repeat for other clips. Video quality settings apply to the whole batch.
6. Click **Create short** or **Create N shorts**. Clips process one at a time.
7. Preview/download completed MP4s immediately. After processing finishes, download successful clips in one ZIP. Failed clips show an error while successful clips remain available.

### Subtitles and AI processing

- Horizontal presets: `gaming_pop`, `karaoke_highlight`, `neon_glow`, and `minimal_clean`.
- Vertical subtitles support highlighted phrases or single words, text/highlight colors, background boxes, and positions.
- Horizontal transcription covers only requested subtitle windows. Vertical transcription covers the selected clip when enabled.
- ASS subtitles are burned into videos rather than exported as a selectable subtitle track.
- Cloud planning sends instructions to Gemini; cloud transcription uploads extracted audio slices. Choose local AI and local transcription to process those steps on your computer.

## Supported video resolutions

Presets export MP4 with H.264 video and AAC audio. Portrait output swaps the horizontal dimensions.

| Preset | Horizontal (16:9) | Vertical (9:16) | Frame rate | Target video bitrate |
| --- | --- | --- | --- | --- |
| `1080p` | 1920 × 1080 | 1080 × 1920 | 30 fps | 10 Mbps |
| `1080p60` | 1920 × 1080 | 1080 × 1920 | 60 fps | 15 Mbps |
| `1440p` | 2560 × 1440 | 1440 × 2560 | 30 fps | 20 Mbps |
| `1440p60` | 2560 × 1440 | 1440 × 2560 | 60 fps | 28 Mbps |
| `4k` | 3840 × 2160 | 2160 × 3840 | 30 fps | 40 Mbps |
| `4k60` | 3840 × 2160 | 2160 × 3840 | 60 fps | 50 Mbps |

The downloader prefers source streams up to 1080p and prefers 60 fps for 60 fps presets when available. Higher export resolutions use scaling/enhancement and do not imply native 4K source detail. Without interpolation, conversion to 60 fps does not create new motion detail.

## GPU acceleration and optional enhancement tools

| Option | Implementation and requirements |
| --- | --- |
| H.264 encoding | Tests FFmpeg's `h264_nvenc`; selects `libx264` CPU encoding when unavailable. |
| Fast Studio | Standard FFmpeg scaling and subtle sharpening; default enhancement tier. |
| Neural Shader | Vulkan/libplacebo scaling with an optional discovered shader. Needs compatible filters, hardware, and drivers. |
| Deep AI | External `realesrgan-ncnn-vulkan` executable and models: `realesr-animevideov3` or `realesrgan-x4plus`. Much slower than standard scaling. |
| Optional RIFE | External `rife-ncnn-vulkan`, used in the deep enhancement path for 60 fps output when source fps is below 50 and interpolation is enabled. |
| Local transcription | faster-whisper chooses CUDA when available, otherwise CPU, with CPU fallback if GPU model initialization fails. |

Open optional video quality settings to inspect tools or click **Install optional enhancement tools**. The installer fetches the configured FSRCNNX shader and Real-ESRGAN/RIFE release archives. Executable discovery checks the **project root `bin/` directory**, its subdirectories, and system PATH. Keep executables with their accompanying models. Downloads require internet and working upstream release URLs.

Shader discovery checks root `bin/shaders/FSRCNNX_x2_8-0-4-1.glsl`, then root `bin/shaders/streamcut_enhance.glsl`. The small shader source under `backend/bin/shaders/` is retained in the repository; that directory is not the default runtime lookup location.

Missing tools cause tier selection to fall back from Deep AI to Neural Shader or Fast Studio as available. External tool failures can still fail a render. Downloaded tools and model weights are excluded from Git.

## Development checks

From `frontend/`:

~~~powershell
npm run build
~~~

This checks TypeScript and creates a local bundle in `frontend/dist/`.

From `backend/`, with FFmpeg, ffprobe, and the virtual environment's Scripts directory on PATH:

~~~powershell
.\.venv\Scripts\python.exe -m pytest tests -q
~~~

Tests cover timestamp models, API operations, subtitles, FFmpeg commands and sample renders, enhancement presets, vertical composition, and batch validation/ZIP downloads. Mocked AI/batch tests do not verify live provider access or YouTube availability.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| UI opens but API requests fail | Start Uvicorn on port 8000, inspect `/api/health`, and check the Vite proxy. |
| `yt-dlp`, `ffmpeg`, or `ffprobe` not found | Check PATH in the backend terminal. Add `.venv/Scripts` as shown above; reopen terminals after system PATH changes. |
| YouTube metadata/download fails | Check video access/restrictions and logs. Update yt-dlp in the virtual environment if necessary. |
| Gemini key/model error | Replace the placeholder in root `.env` or enter a key in the UI. Check model/API access. Restart the backend after environment changes. |
| Ollama connection/model error | Start Ollama at `OLLAMA_BASE_URL` and download the selected model. |
| First subtitles are slow | A local Whisper model may be downloading/loading. Try a smaller model or `WHISPER_DEVICE=cpu` for GPU setup issues. |
| Subtitle filter error | Confirm FFmpeg includes `ass`/libass. |
| NVENC unavailable | Check drivers/FFmpeg or use `PREFER_NVENC=false`. CPU encoding is supported. |
| Enhancement missing/slow | Check optional tools; start with Fast Studio and 1080p. Deep AI is resource intensive. |
| Missing `@tag` | Upload the referenced asset and confirm its tag before rendering. |
| Upload size exceeded | Use a smaller asset or adjust `MAX_UPLOAD_MB` locally and restart. |
| Invalid clip times | Use original video times, with end later than start and within the known duration. |
| Jobs/tags disappear on restart | Jobs, batches, and asset records are in memory; files can remain on disk. Create a new job/re-upload assets as needed. |
| Page reload loses the batch view | Keep the page open; the UI does not recover the selected batch after a full reload. |
| Disk usage grows | Source sections and exports remain in root `storage/`. Manage those local files when no longer needed. |

## Repository contents and local data

The repository includes application source, tests, dependency manifests, the npm lockfile, frontend configuration, the small shader source, this README, and a safe `.env.example`.

The `.gitignore` excludes actual environment files/credentials, installed dependencies, Python environments/caches, builds, logs, local databases, runtime media, archives, downloaded executables, and AI model weights. Ignoring files does not remove them from your computer.

The app is designed for **local use**: its API has no user authentication and allows broad CORS access. Publishing source to GitHub does not deploy a hosted application. Keep the backend bound to localhost unless you add appropriate deployment controls. Use media you have permission to process.
