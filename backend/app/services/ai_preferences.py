"""Persist non-secret preferences separately from OS credentials."""
from __future__ import annotations

import json
from pathlib import Path
import threading
import time

from ..ai_contracts import ProviderChoice, SaveProviderRequest, TaskSettingsRequest
from ..config import settings
from .credential_vault import PROVIDERS, credential_vault

LABELS = {"gemini": "Google Gemini", "openrouter": "OpenRouter", "openai": "OpenAI", "ollama": "Local Ollama"}
_lock = threading.RLock()


class AIPreferences:
    @property
    def path(self) -> Path:
        return settings.ai_settings_dir / "ai-settings.json"

    def read(self):
        if not self.path.is_file():
            return {"default_provider": "gemini", "providers": {}, "advanced": False, "tasks": {}}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(data.get("providers"), dict) or not isinstance(data.get("tasks"), dict):
                raise ValueError()
            return data
        except (ValueError, OSError):
            raise ValueError("Saved AI preferences could not be read. Back up storage/private_settings/ai-settings.json and restore a valid preferences file. OS credentials have not been changed.") from None

    def write(self, data):
        settings.ai_settings_dir.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix(".json.tmp")
        temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        temp.replace(self.path)

    def snapshot(self):
        data = self.read()
        rows = []
        for provider in PROVIDERS:
            row = data["providers"].get(provider, {})
            rows.append({"id": provider, "name": LABELS[provider], "selected_model": row.get("model", ""),
                         "connection": row.get("connection", {"status": "not_tested", "message": "Not tested with the selected model."}),
                         **credential_vault.status(provider)})
        provider = data.get("default_provider", "gemini")
        return {"default": {"provider": provider, "model": data["providers"].get(provider, {}).get("model", "")},
                "providers": rows, "advanced": bool(data.get("advanced")), "tasks": data.get("tasks", {})}

    def save_provider(self, req: SaveProviderRequest):
        with _lock:
            data = self.read()
            row = data["providers"].setdefault(req.provider, {})
            if req.api_key is not None:
                credential_vault.set(req.provider, req.api_key.get_secret_value())
                row["verified"] = {}
                row.pop("connection", None)
            if row.get("model") != req.model and row.get("connection", {}).get("model") != req.model:
                row.pop("connection", None)
            row["model"] = req.model
            if req.make_default:
                data["default_provider"] = req.provider
            self.write(data)
        return self.snapshot()

    def remove_key(self, provider):
        with _lock:
            data = self.read()
            credential_vault.delete(provider)
            row = data["providers"].setdefault(provider, {})
            row["verified"] = {}
            row.pop("connection", None)
            self.write(data)
        return self.snapshot()

    def save_tasks(self, req: TaskSettingsRequest):
        with _lock:
            data = self.read()
            data["advanced"] = req.advanced
            data["tasks"] = {task: choice.model_dump() for task, choice in req.tasks.items() if choice is not None}
            self.write(data)
        return self.snapshot()

    def task_override(self, task: str) -> ProviderChoice | None:
        data = self.read()
        choice = data.get("tasks", {}).get(task) if data.get("advanced") else None
        return ProviderChoice.model_validate(choice) if choice else None

    def resolve(self, task: str, explicit: ProviderChoice | None = None) -> ProviderChoice:
        if explicit is not None:
            return explicit
        if override := self.task_override(task):
            return override
        data = self.read()
        provider = data.get("default_provider", "gemini")
        model = data["providers"].get(provider, {}).get("model", "")
        if not model:
            # Environment support is optional; do not invent a default model list.
            env_field = "gemini_analysis_model" if provider == "gemini" else "ollama_vision_model" if provider == "ollama" else ""
            if env_field in settings.model_fields_set:
                model = getattr(settings, env_field, "")
        if not model:
            raise ValueError("Choose a provider and model in Settings, then save them before using AI.")
        return ProviderChoice(provider=provider, model=model)

    def verification(self, provider: str, model: str):
        return self.read()["providers"].get(provider, {}).get("verified", {}).get(model, {})

    def record_test(self, choice: ProviderChoice, task: str, success: bool, message: str):
        with _lock:
            data = self.read()
            row = data["providers"].setdefault(choice.provider, {})
            if success:
                result = row.setdefault("verified", {}).setdefault(choice.model, {})
                result["text"] = True
                if task in ("vision", "audio"):
                    result["image" if task == "vision" else "audio"] = True
                result["tested_at"] = int(time.time())
            row["connection"] = {"status": "connected" if success else "error", "model": choice.model,
                                 "task": task, "message": message, "tested_at": int(time.time())}
            self.write(data)


ai_preferences = AIPreferences()
