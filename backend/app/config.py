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
    gemini_planner_model: str = "gemini-3.5-flash-lite"
    gemini_transcribe_model: str = "gemini-3.5-transcribe"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    whisper_model_size: str = "base"
    whisper_device: str = "auto"

    prefer_nvenc: bool = True
    max_upload_mb: int = 500
    host: str = "127.0.0.1"
    port: int = 8000

    uploads_dir: Path = STORAGE_DIR / "uploads"
    downloads_dir: Path = STORAGE_DIR / "downloads"
    outputs_dir: Path = STORAGE_DIR / "outputs"
    temp_dir: Path = STORAGE_DIR / "temp"

    def ensure_dirs(self) -> None:
        for path in (self.uploads_dir, self.downloads_dir, self.outputs_dir, self.temp_dir):
            path.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
