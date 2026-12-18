"""Provider-neutral contracts. No credentials belong in these response models."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

ProviderId = Literal["gemini", "openrouter", "openai", "ollama"]
TaskId = Literal["analysis", "metadata", "editing", "transcript"]


class ProviderChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    provider: ProviderId = "gemini"
    model: str = Field(min_length=1, max_length=200, pattern=r"^[a-zA-Z0-9_.:/+@-]+$")

    @field_validator("model")
    @classmethod
    def not_a_key(cls, value):
        if value.startswith(("sk-", "AIza", "ghp_", "github_pat_")):
            raise ValueError("Enter a model identifier here, not an API key. Use the private API-key field in Settings.")
        return value


class ModelCapabilities(BaseModel):
    text: bool | None = None
    image: bool | None = None
    audio: bool | None = None
    video: bool | None = None
    structured_output: bool | None = None
    source: str = "Not advertised by the model-list API; test the selected task."


class ModelInfo(BaseModel):
    id: str
    name: str
    provider: ProviderId
    owner: str = ""
    description: str = ""
    capabilities: ModelCapabilities = Field(default_factory=ModelCapabilities)
    context_length: int | None = None
    pricing: dict[str, str] = Field(default_factory=dict)
    is_free: bool | None = None
    pricing_source: str = "Not advertised by this provider's models API."


class SaveProviderRequest(ProviderChoice):
    model: str = Field(default="", max_length=200)
    api_key: SecretStr | None = None
    make_default: bool = True

    @field_validator("model")
    @classmethod
    def valid_optional_model(cls, value):
        return ProviderChoice(model=value).model if value else ""

    @field_validator("api_key")
    @classmethod
    def validate_key(cls, value):
        if value is not None:
            raw = value.get_secret_value().strip()
            if not 8 <= len(raw.encode("utf-8")) <= 2400 or any(c.isspace() for c in raw):
                raise ValueError("Enter a valid API key without spaces (8–2400 bytes), or leave the field empty to keep the saved key.")
            return SecretStr(raw)
        return value


class TaskSettingsRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    advanced: bool = False
    tasks: dict[TaskId, ProviderChoice | None] = Field(default_factory=dict)


class ConnectionTestRequest(ProviderChoice):
    task: Literal["text", "vision", "audio"] = "vision"
    cloud_consent: bool = False
