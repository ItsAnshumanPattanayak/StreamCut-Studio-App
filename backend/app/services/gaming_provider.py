"""Compatibility facade for the modular 2.1 provider registry."""
import io
from google import genai  # Kept available for existing SDK integration tests.
import httpx
from PIL import Image
from pydantic import BaseModel

from ..ai_contracts import ProviderChoice
from ..gaming_models import ChunkFindings
from .ai_catalog import ProviderError, require_key
from .ai_preferences import ai_preferences
from .ai_registry import ensure_vision, generate_json
from .processes import run_process, safe_error


async def analyze_chunk(choice: ProviderChoice, prompt, images, audio) -> ChunkFindings:
    return await generate_json(choice, prompt, images, audio, ChunkFindings)


class ConnectionResult(BaseModel):
    answer: str


async def test_connection(choice: ProviderChoice):
    task = getattr(choice, "task", "vision")
    images, audio = [], None
    if choice.provider == "ollama" and task == "vision":
        await ensure_vision(choice)
    if task == "vision":
        buffer = io.BytesIO()
        Image.new("RGB", (64, 64), (128, 0, 192)).save(buffer, "JPEG")
        images = [(0, buffer.getvalue())]
        prompt = "Connection test. Identify the dominant color of this solid-color test image in answer. This is not gameplay."
    elif task == "audio":
        audio, _ = await run_process("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=0.2", "-c:a", "libmp3lame", "-f", "mp3", "pipe:1")
        prompt = "Connection test. Describe the supplied short synthetic audio tone in answer. Do not claim this is speech."
    else:
        prompt = "Connection test. Return JSON with answer set to connected. Do not include any credentials."
    try:
        result = await generate_json(choice, prompt, images, audio, ConnectionResult)
        message = f"{choice.provider} accepted {task} input and returned validated text JSON with the selected model."
        ai_preferences.record_test(choice, task, True, message)
        return {"ok": True, "provider": choice.provider, "model": choice.model, "message": message, "test_result": result.answer}
    except Exception as exc:
        ai_preferences.record_test(choice, task, False, safe_error(exc))
        raise
