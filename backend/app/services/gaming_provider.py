"""Shared multimodal adapter using the existing Gemini SDK and Ollama service."""
from __future__ import annotations

import base64
import io
import json
from typing import Type

import httpx
from google import genai
from google.genai import types
from PIL import Image
from pydantic import BaseModel

from ..config import settings
from ..gaming_models import ChunkFindings, ProviderChoice
from .ai_parser import _strip_json_fences, sanitize_gemini_schema


class ProviderError(RuntimeError):
    pass


def require_key():
    key = settings.gemini_api_key.strip()
    if not key or key == "your_gemini_api_key_here":
        raise ProviderError("Set GEMINI_API_KEY in the backend's root .env and restart, or select a local Ollama vision model.")
    return key


async def ensure_vision(choice: ProviderChoice):
    if choice.provider == "gemini":
        require_key()
        return
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.post(f"{settings.ollama_base_url.rstrip('/')}/api/show", json={"model": choice.model})
            response.raise_for_status()
            if "vision" not in response.json().get("capabilities", []):
                raise ProviderError("Choose an installed Ollama model with vision capability. A text-only model cannot analyze gaming footage.")
    except httpx.HTTPError as exc:
        raise ProviderError("Cannot inspect this Ollama model. Start Ollama and install a vision model, then test the connection.") from exc


async def generate_json(choice: ProviderChoice, prompt: str, images: list[tuple[float, bytes]], audio: bytes | None,
                        schema: Type[BaseModel]) -> BaseModel:
    if choice.provider == "gemini":
        client = genai.Client(api_key=require_key(), http_options=types.HttpOptions(timeout=settings.ai_request_timeout * 1000,
                                                                                 retry_options=types.HttpRetryOptions(attempts=1)))
        parts = [types.Part.from_text(text=prompt)]
        for timestamp, data in images:
            parts.extend([types.Part.from_text(text=f"Frame at original-video time {timestamp:.3f} seconds:"),
                          types.Part.from_bytes(data=data, mime_type="image/jpeg")])
        if audio:
            parts.append(types.Part.from_bytes(data=audio, mime_type="audio/mpeg"))
        try:
            response = await client.aio.models.generate_content(
                model=choice.model, contents=parts,
                config=types.GenerateContentConfig(temperature=0.1, response_mime_type="application/json",
                                                  response_json_schema=sanitize_gemini_schema(schema.model_json_schema())),
            )
            return schema.model_validate_json(_strip_json_fences(response.text or "{}"))
        except Exception as exc:
            # SDK errors may contain request URLs/API keys; never return or log the raw exception.
            status = getattr(exc, "code", None)
            raise ProviderError(f"Gemini analysis request failed{f' (HTTP {status})' if isinstance(status, int) else ''}. Check the backend key, model access, quota, and provider status. Retry can reuse completed chunks.") from None
        finally:
            await client.aio.aclose()
    try:
        async with httpx.AsyncClient(timeout=settings.ai_request_timeout) as client:
            response = await client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json={
                "model": choice.model, "stream": False, "format": schema.model_json_schema(),
                "options": {"temperature": 0.1},
                "messages": [{"role": "user", "content": prompt + "\nFrame times in order: " + json.dumps([t for t, _ in images]),
                              "images": [base64.b64encode(data).decode() for _, data in images]}],
            })
            response.raise_for_status()
            return schema.model_validate_json(_strip_json_fences(response.json()["message"]["content"]))
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise ProviderError("Ollama returned an error or invalid analysis JSON. Check that the chosen vision model is installed and supports structured output.") from None


async def analyze_chunk(choice: ProviderChoice, prompt: str, images: list[tuple[float, bytes]], audio: bytes | None) -> ChunkFindings:
    return await generate_json(choice, prompt, images, audio, ChunkFindings)  # type: ignore[return-value]


class ConnectionResult(BaseModel):
    color: str


async def test_connection(choice: ProviderChoice) -> dict:
    await ensure_vision(choice)
    buffer = io.BytesIO()
    Image.new("RGB", (64, 64), (128, 0, 192)).save(buffer, "JPEG")
    result = await generate_json(choice, "Connection test: inspect this solid-color test image and return its color. No video is being analyzed.",
                                 [(0, buffer.getvalue())], None, ConnectionResult)
    return {"ok": True, "provider": choice.provider, "model": choice.model,
            "message": "Vision request succeeded. Audio analysis is available only with a compatible Gemini model." if choice.provider == "gemini" else "Local vision request succeeded. Analysis uses frames and measured audio activity, not audio understanding.",
            "test_result": result.color}
