# StreamCut Studio 2.0 — AI Cinematic Gaming Edition

Turn YouTube livestreams and local gameplay recordings into cinematic videos, action highlights, and vertical shorts. StreamCut Studio 2.0 extends the existing React/FastAPI studio with evidence-based gaming analysis and a reusable batch export queue. The manual editor, dark purple interface, editing tools, export presets, and GPU encoding remain available.

**Developer:** Anshuman Pattanayak

**GitHub:** [ItsAnshumanPattanayak](https://github.com/ItsAnshumanPattanayak)

**Repository:** [StreamCut-Studio-App](https://github.com/ItsAnshumanPattanayak/StreamCut-Studio-App)

## Key features

- **AI Gaming Highlight Finder:** analyze timestamped frames and supported audio evidence in overlapping chunks, including footage without captions. Cinematic, Action, Shorts, and Custom modes produce editable suggestions; Manual Editor remains available separately.
- **Grounded recommendations:** suggested times must fall within analyzed footage and cite supplied frames. Results include scene descriptions, durations, editable boundaries, and previews. Insufficient evidence produces fewer or no recommendations rather than invented clips.
- **YouTube metadata:** three title options, description, tags, thumbnail text/concept, game category, and selection reason per recommendation. Edit/copy fields independently; metadata is included with queued exports in the ZIP.
- **Smart removal review:** optionally propose loading, menus, repeated attempts, travel, or inactivity. Review colored timeline ranges and approve, reject, or change times. Only approved removals enter an export request.
- **Shared batch queue:** export up to 20 selected or manually added clips with separate timing, name, resolution/fps, aspect ratio, subtitles, fades, audio, and enhancement settings. Failed items can be retried. Submitted queues persist locally; interrupted work requires retry after a backend restart.
- **Reusable sources and analysis:** stream local uploads to disk, download a YouTube source once for the new workflow, cache completed analysis chunks, and cancel/retry analysis. Review cloud usage explicitly before sending evidence to a provider.
- **No Commentary Cinematic preset:** original game audio, no automatic memes, subtitles, artificial music, or aggressive zoom. Captions, fades, volume changes, and cuts are opt-in.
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
| Tests | pytest, pytest-asyncio, FastAPI TestClient, FFmpeg sample renders, Vitest, Testing Library, jsdom |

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
│   │   ├── gaming_models.py      # Analysis, metadata, source and queue contracts
│   │   ├── gaming_api.py         # StreamCut 2.0 REST API
│   │   └── services/
│   │       ├── ai_parser.py      # Gemini / Ollama planning
│   │       ├── youtube.py        # Metadata and section downloads
│   │       ├── transcriber.py    # Gemini / faster-whisper
│   │       ├── ass_generator.py  # Animated subtitles
│   │       ├── ffmpeg_engine.py  # Horizontal timeline/rendering
│   │       ├── vertical_engine.py # Portrait composition and banners
│   │       ├── enhancer.py       # Quality and enhancement tools
│   │       ├── job_manager.py    # Legacy jobs, batches, and ZIP creation
│   │       ├── source_store.py   # Reusable sources and previews
│   │       ├── gaming_provider.py # Gemini multimodal / Ollama vision adapter
│   │       ├── gaming_analysis.py # Chunk evidence and recommendations
│   │       ├── cinematic_export.py # Persistent export queue and retries
│   │       └── processes.py      # Cancellation and error redaction
│   ├── bin/shaders/              # Small shader source in the repo
│   └── tests/
├── frontend/
│   ├── package.json
│   ├── package-lock.json
│   ├── index.html
│   ├── tsconfig.json
│   ├── vite.config.ts            # /api proxy to 127.0.0.1:8000
│   ├── vitest.config.ts
│   └── src/
│       ├── App.tsx
│       ├── api.ts
│       ├── types.ts
│       ├── studioApi.ts          # Sources, analysis and queue API client
│       ├── studioTypes.ts        # 2.0 frontend contracts and cinematic defaults
│       ├── index.css
│       └── components/
├── bin/                         # Optional downloaded tools; ignored
└── storage/                     # Auto-created runtime media; ignored
    ├── uploads/
    ├── downloads/
    ├── outputs/
    ├── temp/
    ├── sources/                  # Reusable originals and preview proxies
    ├── analysis_cache/           # Evidence frames, chunk results, jobs
    └── export_queue/             # Submitted queue settings/status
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
| `GEMINI_API_KEY` | `your_gemini_api_key_here` | Backend-only key; replace locally and restart |
| `GEMINI_PLANNER_MODEL` | `gemini-3.5-flash-lite` | Backend fallback when a request omits the planning model |
| `GEMINI_TRANSCRIBE_MODEL` | `gemini-3.5-transcribe` | Cloud transcription model |
| `GEMINI_ANALYSIS_MODEL` | `gemini-3.5-flash-lite` | Default multimodal analysis model |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Local Ollama service |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Default local planning model |
| `OLLAMA_VISION_MODEL` | `llava:7b` | Default gaming-analysis vision model; install separately |
| `WHISPER_MODEL_SIZE` | `base` | faster-whisper model name or supported local model path |
| `WHISPER_DEVICE` | `auto` | `auto`, `cpu`, or `cuda`; GPU initialization failure falls back to CPU |
| `PREFER_NVENC` | `true` | Probe NVIDIA encoding; `false` prefers CPU encoding |
| `MAX_UPLOAD_MB` | `500` | Maximum accepted media upload size |
| `HOST` | `127.0.0.1` | Settings value; pass the desired bind address to Uvicorn explicitly |
| `PORT` | `8000` | Settings value; pass the desired port to Uvicorn explicitly |
| `ANALYSIS_CHUNK_SECONDS` | `120` | Chunk length, bounded to 30–300 seconds, with overlap |
| `ANALYSIS_FRAMES_PER_CHUNK` | `8` | Frames per chunk, bounded to 2–16 |
| `ANALYSIS_MAX_HOURS` | `12` | Maximum analyzed range per job; longer videos can use a subrange |
| `AI_REQUEST_TIMEOUT` | `180` | Provider request timeout in seconds |
| `MAX_SOURCE_UPLOAD_MB` | `20480` | Streamed source upload limit, separate from media-tray uploads |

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

Set `DEFAULT_AI_MODE=ollama` in your local `.env`, or choose Ollama under **Settings → Manual editor AI & subtitles**. Local models may download on first use. YouTube retrieval still requires internet when planning and transcription run locally.

Gaming analysis requires a vision model, not a text-only planning model. Install one separately, for example `ollama pull llava:7b`, and choose its exact ID under **Settings → Gaming analysis provider**. Hardware requirements vary by model. The connection test checks vision support and makes a real small image request.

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

### Navigation and providers

The five tabs are **Manual Editor**, **AI Gaming Highlights**, **Vertical Shorts**, **Batch Export**, and **Settings**.

Configure API keys only in the backend environment/root `.env`. Keys are not returned by the settings API, stored with analysis/queue data, or entered through the frontend. Settings exposes provider/model names and whether Gemini is configured, plus a connection test. A Gemini test requires approval for one small image request, which can consume paid quota.

Implemented gaming-analysis adapters:

- **Gemini:** timestamped JPEG frames and, when enabled, a bounded MP3 chunk per request through the Gen AI SDK. See Google's [image input](https://ai.google.dev/gemini-api/docs/image-understanding) and [audio input](https://ai.google.dev/gemini-api/docs/audio) documentation.
- **Ollama:** an installed vision model through the [chat API](https://docs.ollama.com/api/chat). It receives frames and measured frame/audio activity. This adapter does not provide audio understanding or dialogue transcription. Text-only models are rejected for gaming analysis.

Other provider adapters are not implemented. A compatible, accessible model must support the required modalities and structured output. Unsupported models fail visibly rather than producing substitute fake results.

### AI Gaming Highlight Finder

1. Load a completed YouTube video or upload an MP4, MKV, WebM, MOV, or M4V gameplay file. Previously loaded sources can be reused.
2. Choose a mode:
   - **Cinematic:** story/cutscene suggestions lasting 5–10 minutes. The source range must be at least five minutes.
   - **Action:** supported fights, combat, chases, and other action evidence, with adjustable minimum/maximum length.
   - **Shorts:** suggestions lasting 15–40 seconds, initially configured for 9:16 export.
   - **Custom:** describe scenes, set minimum/maximum seconds, and choose up to 20 recommendations.
   - **Manual:** open Manual Editor for the original editing cards, or add a local/YouTube clip manually in Batch Export.
3. Optionally choose a smaller analysis range, another model, audio evidence, or proposed removals. Start with a short range to check quality and cost.
4. Click **Check expected usage**. Review chunk/request count, frame count, and audio duration including overlap. Gemini requires explicit cloud approval before analysis. Prices/quotas depend on the provider/model; no monetary estimate is invented.
5. Start analysis. Source progress comes from yt-dlp; analysis progress counts completed chunks. Cancellation stops active async task/subprocess work. In-flight provider usage may still be billed.
6. Preview recommendations and edit their times, name, shape, quality, and metadata. Confirm descriptions and story boundaries against the source footage.
7. Review proposed removals. Amber timeline regions are pending; red regions are approved; rejected regions are excluded. Approve only unwanted footage, preserving dialogue and cinematic pauses.
8. Select clips and add them to **Batch Export**. Only approved, intersecting removal ranges are attached to each clip.

### Long videos and cached analysis

YouTube sources are downloaded once in full to root `storage/sources/` for the new workflow. Local uploads are streamed to disk and deduplicated by content. Several-hour sources can require substantial disk space and an initial wait; this is not a streaming-only downloader.

Analysis divides the selected range into overlapping chunks. Each chunk extracts explicit timestamped frames and measures frame differences and, when enabled, audio energy. Gemini also receives the chunk's audio when available. The original video file is not silently uploaded to the AI provider.

Every model observation/removal must cite supplied frame timestamps inside its own interval. Out-of-range/non-finite times and unsupplied frame references are rejected. Recommendations use validated observations and duration limits. Context can be added to meet a requested length; the selection reason identifies that addition for review.

Completed chunks are cached by source fingerprint, provider/model, and analysis settings. Retries reuse completed chunks and request only missing evidence. Source files, frames, and records remain in ignored local storage. The latest analysis can be recovered after a reload; unsaved result edits, selection, and pending export drafts can be lost on a full page reload.

### Shared batch export

Queue up to 20 recommendations/manual clips. Customize each clip's name, times, 16:9/9:16 shape, resolution/fps, subtitles, fades, volume, and enhancement. Queued subtitles use local faster-whisper; this step does not silently invoke cloud transcription.

**No Commentary Cinematic** resets automatic additions: original game audio, no subtitles/fades, and 1× zoom. Approved cuts remain explicit. Full-frame portrait layout preserves the game image/HUD over a blurred background; center cropping can hide characters or UI and needs review. Automatic subject tracking is not implemented.

The queue reuses the existing FFmpeg engines. Portrait clips first render the approved edit, then compose the phone layout and requested portrait subtitles. Audio content is retained unless you select cuts/fades/volume changes; MP4 export still encodes it as AAC.

Progress comes from rendering callbacks. Remaining time for the active render phase is estimated from observed progress, rather than simulated animation. Download MP4s as they finish. The final ZIP includes successful videos and metadata JSON. Failed items have retry controls; successful items are retained. Submitted queues persist locally; backend restarts mark interrupted work for explicit retry.

### Horizontal video

1. Choose **Manual Editor**, paste a YouTube link, and click **Load video**.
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
npm test
npm run build
npm audit
~~~

This checks TypeScript and creates a local bundle in `frontend/dist/`.

From `backend/`, with FFmpeg, ffprobe, and the virtual environment's Scripts directory on PATH:

~~~powershell
.\.venv\Scripts\python.exe -m pytest tests -q
~~~

Backend tests cover the existing APIs, subtitles, FFmpeg sample renders, enhancement presets, and vertical batches. New tests cover source uploads/deduplication/previews, long-video chunking, evidence/timestamp validation, metadata transport, cloud consent, vision-model requirements, cached retries, cancellation, queue recovery, partial failures/retry, ZIP metadata, and real mixed-aspect renders with audio/video timing checks.

Frontend component tests use Vitest, Testing Library, and jsdom for timestamp controls, cinematic defaults, metadata editing/copying, cloud consent, removal approval, retry controls, and backend-only key configuration. Isolated tests do not replace visual browser testing or live provider evaluation.

During the 2.0 upgrade a public YouTube video was loaded, downloaded, and exported in both orientations using NVIDIA NVENC, with matching audio/video durations and a working ZIP. Live Gemini analysis was not tested because no backend key was configured; live Ollama analysis was not tested because its service/model was unavailable. Browser visual testing was blocked by a saved origin permission; no UI screenshots are included.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| UI opens but API requests fail | Start Uvicorn on port 8000, inspect `/api/health`, and check the Vite proxy. |
| `yt-dlp`, `ffmpeg`, or `ffprobe` not found | Check PATH in the backend terminal. Add `.venv/Scripts` as shown above; reopen terminals after system PATH changes. |
| YouTube metadata/download fails | Check video access/restrictions and logs. Update yt-dlp in the virtual environment if necessary. |
| Gemini key/model error | Replace the placeholder in root `.env`, then check model/API access in Settings. Restart after environment changes. |
| Ollama connection/model error | Start Ollama at `OLLAMA_BASE_URL` and download the selected model. |
| First subtitles are slow | A local Whisper model may be downloading/loading. Try a smaller model or `WHISPER_DEVICE=cpu` for GPU setup issues. |
| Subtitle filter error | Confirm FFmpeg includes `ass`/libass. |
| NVENC unavailable | Check drivers/FFmpeg or use `PREFER_NVENC=false`. CPU encoding is supported. |
| Enhancement missing/slow | Check optional tools; start with Fast Studio and 1080p. Deep AI is resource intensive. |
| Missing `@tag` | Upload the referenced asset and confirm its tag before rendering. |
| Upload size exceeded | Use a smaller asset or adjust `MAX_UPLOAD_MB` locally and restart. |
| Invalid clip times | Use original video times, with end later than start and within the known duration. |
| Old jobs/tags disappear on restart | Legacy manual/vertical jobs and asset records are in memory. New analyses/submitted cinematic queues persist; interrupted work needs retry. |
| Reload loses draft changes | Unsaved result edits/pending queue drafts are browser state. Latest analysis and submitted cinematic queues can be recovered; legacy vertical batch views are not persisted. |
| Disk usage grows | Source sections and exports remain in root `storage/`. Manage those local files when no longer needed. |
| Cinematic mode rejects short footage | It requires at least five minutes. Use Action, Shorts, or Custom for shorter sources/ranges. |
| Vision model unavailable | Install/select an Ollama vision model, or configure an accessible multimodal Gemini model with structured output. |
| No recommended clips | The model found insufficient supported evidence. Try another mode/range; results are not invented to fill the requested count. |
| Analysis fails midway | Check provider quota/model support and retry. Completed cached chunks are reused. |
| Preview is slow | A local browser-compatible proxy is being generated/cached. Long/high-resolution segments can take time. |

## Analysis limitations

- AI can misinterpret scenes, names, and continuity. Frame citations constrain timestamps, not factual certainty. Review footage and metadata before publishing.
- Sparse frames can miss quick action, brief UI changes, or repetition between samples. Frame differences are measured signals, not a guaranteed scene detector.
- Loading, menus, travel, repeated attempts, and inactivity are proposals; no automatic cleanup runs without approved cuts.
- Cinematic recommendations can include surrounding context to reach the requested length. Exact boundaries and standalone story quality need human review.
- Automatic character tracking, verified mission recognition, direct YouTube publishing, generated thumbnails/music, and guaranteed-view predictions are not implemented.
- Provider access, supported models, quota, model quality, and compatible hardware remain external requirements.

## Repository contents and local data

The repository includes application source, tests, dependency manifests, the npm lockfile, frontend configuration, the small shader source, this README, and a safe `.env.example`.

The `.gitignore` excludes actual environment files/credentials, installed dependencies, Python environments/caches, builds, logs, local databases, runtime media, archives, downloaded executables, and AI model weights. Ignoring files does not remove them from your computer.

The app is designed for **local use**: its API has no user authentication and allows broad CORS access. Publishing source to GitHub does not deploy a hosted application. Keep the backend bound to localhost unless you add appropriate deployment controls. Use media you have permission to process.
