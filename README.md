# StreamCut Studio 2.1 — Multi-Provider AI and User-Friendly Edition

Turn YouTube livestreams and local gameplay recordings into cinematic videos, action highlights, and vertical shorts. StreamCut Studio 2.1 extends the existing React/FastAPI studio with modular Gemini, OpenRouter and OpenAI support, private in-app key management, live model discovery, and a guided highlight workflow. Existing Ollama support, evidence-based gaming analysis and the reusable batch export queue remain available. The manual editor, dark purple interface, editing tools, export presets, and GPU encoding remain available.

**Developer:** Anshuman Pattanayak

**GitHub:** [ItsAnshumanPattanayak](https://github.com/ItsAnshumanPattanayak)

**Repository:** [StreamCut-Studio-App](https://github.com/ItsAnshumanPattanayak/StreamCut-Studio-App)

## Windows Desktop Edition (v1.0.0)

StreamCut Studio is distributed as a standalone **Windows 10/11 x64** desktop application with **no manual Python, Node.js, or FFmpeg installation required**.

### Download & Install
Download the latest release from [GitHub Releases](https://github.com/ItsAnshumanPattanayak/StreamCut-Studio-App/releases):

1. **Standard Installer (`StreamCutStudio-v1.0.0-Windows-x64-Setup.exe`)**:
   - Run the installer, choose your install folder, and create Start Menu and Desktop shortcuts.
   - Launch **StreamCut Studio** from the Start Menu or Desktop shortcut.
   - Uninstall anytime via **Windows Settings → Apps → Installed apps** (user settings, saved OS credentials, and exported videos are preserved).
2. **Portable Edition (`StreamCutStudio-v1.0.0-Windows-x64-Portable.zip`)**:
   - Extract the ZIP archive anywhere (e.g., `D:\Apps\StreamCutStudio`).
   - Run `StreamCut Studio.exe` directly—no installation required.
   - Because `portable.mode` is included, settings, caches, and rendered exports are stored in a local `StreamCutData\` folder next to the executable.
3. **Verify Checksum (Optional)**:
   ```powershell
   Get-FileHash .\StreamCutStudio-v1.0.0-Windows-x64-Setup.exe -Algorithm SHA256
   ```
   Compare with `SHA256SUMS.txt` attached to the release.

> **Windows SmartScreen Notice:** The v1.0.0 release is unsigned. When running the installer or portable executable for the first time, Windows Defender SmartScreen may display *"Windows protected your PC"*. Click **More info → Run anyway** if you downloaded the file directly from the official GitHub release and verified `SHA256SUMS.txt`.

### Desktop System Requirements
- **OS:** Windows 10 (64-bit) or Windows 11 (64-bit)
- **CPU:** Modern x64 processor (4+ cores recommended for CPU encoding / Whisper transcription)
- **RAM:** 8 GB minimum (16 GB+ recommended for 1440p/4K exports and AI analysis)
- **GPU (Optional):** NVIDIA GeForce GTX 10-series or newer with updated drivers for `h264_nvenc` hardware encoding and CUDA-accelerated `faster-whisper`; Vulkan-compatible GPU for `Neural Shader` (`libplacebo`)
- **Disk Space:** ~1.5 GB for the application + free workspace for downloaded source clips and exported MP4s
- **Bundled Tools:** Python backend runtime, `yt-dlp` + `yt-dlp-ejs`, Node.js runtime, `ffmpeg.exe`, and `ffprobe.exe` are bundled inside the app (see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).

### Persistent Data & Credentials (Desktop)
- **API Keys:** Saved privately in **Windows Credential Manager** under the stable `StreamCutStudio/desktop` namespace so your keys survive app updates.
- **Settings & Exports:** Stored in `%LOCALAPPDATA%\StreamCut Studio\data\storage\` (Installer) or `<portable folder>\StreamCutData\storage\` (Portable). Use **File → Open Exports Folder** or **File → Open App Data & Logs Folder** from the app menu.

### Building the Windows Desktop Release from Source
Prerequisites for developers building installers locally: Python 3.11+, Node.js 22+, FFmpeg/ffprobe on `PATH`, and `desktop/` npm packages installed (`cd desktop && npm ci`).
```powershell
.\desktop\scripts\build_desktop.ps1 -Version "1.0.0"
```
This outputs `StreamCutStudio-v1.0.0-Windows-x64-Setup.exe`, `StreamCutStudio-v1.0.0-Windows-x64-Portable.zip`, and `SHA256SUMS.txt` into `release-artifacts/`. Future releases are also automated via GitHub Actions (`.github/workflows/release-windows.yml`) whenever a `v*.*.*` tag is pushed.

## Key features

- **Private in-app AI Settings:** enter, show/hide, save or remove a provider key. Windows Credential Manager holds saved keys; the frontend receives a fixed mask and status. Each provider remembers a separate key and last saved model.
- **Dynamic model picker:** fetch/search/refresh real provider catalogs or enter an exact model ID manually. Shows maker, advertised/tested capabilities, OpenRouter free/paid status and pricing when available. Nothing is auto-selected.
- **Honest compatibility:** text, images, audio and direct-video support are supported/not supported/not verified, based on actual catalog data or explicit tests. Unknown image support requires an image + text test before gameplay analysis.
- **Optional task models:** use a simple default provider/model, or explicitly assign analysis, metadata, editing and transcript/subtitle preparation separately. No automatic provider/model fallback, paid upgrade or automatic model router.
- **Five-step Highlights:** load gameplay, choose a mode, set clips/duration/model, review usage and click **Find My Highlights**, then review/export. Advanced controls and the small global how-to guide start collapsed.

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
| Source retrieval | Backend Python yt-dlp module with default extras/EJS and a supported JavaScript runtime |
| Cloud AI integration | Google Gen AI SDK; official OpenAI Responses and OpenRouter Chat APIs via HTTPX |
| Private credentials | Windows Credential Manager (native Win32); supported secure OS keyring on other platforms |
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
│   │   ├── ai_api.py              # Trusted local AI settings, catalog, tests and editing
│   │   ├── ai_contracts.py        # Provider, model and task contracts
│   │   ├── local_access.py        # Loopback, Host, Origin and client-header checks
│   │   ├── gaming_api.py         # Source, analysis and export REST API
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
│   │       ├── ai_registry.py     # Gemini, OpenAI, OpenRouter and Ollama adapters
│   │       ├── ai_catalog.py      # Dynamic models, capabilities and prices
│   │       ├── ai_preferences.py  # Non-secret preferences and task choices
│   │       ├── credential_vault.py # Protected OS credentials
│   │       ├── transcript_preparation.py # ASR text preparation, preserved timings
│   │       ├── gaming_provider.py # Shared analysis and connection tests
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
│       ├── studioTypes.ts        # Provider/task contracts and cinematic defaults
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
    ├── private_settings/         # Non-secret provider/model/task preferences
    └── export_queue/             # Submitted queue settings/status
~~~

## System requirements

- **Windows 10/11**, with PowerShell for these instructions.
- **Python 3.11 or newer**, with pip. Dependency wheels vary by Python version; a broadly supported Python release is easiest to set up.
- **Node.js 22 or newer** and npm for the frontend and yt-dlp's YouTube JavaScript support. Use a supported Node LTS release.
- **Git** for cloning.
- **FFmpeg and ffprobe on PATH**, with H.264 encoding, AAC audio, and the `ass`/libass subtitle filter. NVENC and Vulkan/libplacebo support are optional.
- Internet for installation, YouTube downloads, cloud AI, and initial local model/tool downloads.
- Free disk space for source sections and exported videos. 4K and deep enhancement require substantially more resources and time.
- Optional: a Gemini, OpenRouter or OpenAI API key, or Ollama with a downloaded compatible model for AI tasks. Compatible NVIDIA hardware can accelerate NVENC encoding/CUDA transcription; Vulkan enhancement requires compatible hardware and drivers.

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

### 3. Configuration is available in-app

No `.env` file is required for normal setup. After launching, open **Settings**, save a provider key privately, choose a live model and test it as described below.

Advanced users can copy `.env.example` to the project root as `.env` and fill only needed overrides. Keep it private. The settings loader reads an optional `.env` in the project's parent directory followed by the root `.env`; the root takes priority over the parent. Process environment variables override both. `backend/.env` is not a configured lookup location. Restart after environment changes. A saved OS key takes precedence over an environment key for that provider.

### 4. Backend setup

~~~powershell
Set-Location .\backend
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
~~~

Activation is optional when using the environment's Python directly. The backend always launches **its own interpreter with `-m yt_dlp`**, ignoring unrelated system executables. FFmpeg/ffprobe and a supported JavaScript runtime must be discoverable on the backend PATH. Check the installed downloader with:

~~~powershell
$env:Path = "$((Resolve-Path .\.venv\Scripts).Path);$env:Path"
.\.venv\Scripts\python.exe -m yt_dlp --version
~~~

Alternatively, activate it with `.\.venv\Scripts\Activate.ps1` if your PowerShell policy permits activation. Activation also updates PATH for that terminal.

### 5. Frontend setup

Open a second PowerShell terminal in the project root:

~~~powershell
Set-Location .\frontend
npm ci
~~~

## AI provider configuration

1. Open **Settings** and select **Google Gemini**, **OpenRouter**, **OpenAI**, or **Local Ollama**.
2. For a cloud provider, enter its API key and click **Save settings**. You can save the key before selecting a model. **Show/Hide** applies only to your newly entered key. The input clears after save or a provider switch; an existing saved key is never revealed.
3. Click **Refresh models**, search by model or maker, and choose a model. Alternatively enable **Enter a model ID manually** and enter its exact identifier. Click **Save settings** again. Saving makes this the simple default; each provider retains its own last saved model.
4. Select **Image + text** for highlights or **Text only** for metadata/editing. Approve one small cloud request and click **Test connection**. Test requests can consume quota or credits. Optional **Native audio input** tests a small synthetic tone. A successful test verifies only that input with that model/key, not every feature.
5. Switch providers whenever needed. Its saved key/model are reused. **Remove saved key** removes only that provider's OS record. An independently configured environment key remains available and is labelled as such.

| Provider | Key and account | Discovery and generation |
| --- | --- | --- |
| Google Gemini | Create a key in [Google AI Studio](https://aistudio.google.com/apikey); check project access, billing and quotas. Save it under Google Gemini. | Paginated [models API](https://ai.google.dev/api/models), `x-goog-api-key` header; generation through the official Gen AI SDK. |
| OpenRouter | Create a key in [OpenRouter settings](https://openrouter.ai/settings/keys); check balance, free-model limits and model access. Save it under OpenRouter. | [Model catalog](https://openrouter.ai/docs/api/api-reference/models/get-models) and Chat Completions. Specific model only, provider fallbacks disabled; automatic routers are rejected. |
| OpenAI | Create an API key in the [OpenAI API dashboard](https://platform.openai.com/api-keys); check API billing/access separately from any ChatGPT subscription. Save it under OpenAI. | [Models](https://developers.openai.com/api/reference/resources/models/methods/list) and [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create). Requests set `store: false`. |
| Local Ollama | No API key used by this adapter; run Ollama locally with an installed model. | `/api/tags`, `/api/show` and `/api/chat`. Vision capability is required for gameplay. |

### Model compatibility and prices

The app never infers capabilities from fashionable model names. Catalog APIs do not always advertise modalities: Gemini/OpenAI entries commonly show **not verified**. Run the relevant connection test to verify text/image/audio support. A text-only or unverified image model cannot start visual highlight generation; the app offers explicitly saved compatible choices when available. A model must also return valid JSON for the requested task; a successful tiny test cannot guarantee a large analysis will fit its context/output limits.

Capabilities are shown separately for text, images, audio and direct video. Multimodal means supported images + text in this workflow. Even when a catalog advertises video input, **this release analyzes timestamped sampled frames, supported native audio or local ASR transcripts, not raw video uploads**. Unknown audio support uses local faster-whisper transcripts for cloud analysis when audio evidence is enabled. The Ollama adapter uses frames and measured audio energy by default; an explicitly assigned transcript task adds local ASR/text preparation. See [OpenAI audio input](https://developers.openai.com/api/docs/guides/audio-understanding) and [Gemini media guidance](https://ai.google.dev/gemini-api/docs/image-understanding).

OpenRouter displays catalog maker/name, free/paid status and prompt/completion USD per million tokens when reliably available. Missing, dynamic/negative or invalid prices are **unknown**, never assumed free. Free entries still have rate limits and quotas. Gemini/OpenAI model lists generally do not supply prices; check provider billing.

Highlights reviews every selected task's model/request count before cloud approval. When cached token prices exist, it shows an **illustrative token-budget cost**, not a quote or upper bound; media tokenization, reasoning and request fees may differ. Actual tokens and cost are shown only when returned by the provider. Changes to task choices/evidence require a fresh review; the backend validates a signed review token before starting. No automatic provider/model substitution is used on failures or exhausted quotas.

### Optional models for separate tasks

Expand **Advanced Settings · different models for different tasks**, enable separate models and choose only the overrides you need:

- **Gameplay & cutscene analysis:** image-capable model; becomes the Highlights default.
- **YouTube titles & descriptions:** optional text model, e.g. OpenRouter after Gemini analysis. A different model adds up to one request per recommended clip; without an override, metadata reuses the analysis reply.
- **Video editing instructions:** the text model used by **Plan my edits** in Manual Editor. That button sends instructions, duration and tags; its disclosure warns about cloud credits.
- **Transcript & subtitle preparation:** optional text model summarizes local ASR for analysis and proposes subtitle spelling/punctuation corrections. Original word timestamps remain authoritative; models cannot replace timecodes. This can add requests during subtitle exports as well as Highlights. Without an override, no extra text-preparation model is called.

Click **Save task choices**. Leave advanced routing off for a single-provider workflow. This text-preparation setting is distinct from the original editors' speech-recognition selector, which retains **Automatic**, **Local faster-whisper**, and legacy **Gemini audio** behavior.

### Credential storage and local access

Windows saves each key as a protected generic credential in **Windows Credential Manager**, namespaced by the project location and provider. Non-secret models/task choices/test status are stored separately in ignored `storage/private_settings/ai-settings.json`. Moving the project can require re-entering saved keys because the namespace changes. Saved keys are never returned, including through Show/Hide; settings responses contain only a fixed mask and status. No key is saved in browser localStorage, source, export jobs or analysis caches.

Other platforms use `keyring` only with a supported secure OS backend (Secret Service, macOS Keychain, KWallet or Windows). Locked/missing secure storage produces an error; there is **no plaintext fallback**. Backend environment variables remain optional. Existing same-user processes can use the local API; this is not a multi-user hosted authentication system.

AI settings/catalog/test/planning routes require a loopback client, a localhost Host, an approved Origin when present, no cross-site Fetch Metadata, and `X-StreamCut-Client: studio`. CORS is restricted to explicit local development/preview origins. Keep the backend on `127.0.0.1`.

## Optional environment configuration

`.env.example` contains blank provider keys and safe examples only. New UI models are selected from live catalogs, not a hardcoded list.

| Variable | Default / purpose |
| --- | --- |
| `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `OPENAI_API_KEY` | Empty by default. Optional backend-only alternative to OS credentials. |
| `DEFAULT_AI_MODE` | `gemini`; retained for legacy API callers. New UI/task routing uses saved Settings. |
| `GEMINI_PLANNER_MODEL`, `GEMINI_ANALYSIS_MODEL` | Legacy fallback IDs; optional advanced overrides. In-app saved choices are used by the new workflow. |
| `GEMINI_TRANSCRIBE_MODEL` | Legacy Gemini Interactions transcription model; must be accessible and support word timestamps. Cloud failure falls back to local faster-whisper. In-app text preparation does not change this legacy ASR model. |
| `OLLAMA_BASE_URL` | `http://localhost:11434` |
| `OLLAMA_MODEL`, `OLLAMA_VISION_MODEL` | Existing local fallback IDs `qwen2.5:7b`, `llava:7b`; install separately or select another installed model in Settings. |
| `WHISPER_MODEL_SIZE`, `WHISPER_DEVICE` | `base`, `auto`; device `cpu`/`cuda` also supported. |
| `PREFER_NVENC` | `true`; probe NVIDIA encoding, otherwise CPU. |
| `MAX_UPLOAD_MB`, `MAX_SOURCE_UPLOAD_MB` | `500`, `20480`; media-tray vs streamed source limits. |
| `HOST`, `PORT` | `127.0.0.1`, `8000`; pass explicitly to Uvicorn. |
| `ANALYSIS_CHUNK_SECONDS` | `120`, bounded to 30–300 with overlap. |
| `ANALYSIS_FRAMES_PER_CHUNK` | `8`, bounded to 2–16. |
| `ANALYSIS_MAX_HOURS` | `12`; choose a smaller range for longer sources. |
| `AI_REQUEST_TIMEOUT`, `AI_MAX_OUTPUT_TOKENS` | `180` seconds, `8192` maximum generated tokens per new adapter request. |
| `TRUSTED_ORIGINS` | JSON list for explicit local frontend origins if changing the default ports. |

### Optional local AI setup

With Ollama installed, download the planning model:

~~~powershell
ollama pull qwen2.5:7b
~~~

Ensure Ollama is running. If it is not already an active app/service, run this in another terminal:

~~~powershell
ollama serve
~~~

Choose **Local Ollama** in Settings, select an installed model and save it. Local models may download on first use. YouTube retrieval still requires internet when planning and transcription run locally.

Gaming analysis requires a vision model, not a text-only planning model. Install one separately, for example `ollama pull llava:7b`, and choose its exact ID in **Settings**. Hardware requirements vary by model. The connection test checks vision support and makes a real small image request.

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

### Navigation and the five-step Highlight Finder

The five tabs are **Manual Editor**, **AI Gaming Highlights**, **Vertical Shorts**, **Batch Export**, and **Settings**. Each has a short purpose description. Expand **How to use StreamCut Studio** for a short guide; complex controls stay in collapsible sections.

1. **Load gameplay:** paste a YouTube link, upload MP4/MKV/WebM/MOV/M4V, or reuse a cached source.
2. **Choose a mode:** Cinematic finds story/cutscene suggestions of 5–10 minutes (range must be at least 5 minutes); Action targets battles/chases with adjustable duration; Shorts uses 15–40 seconds and portrait export; Custom follows your scene instructions and duration.
3. **Choose clips, duration and AI:** select up to 20 recommendations and an image-capable model. Advanced Settings holds the analysis range, audio evidence and removal proposals.
4. **Find My Highlights:** the page automatically checks expected usage without generating AI content. Review listed tasks, request counts, evidence and costs/unknown pricing. Approve cloud usage, then click **Find My Highlights**. Progress reports actual source download and completed chunks; cancellation stops active async/subprocess work. In-flight provider requests can still be billed.
5. **Review and export:** preview clips, check exact boundaries and scene descriptions, edit/copy each metadata field, choose quality/shape/preset and select clips for Batch Export. Proposed removals require approval: amber is pending, red is approved. Only approved intersecting cuts are queued. Precise times and metadata always need human review.

### Long videos and cached analysis

YouTube sources are downloaded once in full to root `storage/sources/` for the new workflow. Local uploads are streamed to disk and deduplicated by content. Several-hour sources can require substantial disk space and an initial wait; this is not a streaming-only downloader.

Analysis divides the selected range into overlapping chunks. Each chunk extracts explicit timestamped frames and measures frame differences and, when enabled, audio energy. A cloud model receives native chunk audio only when that capability is advertised or explicitly verified; otherwise enabled audio evidence uses a local transcript. An optional transcript override can summarize it. The original video file is not silently uploaded to the AI provider.

Every model observation/removal must cite supplied frame timestamps inside its own interval. Out-of-range/non-finite times and unsupplied frame references are rejected. Recommendations use validated observations and duration limits. Context can be added to meet a requested length; the selection reason identifies that addition for review.

Completed chunks are cached by source fingerprint, provider/model, and analysis settings. Retries reuse completed chunks and request only missing evidence. Source files, frames, and records remain in ignored local storage. The latest analysis can be recovered after a reload; unsaved result edits, selection, and pending export drafts can be lost on a full page reload.

### Shared batch export

Queue up to 20 recommendations/manual clips. Customize each clip's name, times, 16:9/9:16 shape, resolution/fps, subtitles, fades, volume, and enhancement. Queued subtitles use local faster-whisper; an explicitly configured advanced transcript model can additionally prepare spelling and consume cloud credits. Check Settings before exporting.

**No Commentary Cinematic Gaming** uses 16:9 and resets additions: original game audio, no subtitles/fades, and 1× zoom. **Vertical Gaming Shorts** selects 9:16, full-frame layout and the same original-audio defaults. **Custom Editing** keeps current choices. Presets preserve times, cuts and resolution; all controls remain editable. Full-frame portrait layout preserves the game image/HUD over a blurred background; center cropping can hide characters or UI and needs review. Automatic subject tracking is not implemented.

The queue reuses the existing FFmpeg engines. Portrait clips first render the approved edit, then compose the phone layout and requested portrait subtitles. Audio content is retained unless you select cuts/fades/volume changes; MP4 export still encodes it as AAC.

Progress comes from rendering callbacks. Remaining time for the active render phase is estimated from observed progress, rather than simulated animation. Download MP4s as they finish. The final ZIP includes successful videos and metadata JSON. Failed items have retry controls; successful items are retained. Submitted queues persist locally; backend restarts mark interrupted work for explicit retry.

### Horizontal video

1. Choose **Manual Editor**. Use **YouTube link** and **Load video**, or choose **Local / OBS recording** and load an MP4, MKV, MOV, WebM or M4V file. Local recordings are copied to ignored local storage and can be reused; no YouTube download is made. All editing, subtitles, media overlays and GPU export tools use the existing pipeline.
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
- AI planning sends instructions to your saved editing provider/model. The original editors retain optional legacy Gemini speech recognition, which uploads audio slices and falls back to local Whisper on failure. Choose local speech recognition and leave transcript task overrides off to avoid cloud subtitle processing.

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

Frontend component tests use Vitest, Testing Library, and jsdom for timestamp controls, cinematic defaults, metadata editing/copying, cloud consent, removal approval, retry controls, in-app key save/show/hide/removal, independent provider/model switching, dynamic catalog search/refresh/manual IDs, unknown capabilities/prices, advanced task routing and presets. Isolated tests do not replace visual browser testing or live provider evaluation.

The 2.1 upgrade adds mock-backed tests for all three cloud provider contracts, paginated discovery/caching, tri-state modalities/pricing, secure storage boundaries, redacted validation/errors, trusted local endpoints, signed task reviews, mixed Gemini analysis/OpenRouter metadata/OpenAI transcript routing, cache reuse and unchanged subtitle timings. The test suite uses an isolated memory vault and temporary preferences; it never reads/writes your real provider credentials.

Current verification: **79 backend tests and 19 frontend component tests**, TypeScript/production build and npm dependency audit. Real FFmpeg integration tests cover mixed horizontal/portrait exports, local Manual Editor input, approved cuts, audio/video timing, retry and ZIP metadata. The earlier 2.1 release also verified a native Windows Credential Manager round-trip and live public OpenRouter discovery.

No valid Gemini/OpenAI/OpenRouter keys or live Ollama service were available for end-to-end AI verification; generation results are tested with explicit test fixtures only. Production contains no fake-result fallback. Live model access, output quality, quota and billing still require testing with your own accounts. Browser visual verification was blocked by a saved origin permission; component tests/build do not replace a visual review. No screenshots are included because none could be verified. The earlier 2.0 release also verified a real public YouTube source and both orientations with NVENC and matching audio/video durations.

## Troubleshooting

| Problem | What to check |
| --- | --- |
| UI opens but API requests fail | Start Uvicorn on port 8000, inspect `/api/health`, and check the Vite proxy. |
| Downloader, FFmpeg or ffprobe not found | Install backend requirements in its own environment; check `python -m yt_dlp --version`. Put FFmpeg/ffprobe and Node 22+ on the backend PATH and restart. A system `yt-dlp.exe` version is irrelevant to the app. |
| YouTube metadata/download fails or HTTP 403 | See the download reliability guide below. Check Settings → Check for yt-dlp Updates; use your original local recording when a source is restricted. |
| Invalid key or permissions | Select the provider in Settings, replace/save its key and test the selected model. Check account/project access. |
| Model list is empty/unavailable | Save the key first, refresh; check network/account permissions or enter an exact model ID and test it. |
| Image support not verified | Run Image + text connection test; use a saved image-capable choice. Text-only models cannot inspect gameplay. |
| Credits/quota/rate limit reached | Check provider billing/limits or wait. Choose any alternative yourself; no automatic model/provider switch occurs. |
| OS credential store locked/unavailable | Unlock/fix your OS credential store, or configure an optional backend environment key. No plaintext key file is created. |
| Settings returns 403 | Use the local app at its configured origin with the backend on loopback. Custom ports need explicit trusted origins. |
| Usage review expired/changed | Review again after changing task models, capabilities, range or evidence settings; approve the updated tasks. |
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
| Vision model unavailable | Install/select an Ollama vision model, or save/test an accessible image-capable Gemini/OpenRouter/OpenAI model that returns valid structured output. |
| No recommended clips | The model found insufficient supported evidence. Try another mode/range; results are not invented to fill the requested count. |
| Analysis fails midway | Check provider quota/model support and retry. Completed cached chunks are reused. |
| Preview is slow | A local browser-compatible proxy is being generated/cached. Long/high-resolution segments can take time. |

## YouTube download reliability and local recordings

The downloader uses the Python environment running the backend (`sys.executable -m yt_dlp`), not a bare `yt-dlp` command from PATH. During this fix, the machine had a system executable reporting **2026.08.19**, a separate backend package reporting **2026.12.06**, and no backend EJS package. The commands were resolving the old system executable. The backend package was updated from the official PyPI project to **2026.12.12** with its default extras, including **yt-dlp-ejs 0.9.0**. The global executable is left untouched and is now ignored.

The fresh baseline began transferring the user's video rather than reproducing the earlier 403; that diagnostic was stopped after 100 seconds and is not reported as a completed download. An expired media URL was not proven as the original cause. The confirmed defect was the uncontrolled downloader executable/version; stale dependencies and remote FFmpeg section delivery can also make these failures intermittent.

### Runtime, formats and fresh URLs

- Install backend requirements with `yt-dlp[default]`, which includes the project's EJS support. The backend explicitly enables an installed Node runtime. Current yt-dlp guidance requires **Node 22+**; yt-dlp also supports Deno through its normal discovery. See the official [EJS setup guide](https://github.com/yt-dlp/yt-dlp/wiki/EJS).
- Every attempt passes the original YouTube page URL to a new yt-dlp process. The app does not save or reuse signed media URLs, use `--load-info-json`, or pass cached media URLs directly into FFmpeg. User yt-dlp config files are ignored so they cannot silently alter behavior.
- Downloads prefer MP4 video + M4A audio, with bounded alternative video/audio formats. `YOUTUBE_SOURCE_HEIGHT` defaults to **1080** independently of final export resolution. A 60 fps export prefers an available 60 fps source; it does not raise the source-resolution cap or guarantee native source fps. There is no uncapped `/best` alternative.
- FFmpeg and ffprobe are required. Installed FFmpeg **9.0.2** decoded the tested source and created H.264/AAC output. Section downloads retain keyframe processing, and downloaded media is probed before reporting success.
- Temporary transfer/403/time-out failures get **at most two application attempts**, each with fresh extraction and a distinct output file. yt-dlp request/fragment/extractor retries are also bounded to one. Permanent access errors stop without repeated attempts. A total download timeout defaults to **1800 seconds**, configurable with `YOUTUBE_DOWNLOAD_TIMEOUT`; cancellation terminates the downloader and its FFmpeg child on Windows.
- Technical output handles newline and carriage-return FFmpeg progress. Normal errors give practical next steps. Technical details remain collapsed and are redacted for signed URLs, credentials, authentication headers, IP addresses and network host identifiers.

### Full-video fallback requires approval

After an eligible section failure, Manual Editor offers **Try a full-video download and local trim**. Check the ownership/permission and full-download approval box, then click **Retry with approved full-video fallback**. The backend defaults this permission to false. A retry first attempts the section again; only an eligible repeated failure triggers a normal full-source download, validation and local FFmpeg trim. Successful full sources are cached for reuse. Long livestreams can require substantial bandwidth, disk space and time.

Vertical Shorts has the same explicit per-link permission in **YouTube download options**, defaulting off. A new link requires its own approval. Full-source analysis/export in Highlights and Batch Export continues to use the shared source cache.

The fallback does not bypass access restrictions. No browser cookies, login tokens, proxy rotation, geo bypass or DRM workarounds are introduced. Private, removed, members-only, region/age-gated or otherwise unavailable content may remain unavailable. Use your original authorized OBS/local recording in Manual Editor instead. A full-source fallback is not guaranteed to solve an HTTP 403.

### Check and update the correct installation

Open **Settings → YouTube downloader → Check for yt-dlp Updates**. This contacts the official [yt-dlp PyPI project](https://pypi.org/project/yt-dlp/), compares the backend package against the latest stable version, and shows Node/EJS/FFmpeg information. It never installs software automatically. Expand **Tool details & update instructions** for commands.

From the project root, stop the backend, update its environment, then restart:

~~~powershell
.\backend\.venv\Scripts\python.exe -m pip install --index-url https://pypi.org/simple --upgrade "yt-dlp[default]"
.\backend\.venv\Scripts\python.exe -m yt_dlp --version
~~~

If the environment was created without pip, use uv:

~~~powershell
uv pip install --python backend/.venv/Scripts/python.exe --index-url https://pypi.org/simple --upgrade "yt-dlp[default]"
~~~

Do not assume `yt-dlp --version` checks the backend: it can resolve another system installation. Updating the backend package and reloading the source are the first steps; source/account access still matters.

### Live test for this fix

The user-authorized livestream [cuw7NQtJioc](https://www.youtube.com/live/cuw7NQtJioc), **00:04:40–00:10:25**, actually downloaded with the updated backend module. ffprobe confirmed **345.000 seconds for both H.264 video and AAC audio, zero start offsets, 1920×1080 and 60 fps**. Decoding checks passed at the beginning and end. No full-video fallback, cookies or access bypass was used. The clip remains in ignored local `storage/downloads/`, not GitHub. Availability can change; this is a verified test result, not a guarantee for future requests.

Automated tests cover one fresh retry, permanent-access refusal, no full fallback without approval, authorized fallback/local trimming with audio, long FFmpeg progress output, redacted diagnostics, trusted update checks, and real Manual Editor rendering from a local recording without YouTube calls. Full-livestream fallback was not needed; that path was tested with an isolated sample and mocked download failure.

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

The app is designed for **local use**: its media/render API has no user authentication; AI configuration endpoints enforce trusted local access and CORS uses explicit local origins. Publishing source to GitHub does not deploy a hosted application. Keep the backend bound to localhost unless you add appropriate deployment controls. Use media you have permission to process.
