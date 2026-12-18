from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]
WORKSPACE_DIR = ROOT_DIR.parent
STORAGE_DIR = ROOT_DIR / "storage"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(WORKSPACE_DIR / ".env"), str(ROOT_DIR / ".env")),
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
    port: int = 8000

    uploads_dir: Path = STORAGE_DIR / "uploads"
    downloads_dir: Path = STORAGE_DIR / "downloads"
    outputs_dir: Path = STORAGE_DIR / "outputs"
    temp_dir: Path = STORAGE_DIR / "temp"
    sources_dir: Path = STORAGE_DIR / "sources"
    analysis_cache_dir: Path = STORAGE_DIR / "analysis_cache"
    export_queue_dir: Path = STORAGE_DIR / "export_queue"
    ai_settings_dir: Path = STORAGE_DIR / "private_settings"
    trusted_origins: list[str] = ["http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:4173", "http://localhost:4173", "http://[::1]:5173"]

    def ensure_dirs(self) -> None:
        for path in (self.uploads_dir, self.downloads_dir, self.outputs_dir, self.temp_dir,
                     self.sources_dir, self.analysis_cache_dir, self.export_queue_dir, self.ai_settings_dir):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
