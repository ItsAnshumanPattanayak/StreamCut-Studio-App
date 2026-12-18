"""Live provider catalogs with conservative, evidence-labelled capability information."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
import time

import httpx

from ..ai_contracts import ModelCapabilities, ModelInfo, ProviderChoice
from ..config import settings
from .credential_vault import credential_vault, redact_known
from .ai_preferences import ai_preferences


class ProviderError(RuntimeError):
    def __init__(self, message: str, *, status: int | None = None, category: str = "provider"):
        super().__init__(message)
        self.status, self.category = status, category


def provider_error(provider: str, status: int | None = None):
    label = {"gemini": "Gemini", "openai": "OpenAI", "openrouter": "OpenRouter", "ollama": "Ollama"}.get(provider, provider)
    if status in (401, 403):
        return ProviderError(f"{label} rejected the key or account permissions. Check the saved key and model access in Settings.", status=status, category="authentication")
    if status in (402, 429):
        return ProviderError(f"{label} credits, quota, or rate limit was reached. Check your account or wait before retrying. StreamCut has not switched models or providers.", status=status, category="quota")
    if status == 404:
        return ProviderError(f"This {label} model or endpoint is unavailable. Refresh models and select one accessible to your account.", status=status, category="model")
    if status in (400, 422):
        return ProviderError(f"{label} could not use this model for the requested input/output. Test its text/image compatibility in Settings or select a compatible model. No provider/model fallback was used.", status=status, category="compatibility")
    return ProviderError(f"{label} is unavailable or returned an invalid response. Check the connection and retry. No model/provider was changed.", status=status)


def require_key(provider: str = "gemini") -> str:
    key = credential_vault.get(provider)
    if not key:
        raise ProviderError(f"Add and save your {provider} API key in Settings, or use the optional backend environment variable.", category="authentication")
    return key


async def checked_json(response: httpx.Response, provider: str):
    if not response.is_success:
        raise provider_error(provider, response.status_code)
    try:
        return response.json()
    except ValueError:
        raise provider_error(provider) from None


def clean(value, maximum=3000):
    return redact_known(str(value or ""))[:maximum]


def capabilities(item: dict) -> ModelCapabilities:
    raw = item.get("capabilities") or {}
    caps = ModelCapabilities()
    for name in ("text", "image", "audio", "video", "structured_output"):
        value = raw.get(name)
        if isinstance(value, bool):
            setattr(caps, name, value)
    architecture = item.get("architecture") or {}
    inputs = architecture.get("input_modalities") or item.get("input_modalities") or item.get("inputModalities") or item.get("supportedInputModalities")
    outputs = architecture.get("output_modalities") or item.get("output_modalities") or item.get("outputModalities")
    if isinstance(inputs, list):
        for name in ("image", "audio", "video"):
            setattr(caps, name, name in [str(x).lower() for x in inputs])
    if isinstance(outputs, list):
        caps.text = "text" in [str(x).lower() for x in outputs]
    parameters = item.get("supported_parameters")
    if isinstance(parameters, list):
        caps.structured_output = any(p in parameters for p in ("structured_outputs", "response_format"))
    if any(getattr(caps, n) is not None for n in ("text", "image", "audio", "video", "structured_output")):
        caps.source = "Provider model-list metadata (availability and capabilities may vary by account)."
    return caps


def normalize_model(provider: str, item: dict) -> ModelInfo | None:
    name = item.get("id") or item.get("name", "").removeprefix("models/")
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z0-9_.:/+@-]{1,200}", name):
        return None
    if redact_known(name) != name:
        return None
    pricing, invalid = {}, False
    for field, value in (item.get("pricing") or {}).items():
        try:
            number = Decimal(str(value))
            if not number.is_finite() or number < 0:
                invalid = True
            else:
                pricing[str(field)] = str(value)
        except InvalidOperation:
            invalid = True
    free = None
    if provider == "openrouter" and {"prompt", "completion"}.issubset(pricing) and not invalid:
        free = all(Decimal(v) == 0 for v in pricing.values())
    return ModelInfo(id=name, name=clean(item.get("displayName") or item.get("display_name") or item.get("name") or name, 200),
                     provider=provider, owner=clean(item.get("owned_by") or item.get("provider") or (name.split("/")[0] if provider == "openrouter" else provider), 100),
                     description=clean(item.get("description")), capabilities=capabilities(item),
                     context_length=item.get("context_length") or item.get("inputTokenLimit"), pricing=pricing, is_free=free,
                     pricing_source="OpenRouter catalog; USD per token for prompt/completion. Other fields use their provider-defined units." if pricing else "Pricing is not advertised by this models API.")


class ModelCatalog:
    def __init__(self):
        self.cache: dict[str, tuple[float, list[ModelInfo]]] = {}

    def invalidate(self, provider):
        self.cache.pop(provider, None)

    def cached(self, provider):
        return self.cache.get(provider, (0, []))[1]

    def verified(self, model: ModelInfo):
        result = model.model_copy(deep=True)
        tested = ai_preferences.verification(model.provider, model.id)
        for name in ("text", "image", "audio", "video"):
            if tested.get(name) is True:
                setattr(result.capabilities, name, True)
                result.capabilities.source += f" {name.title()} input/output verified by an explicit connection test."
        return result

    async def list(self, provider, refresh=False):
        if provider in self.cache and not refresh and time.monotonic()-self.cache[provider][0] < 300:
            return [self.verified(m) for m in self.cache[provider][1]]
        items = []
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                if provider == "gemini":
                    key = require_key(provider)
                    token = None
                    seen = set()
                    for _ in range(50):
                        params = {"pageSize": 100}
                        if token:
                            params["pageToken"] = token
                        data = await checked_json(await client.get("https://generativelanguage.googleapis.com/v1beta/models", headers={"x-goog-api-key": key}, params=params), provider)
                        items.extend(data.get("models", []))
                        token = data.get("nextPageToken")
                        if not token or token in seen:
                            break
                        seen.add(token)
                elif provider in ("openrouter", "openai"):
                    base = "https://openrouter.ai/api/v1" if provider == "openrouter" else "https://api.openai.com/v1"
                    key = credential_vault.get(provider) if provider == "openrouter" else require_key(provider)
                    headers = {"Authorization": f"Bearer {key}"} if key else {}
                    data = await checked_json(await client.get(base+"/models", headers=headers), provider)
                    items = data.get("data", [])
                elif provider == "ollama":
                    data = await checked_json(await client.get(settings.ollama_base_url.rstrip("/")+"/api/tags"), provider)
                    items = [{"id": i.get("name"), "name": i.get("name"), "owned_by": "local Ollama"} for i in data.get("models", [])]
                else:
                    raise ValueError("Unknown AI provider.")
        except httpx.HTTPError:
            raise provider_error(provider) from None
        models = [model for item in items if isinstance(item, dict) and (model := normalize_model(provider, item)) is not None]
        self.cache[provider] = (time.monotonic(), sorted(models, key=lambda m: m.name.lower()))
        return [self.verified(m) for m in self.cache[provider][1]]

    async def get(self, choice: ProviderChoice):
        try:
            models = await self.list(choice.provider)
        except ProviderError as exc:
            if exc.category in ("authentication", "quota") and not ai_preferences.verification(choice.provider, choice.model):
                raise
            models = []
        return next((m for m in models if m.id == choice.model), self.verified(ModelInfo(id=choice.model, name=choice.model, provider=choice.provider)))

    def suggestions(self):
        result = []
        snapshot = ai_preferences.snapshot()
        for row in snapshot["providers"]:
            if not row["selected_model"] or (not row["has_key"] and row["id"] != "ollama"):
                continue
            choice = ProviderChoice(provider=row["id"], model=row["selected_model"])
            info = self.verified(next((m for m in self.cached(choice.provider) if m.id == choice.model), ModelInfo(id=choice.model, name=choice.model, provider=choice.provider)))
            if info.capabilities.image and info.capabilities.text is not False:
                result.append(choice.model_dump())
        return result


model_catalog = ModelCatalog()
