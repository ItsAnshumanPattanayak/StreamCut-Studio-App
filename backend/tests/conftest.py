"""Tests never read or write the user's real provider credentials."""
import pytest
from app.config import settings
from app.services.credential_vault import credential_vault
from app.services.ai_catalog import model_catalog


class MemoryCredentialBackend:
    name = "Test-only memory credential backend"
    def __init__(self):
        self.values = {}
    def get(self, target):
        return self.values.get(target)
    def set(self, target, value):
        self.values[target] = value
    def delete(self, target):
        self.values.pop(target, None)


@pytest.fixture(autouse=True)
def isolated_ai_configuration(monkeypatch, tmp_path):
    folder = tmp_path / "private_settings"
    folder.mkdir()
    monkeypatch.setattr(settings, "ai_settings_dir", folder)
    monkeypatch.setattr(credential_vault, "backend", MemoryCredentialBackend())
    for name in ("gemini_api_key", "openai_api_key", "openrouter_api_key"):
        monkeypatch.setattr(settings, name, "")
    model_catalog.cache.clear()
    yield
    model_catalog.cache.clear()
