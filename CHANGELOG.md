# Changelog

All notable changes to **StreamCut Studio** are documented in this file.

## [v1.0.0] - 2026-12-23 — Windows Desktop Edition

### Added
- **Standalone Windows 10/11 x64 Desktop Application**:
  - Native Electron desktop window with custom StreamCut Studio application icon, single-instance lock, clean loading/error screens, and zero visible terminal windows during usage.
  - Self-contained PyInstaller backend (`streamcut-backend.exe`) bundling Python, FastAPI, Uvicorn, `yt-dlp`, `faster-whisper`, `google-genai`, and `Pillow`—no manual Python or Node.js installation required.
  - Bundled `ffmpeg.exe`, `ffprobe.exe`, and `node.exe` inside `resources/bin/` for immediate out-of-the-box video processing and YouTube extraction on clean Windows systems.
  - **Windows NSIS Installer** (`StreamCutStudio-v1.0.0-Windows-x64-Setup.exe`) with Start Menu & Desktop shortcuts, custom install path option, and clean Add/Remove Programs uninstaller.
  - **Portable Edition** (`StreamCutStudio-v1.0.0-Windows-x64-Portable.zip`) storing app settings, sources, and exports in a local `StreamCutData/` folder alongside `StreamCut Studio.exe`.
  - Automated GitHub Actions workflow (`.github/workflows/release-windows.yml`) for future Windows x64 builds and tagged releases.
- **Persistent User Data & Update-Safe Credential Storage**:
  - Fixed Windows Credential Manager namespace (`StreamCutStudio/desktop`) so saved API keys survive application updates and version upgrades.
  - Stored settings, cached sources, export queues, and rendered videos in `%LOCALAPPDATA%\StreamCut Studio\data` (installed) or `StreamCutData/` (portable).

### Preserved Features (StreamCut Studio 2.1 Core)
- **Manual Editor (16:9)**: YouTube livestream section download or local/OBS recording import, quick clip selection, natural-language AI edit planning, interactive Human-in-the-Loop edit cards, media tray (`@tag` meme splits, overlays, green screen chromakey, SFX), and 4 animated `.ass` subtitle presets.
- **AI Gaming Highlights**: Chunked evidence analysis across **Cinematic**, **Action**, **Shorts**, and **Custom** modes with smart removal review and YouTube title/description/tag suggestions.
- **Vertical Shorts (9:16)**: Direct timestamp/duration clips, `Blur BG + Zoomed Center` / `Full Vertical Crop`, zoom slider, optional white top banner pill, word-by-word highlight subtitles with live preview, and batch 1–10 shorts ZIP export.
- **Batch Export**: Shared up-to-20 clip export queue with individual retries and ZIP bundling.
- **Multi-Provider AI & Security**: Private OS Credential Manager storage for Google Gemini, OpenRouter, and OpenAI, plus local Ollama & `faster-whisper` offline support.
- **Export Quality & Hardware Acceleration**: `1080p`–`4K60` presets, NVIDIA `h264_nvenc` auto-detection with `libx264` CPU fallback, `Fast Studio`, `Neural Shader` (Vulkan `libplacebo`), and optional `Deep AI 4K` enhancement.
