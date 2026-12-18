"""Modular generation adapters. Calls never change the user's selected provider/model."""
from __future__ import annotations

import base64
from contextvars import ContextVar
from decimal import Decimal
import json
from typing import Type

import httpx
from google import genai
from google.genai import types
from pydantic import BaseModel

from ..ai_contracts import ProviderChoice
from ..config import settings
from .ai_catalog import ProviderError, checked_json, model_catalog, provider_error, require_key

usage_ledger: ContextVar[list | None] = ContextVar("streamcut_usage", default=None)


def record_usage(choice, usage):
    ledger = usage_ledger.get()
    if ledger is None or not usage:
        return
    if not isinstance(usage, dict):
        usage = {"input_tokens": getattr(usage, "prompt_token_count", 0),
                 "output_tokens": (getattr(usage, "candidates_token_count", 0) or 0) + (getattr(usage, "thoughts_token_count", 0) or 0)}
    input_tokens = usage.get("input_tokens", usage.get("prompt_tokens", 0)) or 0
    output_tokens = usage.get("output_tokens", usage.get("completion_tokens", 0)) or 0
    cost = usage.get("cost")
    row = {"provider": choice.provider, "model": choice.model,
           "input_tokens": max(0, int(input_tokens)), "output_tokens": max(0, int(output_tokens)),
           "cost_usd": None, "cost_source": "Not returned by provider."}
    if isinstance(cost, (int, float)) and Decimal(str(cost)).is_finite() and cost >= 0:
        row.update(cost_usd=cost, cost_source="Provider-reported usage cost.")
    ledger.append(row)


def validate_response(raw: str, schema: Type[BaseModel], provider: str):
    from .ai_parser import _strip_json_fences
    from .credential_vault import redact_known
    try:
        return schema.model_validate_json(_strip_json_fences(redact_known(raw)))
    except (ValueError, TypeError):
        raise ProviderError(f"{provider} returned incomplete or invalid structured data. Try a model with reliable JSON output, a shorter chunk, or retry. No fake result was substituted.", category="format") from None


class GeminiAdapter:
    async def generate(self, choice, prompt, images, audio, schema):
        from .ai_parser import sanitize_gemini_schema
        client = genai.Client(api_key=require_key("gemini"), http_options=types.HttpOptions(
            timeout=settings.ai_request_timeout*1000, retry_options=types.HttpRetryOptions(attempts=1)))
        parts = [types.Part.from_text(text=prompt)]
        for timestamp, data in images:
            parts.extend([types.Part.from_text(text=f"Frame at original-video time {timestamp:.3f} seconds:"), types.Part.from_bytes(data=data, mime_type="image/jpeg")])
        if audio:
            parts.append(types.Part.from_bytes(data=audio, mime_type="audio/mpeg"))
        try:
            response = await client.aio.models.generate_content(model=choice.model, contents=parts,
                config=types.GenerateContentConfig(response_mime_type="application/json", max_output_tokens=settings.ai_max_output_tokens,
                                                    response_json_schema=sanitize_gemini_schema(schema.model_json_schema())))
            record_usage(choice, getattr(response, "usage_metadata", None))
            return validate_response(response.text or "{}", schema, choice.provider)
        except ProviderError:
            raise
        except Exception as exc:
            code = getattr(exc, "code", None)
            raise provider_error(choice.provider, code if isinstance(code, int) else None) from None
        finally:
            await client.aio.aclose()


class OpenAIAdapter:
    """Official Responses API; no assumption that a model accepts video."""
    async def generate(self, choice, prompt, images, audio, schema):
        content = [{"type": "input_text", "text": prompt}]
        for timestamp, data in images:
            content.extend([{"type": "input_text", "text": f"Original-video frame: {timestamp:.3f} seconds"},
                            {"type": "input_image", "image_url": "data:image/jpeg;base64,"+base64.b64encode(data).decode()}])
        if audio:
            content.append({"type": "input_audio", "audio_url": "data:audio/mpeg;base64,"+base64.b64encode(audio).decode()})
        payload = {"model": choice.model, "store": False, "input": [{"role": "user", "content": content}],
                   "max_output_tokens": settings.ai_max_output_tokens,
                   "text": {"format": {"type": "json_schema", "name": schema.__name__, "schema": schema.model_json_schema(), "strict": False}}}
        try:
            async with httpx.AsyncClient(timeout=settings.ai_request_timeout) as client:
                data = await checked_json(await client.post("https://api.openai.com/v1/responses", json=payload,
                    headers={"Authorization": "Bearer "+require_key("openai"), "Content-Type": "application/json"}), "openai")
            if data.get("status") == "incomplete":
                raise ProviderError("OpenAI stopped before completing JSON. Use a shorter request or increase AI_MAX_OUTPUT_TOKENS in the backend environment.", category="format")
            raw = "".join(part.get("text", "") for output in data.get("output", []) if output.get("type") == "message"
                          for part in output.get("content", []) if part.get("type") == "output_text")
            record_usage(choice, data.get("usage"))
            return validate_response(raw, schema, "OpenAI")
        except httpx.HTTPError:
            raise provider_error("openai") from None


class OpenRouterAdapter:
    """Official OpenRouter chat endpoint; no model list or paid fallback is supplied."""
    async def generate(self, choice, prompt, images, audio, schema):
        if choice.model in ("openrouter/auto", "openrouter/free"):
            raise ProviderError("Choose a specific OpenRouter model instead of an automatic model router, so StreamCut can keep your model and cost choice explicit.")
        content = [{"type": "text", "text": prompt + "\nReturn only valid JSON matching this schema: " + json.dumps(schema.model_json_schema())}]
        for timestamp, data in images:
            content.extend([{"type": "text", "text": f"Original-video frame: {timestamp:.3f} seconds"},
                            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,"+base64.b64encode(data).decode()}}])
        if audio:
            content.append({"type": "input_audio", "input_audio": {"data": base64.b64encode(audio).decode(), "format": "mp3"}})
        payload = {"model": choice.model, "messages": [{"role": "user", "content": content}],
                   "max_tokens": settings.ai_max_output_tokens, "provider": {"allow_fallbacks": False}, "stream": False}
        try:
            async with httpx.AsyncClient(timeout=settings.ai_request_timeout) as client:
                data = await checked_json(await client.post("https://openrouter.ai/api/v1/chat/completions", json=payload,
                    headers={"Authorization": "Bearer "+require_key("openrouter"), "X-Title": "StreamCut Studio 2.1"}), "openrouter")
            if data.get("error"):
                raise provider_error("openrouter", data["error"].get("code"))
            record_usage(choice, data.get("usage"))
            choices = data.get("choices") or []
            if not choices:
                raise provider_error("openrouter")
            return validate_response(choices[0].get("message", {}).get("content") or "{}", schema, "OpenRouter")
        except httpx.HTTPError:
            raise provider_error("openrouter") from None


class OllamaAdapter:
    async def generate(self, choice, prompt, images, audio, schema):
        if audio:
            raise ProviderError("This Ollama adapter supports frames and text/transcripts, not native audio input.")
        try:
            async with httpx.AsyncClient(timeout=settings.ai_request_timeout) as client:
                data = await checked_json(await client.post(settings.ollama_base_url.rstrip("/")+"/api/chat", json={
                    "model": choice.model, "stream": False, "format": schema.model_json_schema(),
                    "options": {"temperature": 0.1}, "messages": [{"role": "user", "content": prompt+"\nFrame times: "+json.dumps([t for t, _ in images]),
                    "images": [base64.b64encode(data).decode() for _, data in images]}]}), "ollama")
            record_usage(choice, {"input_tokens": data.get("prompt_eval_count", 0), "output_tokens": data.get("eval_count", 0), "cost": 0})
            return validate_response(data.get("message", {}).get("content") or "{}", schema, "Ollama")
        except httpx.HTTPError:
            raise provider_error("ollama") from None


ADAPTERS = {"gemini": GeminiAdapter(), "openai": OpenAIAdapter(), "openrouter": OpenRouterAdapter(), "ollama": OllamaAdapter()}


async def generate_json(choice: ProviderChoice, prompt: str, images: list[tuple[float, bytes]], audio: bytes | None, schema: Type[BaseModel]):
    adapter = ADAPTERS.get(choice.provider)
    if adapter is None:
        raise ProviderError("This provider adapter is not installed.")
    return await adapter.generate(choice, prompt, images, audio, schema)


async def ensure_vision(choice: ProviderChoice):
    if choice.provider == "ollama":
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                data = await checked_json(await client.post(settings.ollama_base_url.rstrip("/")+"/api/show", json={"model": choice.model}), "ollama")
                if "vision" not in data.get("capabilities", []):
                    raise ProviderError("Choose an installed Ollama model with vision capability. A text-only model cannot analyze footage.")
            return
        except httpx.HTTPError:
            raise provider_error("ollama") from None
    require_key(choice.provider)
    info = await model_catalog.get(choice)
    if info.capabilities.image is not True or info.capabilities.text is False:
        suggestions = model_catalog.suggestions()
        hint = " Compatible saved choices: " + ", ".join(f"{x['provider']}/{x['model']}" for x in suggestions) if suggestions else " Save/test a vision-capable model in Settings."
        raise ProviderError("This model is text-only or its image capability is not verified. Highlights always need visual evidence. Test image support in Settings; no paid fallback was selected." + hint, category="compatibility")
