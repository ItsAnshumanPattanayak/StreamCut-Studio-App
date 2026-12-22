from __future__ import annotations

import os
import sys
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


def _resolve_root_dir() -> Path:
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


ROOT_DIR = _resolve_root_dir()
WORKSPACE_DIR = ROOT_DIR.parent

_DATA_DIR_ENV = os.environ.get("STREAMCUT_DATA_DIR", "").strip()
if _DATA_DIR_ENV:
    DATA_DIR = Path(_DATA_DIR_ENV).resolve()
    STORAGE_DIR = DATA_DIR / "storage"
elif getattr(sys, "frozen", False):
    local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    DATA_DIR = Path(local_app) / "StreamCut Studio" / "data"
    STORAGE_DIR = DATA_DIR / "storage"
else:
    DATA_DIR = ROOT_DIR
    STORAGE_DIR = ROOT_DIR / "storage"

_RESOURCES_DIR_ENV = os.environ.get("STREAMCUT_RESOURCES_DIR", "").strip()
RESOURCES_DIR = Path(_RESOURCES_DIR_ENV).resolve() if _RESOURCES_DIR_ENV else ROOT_DIR

BUNDLED_BIN_DIR = RESOURCES_DIR / "bin"
WRITABLE_BIN_DIR = (DATA_DIR / "bin") if (_DATA_DIR_ENV or getattr(sys, "frozen", False)) else (ROOT_DIR / "bin")

_FRONTEND_DIR_ENV = os.environ.get("STREAMCUT_FRONTEND_DIR", "").strip()
if _FRONTEND_DIR_ENV:
    FRONTEND_DIST_DIR: Path | None = Path(_FRONTEND_DIR_ENV).resolve()
elif (RESOURCES_DIR / "frontend").is_dir():
    FRONTEND_DIST_DIR = RESOURCES_DIR / "frontend"
elif (ROOT_DIR / "frontend_dist").is_dir():
    FRONTEND_DIST_DIR = ROOT_DIR / "frontend_dist"
else:
    FRONTEND_DIST_DIR = None


def is_desktop_mode() -> bool:
    return bool(
        getattr(sys, "frozen", False)
        or os.environ.get("STREAMCUT_DESKTOP") == "1"
        or _DATA_DIR_ENV
    )


def inject_bundled_bin_to_path() -> None:
    """Prepend bundled and writable bin directories to PATH so ffmpeg, ffprobe, and node resolve cleanly."""
    current = os.environ.get("PATH", "")
    parts = [p for p in current.split(os.pathsep) if p]
    for candidate in (WRITABLE_BIN_DIR, BUNDLED_BIN_DIR):
        c_str = str(candidate)
        if candidate.is_dir() and c_str not in parts:
            parts.insert(0, c_str)
    os.environ["PATH"] = os.pathsep.join(parts)


inject_bundled_bin_to_path()

_ENV_FILES: list[str] = []
if is_desktop_mode():
    _ENV_FILES.append(str(DATA_DIR / ".env"))
else:
    _ENV_FILES.extend([str(WORKSPACE_DIR / ".env"), str(ROOT_DIR / ".env")])


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=tuple(_ENV_FILES),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    default_ai_mode: str = "gemini"
    gemini_api_key: str = ""
    openai_api_key: str = ""
    openrouter_api_key: str = ""
    gemini_planner_model: str = "gemini-3.5-flash-lite"
    gemini_transcribe_model: str = "gemini-3.5-transcribe"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    whisper_model_size: str = "base"
    whisper_device: str = "auto"

    # Keys remain in the backend environment, never in persisted analysis jobs.
    gemini_analysis_model: str = "gemini-3.5-flash-lite"
    ollama_vision_model: str = "llava:7b"
    analysis_chunk_seconds: int = 120
    analysis_frames_per_chunk: int = 8
    analysis_max_hours: int = 12
    ai_request_timeout: int = 180
    ai_max_output_tokens: int = 8192
    max_source_upload_mb: int = 20480
    youtube_source_height: int = 1080
    youtube_download_timeout: int = 1800

    prefer_nvenc: bool = True
    max_upload_mb: int = 500
    host: str = "127.0.0.1"
    port: int = int(os.environ.get("STREAMCUT_PORT") or os.environ.get("PORT") or "8000")

    uploads_dir: Path = STORAGE_DIR / "uploads"
    downloads_dir: Path = STORAGE_DIR / "downloads"
    outputs_dir: Path = STORAGE_DIR / "outputs"
    temp_dir: Path = STORAGE_DIR / "temp"
    sources_dir: Path = STORAGE_DIR / "sources"
    analysis_cache_dir: Path = STORAGE_DIR / "analysis_cache"
    export_queue_dir: Path = STORAGE_DIR / "export_queue"
    ai_settings_dir: Path = STORAGE_DIR / "private_settings"
    trusted_origins: list[str] = [
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:4173",
        "http://localhost:4173",
        "http://[::1]:5173",
    ]

    def model_post_init(self, __context) -> None:
        for origin in (f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}"):
            if origin not in self.trusted_origins:
                self.trusted_origins.append(origin)

    def ensure_dirs(self) -> None:
        for path in (
            self.uploads_dir,
            self.downloads_dir,
            self.outputs_dir,
            self.temp_dir,
            self.sources_dir,
            self.analysis_cache_dir,
            self.export_queue_dir,
            self.ai_settings_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
