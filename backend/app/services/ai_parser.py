from __future__ import annotations

import copy
import json
import re
from typing import Any, Optional

import httpx
from google import genai
from google.genai import types

from ..config import settings
from .credential_vault import credential_vault
from ..models import AIMode, EditPlan, ParsePromptResponse, format_timestamp


SYSTEM_INSTRUCTION = """You are StreamCut Studio's AI Video Editing Planner.
Convert the user's natural language video editing instructions for a 1-to-3-hour YouTube livestream into a valid JSON EditPlan matching the provided JSON schema.

Rules:
1. All timestamps must be in HH:MM:SS (or HH:MM:SS.mmm) format relative to the original livestream.
   - Example: "1:30:00" -> "01:30:00", "5:20" -> "00:05:20".
2. `trim_range` is REQUIRED and defines the main start and end of the livestream clip to keep.
   - If the user doesn't specify a trim range, default to "00:00:00" to the video duration (or "00:10:00" if unknown).
3. `cut_segments` lists dead air, pauses, or middle ranges to remove from inside `trim_range`.
4. `subtitle_windows` lists ONLY the specific time ranges where animated subtitles are requested.
   - Allowed `style` values: "gaming_pop", "karaoke_highlight", "neon_glow", "minimal_clean".
   - Map "Gaming Pop" -> "gaming_pop", "Karaoke" -> "karaoke_highlight", "Neon" -> "neon_glow", "Minimal" -> "minimal_clean".
5. `meme_insertions` are for "split at TIMESTAMP and insert @tag" actions.
   - Keep the `@` prefix on `asset_tag` (e.g., "@meme1").
   - If the prompt mentions a fade/crossfade transition around the insertion or overall, reflect it in `transition` or `fade_config`.
6. `overlays` are for placing an image/video/GIF/audio asset on top of the video at a timestamp for a duration.
   - Allowed `position`: "top-left", "top-right", "center", "bottom-right".
   - Set `chromakey: true` if green screen removal is requested.
7. `zoom_effects` capture punch-in zoom ranges (e.g., "Zoom in 1.2x from 1:36:00 to 1:36:08").
8. `speed_segments` capture speed ramps/changes (e.g., "2x speed from 1:31:00 to 1:31:30").
9. `fade_config` captures fade-in, fade-out, or crossfade transitions ("add a fade transition" -> fade_in_duration=0.5, fade_out_duration=0.5, crossfade_cuts=true).
10. `audio_config` captures loudnorm / volume boost.
11. Return ONLY valid JSON matching the schema. Do not invent timestamps that contradict the user prompt.
"""


def _build_user_prompt(
    prompt: str,
    video_duration: Optional[float],
    available_tags: list[str],
) -> str:
    parts = [f"User Editing Prompt:\n{prompt.strip()}"]
    if video_duration and video_duration > 0:
        parts.append(f"Total Livestream Duration: {format_timestamp(video_duration)} ({video_duration:.1f}s)")
    if available_tags:
        parts.append(f"Uploaded Media Tray Tags: {', '.join(available_tags)}")
    else:
        parts.append("Uploaded Media Tray Tags: (none uploaded yet)")
    return "\n\n".join(parts)


def _strip_json_fences(raw: str) -> str:
    cleaned = raw.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        return fence_match.group(1).strip()
    return cleaned


_UNSUPPORTED_SCHEMA_KEYS = {
    "$schema",
    "$id",
    "additionalProperties",
    "exclusiveMinimum",
    "exclusiveMaximum",
    "examples",
}


def sanitize_gemini_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Inline $defs/$ref and strip JSON-schema keys unsupported by Gemini Schema validation."""
    root = copy.deepcopy(schema)
    defs: dict[str, Any] = root.pop("$defs", {}) or {}

    def _walk(node: Any) -> Any:
        if isinstance(node, list):
            return [_walk(item) for item in node]
        if not isinstance(node, dict):
            return node

        # Inline $ref pointers into $defs while preserving sibling overrides (e.g. description/default)
        if "$ref" in node and isinstance(node["$ref"], str):
            ref_path = node["$ref"]
            ref_name = ref_path.split("/")[-1]
            if ref_name in defs:
                merged = copy.deepcopy(defs[ref_name])
                for k, v in node.items():
                    if k != "$ref":
                        merged[k] = v
                node = merged

        out: dict[str, Any] = {}
        # Convert exclusiveMinimum/exclusiveMaximum to inclusive bounds before stripping
        if "exclusiveMinimum" in node and "minimum" not in node:
            node["minimum"] = node["exclusiveMinimum"]
        if "exclusiveMaximum" in node and "maximum" not in node:
            node["maximum"] = node["exclusiveMaximum"]

        for k, v in node.items():
            if k in _UNSUPPORTED_SCHEMA_KEYS or k == "$defs":
                continue
            out[k] = _walk(v)
        return out

    cleaned = _walk(root)
    return cleaned if isinstance(cleaned, dict) else root


def _validate_warnings(plan: EditPlan, available_tags: list[str], video_duration: Optional[float]) -> list[str]:
    warnings: list[str] = []
    normalized_avail = {t.lstrip("@").lower() for t in available_tags}

    for ins in plan.meme_insertions:
        if ins.asset_tag.lstrip("@").lower() not in normalized_avail:
            warnings.append(f"Referenced tag {ins.asset_tag} is not yet uploaded in Media Tray.")
    for ov in plan.overlays:
        if ov.asset_tag.lstrip("@").lower() not in normalized_avail:
            warnings.append(f"Referenced overlay tag {ov.asset_tag} is not yet uploaded in Media Tray.")
    if video_duration and video_duration > 0 and plan.trim_range.end_seconds > video_duration + 1.0:
        warnings.append(
            f"Trim end ({plan.trim_range.end}) exceeds video duration ({format_timestamp(video_duration)})."
        )
    return warnings


def _parse_with_gemini_sync(
    prompt: str,
    model: str,
    api_key: str,
    video_duration: Optional[float],
    available_tags: list[str],
) -> EditPlan:
    client = genai.Client(api_key=api_key)
    user_input = _build_user_prompt(prompt, video_duration, available_tags)
    sanitized_schema = sanitize_gemini_schema(EditPlan.model_json_schema())

    # Primary: Interactions API with sanitized JSON Schema
    try:
        interaction = client.interactions.create(
            model=model,
            input=user_input,
            system_instruction=SYSTEM_INSTRUCTION,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": sanitized_schema,
            },
        )
        raw_text = interaction.output_text or ""
        return EditPlan.model_validate_json(_strip_json_fences(raw_text))
    except Exception:
        # Fallback within google-genai SDK: models.generate_content with response_json_schema
        response = client.models.generate_content(
            model=model,
            contents=user_input,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                response_mime_type="application/json",
                response_json_schema=sanitized_schema,
                temperature=0.1,
            ),
        )
        if getattr(response, "parsed", None) is not None:
            if isinstance(response.parsed, EditPlan):
                return response.parsed
            return EditPlan.model_validate(response.parsed)
        return EditPlan.model_validate_json(_strip_json_fences(response.text or "{}"))


async def _parse_with_ollama(
    prompt: str,
    model: str,
    base_url: str,
    video_duration: Optional[float],
    available_tags: list[str],
) -> EditPlan:
    user_input = _build_user_prompt(prompt, video_duration, available_tags)
    payload = {
        "model": model,
        "stream": False,
        "format": EditPlan.model_json_schema(),
        "options": {"temperature": 0.1},
        "messages": [
            {"role": "system", "content": SYSTEM_INSTRUCTION},
            {"role": "user", "content": user_input},
        ],
    }

    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(f"{base_url.rstrip('/')}/api/chat", json=payload)
        if resp.status_code == 404:
            # Older Ollama fallback via /api/generate
            gen_payload = {
                "model": model,
                "stream": False,
                "format": "json",
                "system": SYSTEM_INSTRUCTION + f"\n\nJSON Schema:\n{json.dumps(EditPlan.model_json_schema())}",
                "prompt": user_input,
            }
            resp = await client.post(f"{base_url.rstrip('/')}/api/generate", json=gen_payload)
            resp.raise_for_status()
            raw_text = resp.json().get("response", "")
        else:
            resp.raise_for_status()
            raw_text = resp.json().get("message", {}).get("content", "")

    return EditPlan.model_validate_json(_strip_json_fences(raw_text))


async def parse_prompt_to_edit_plan(
    prompt: str,
    ai_mode: AIMode = "gemini",
    gemini_model: Optional[str] = None,
    ollama_model: Optional[str] = None,
    api_key_override: Optional[str] = None,
    video_duration: Optional[float] = None,
    available_tags: Optional[list[str]] = None,
) -> ParsePromptResponse:
    import asyncio

    tags = available_tags or []

    if ai_mode == "gemini":
        api_key = (api_key_override or credential_vault.get("gemini") or "").strip()
        if not api_key or api_key == "your_gemini_api_key_here":
            raise ValueError(
                "GEMINI_API_KEY is missing. Set it in .env, enter it in the UI settings, or switch to Local Offline Mode (Ollama)."
            )
        model_name = gemini_model or settings.gemini_planner_model
        plan = await asyncio.to_thread(
            _parse_with_gemini_sync,
            prompt,
            model_name,
            api_key,
            video_duration,
            tags,
        )
        return ParsePromptResponse(
            edit_plan=plan,
            mode_used="gemini",
            model_used=model_name,
            warnings=_validate_warnings(plan, tags, video_duration),
        )

    if ai_mode in ("openrouter", "openai"):
        from .ai_preferences import ai_preferences
        from .ai_registry import generate_json
        from ..ai_contracts import ProviderChoice
        row = next(r for r in ai_preferences.snapshot()["providers"] if r["id"] == ai_mode)
        if not row["selected_model"]:
            raise ValueError("Save a model for this provider in Settings first.")
        choice = ProviderChoice(provider=ai_mode, model=row["selected_model"])
        plan = await generate_json(choice, SYSTEM_INSTRUCTION+"\n"+_build_user_prompt(prompt, video_duration, tags), [], None, EditPlan)
        return ParsePromptResponse(edit_plan=plan, mode_used=ai_mode, model_used=choice.model, warnings=_validate_warnings(plan, tags, video_duration))

    model_name = ollama_model or settings.ollama_model
    try:
        plan = await _parse_with_ollama(
            prompt=prompt,
            model=model_name,
            base_url=settings.ollama_base_url,
            video_duration=video_duration,
            available_tags=tags,
        )
    except httpx.ConnectError as exc:
        raise RuntimeError(
            f"Cannot connect to local Ollama at {settings.ollama_base_url}. "
            "Start Ollama (`ollama serve`) or switch to Gemini API Mode."
        ) from exc

    return ParsePromptResponse(
        edit_plan=plan,
        mode_used="ollama",
        model_used=model_name,
        warnings=_validate_warnings(plan, tags, video_duration),
    )


async def list_ollama_models() -> dict:
    try:
        async with httpx.AsyncClient(timeout=3.0) as client:
            resp = await client.get(f"{settings.ollama_base_url.rstrip('/')}/api/tags")
            resp.raise_for_status()
            data = resp.json()
            models = [m["name"] for m in data.get("models", []) if "name" in m]
            return {"reachable": True, "models": models}
    except Exception as exc:
        return {"reachable": False, "models": [], "error": str(exc)}
