from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .ai_contracts import ConnectionTestRequest, ProviderId, ProviderChoice, SaveProviderRequest, TaskSettingsRequest
from .local_access import require_local_client
from .models import EditPlan, ParsePromptResponse
from .services.ai_catalog import model_catalog
from .services.ai_preferences import ai_preferences
from .services.ai_registry import generate_json
from .services import gaming_provider
from .services.processes import safe_error

router = APIRouter(prefix="/api/ai", tags=["Private AI settings"], dependencies=[Depends(require_local_client)])


@router.get("/settings")
async def read_settings():
    return ai_preferences.snapshot()


@router.post("/settings/provider")
async def save_provider(req: SaveProviderRequest):
    try:
        result = ai_preferences.save_provider(req)
        model_catalog.invalidate(req.provider)
        return result
    except Exception as exc:
        raise HTTPException(400, safe_error(exc)) from None


@router.post("/settings/tasks")
async def save_tasks(req: TaskSettingsRequest):
    return ai_preferences.save_tasks(req)


@router.delete("/settings/{provider}/key")
async def remove_key(provider: ProviderId):
    try:
        result = ai_preferences.remove_key(provider)
        model_catalog.invalidate(provider)
        return result
    except Exception as exc:
        raise HTTPException(400, safe_error(exc)) from None


@router.get("/models/{provider}")
async def models(provider: ProviderId, refresh: bool = False):
    try:
        result = await model_catalog.list(provider, refresh)
        saved = next(r for r in ai_preferences.snapshot()["providers"] if r["id"] == provider)["selected_model"]
        if saved and not any(m.id == saved for m in result):
            manual = await model_catalog.get(ProviderChoice(provider=provider, model=saved))
            manual.description = "Manually saved identifier, not advertised by the current catalog. Test availability before using it."
            result.append(manual)
        return {"provider": provider, "models": result,
                "compatible_saved_models": model_catalog.suggestions(), "cached_for_seconds": 300}
    except Exception as exc:
        raise HTTPException(400, safe_error(exc)) from None


@router.post("/test")
async def test_connection(req: ConnectionTestRequest):
    if req.provider != "ollama" and not req.cloud_consent:
        raise HTTPException(400, "Approve the small provider request before testing. Charges or quota may apply.")
    try:
        return await gaming_provider.test_connection(req)
    except Exception as exc:
        raise HTTPException(400, safe_error(exc)) from None


class PlanRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=12000)
    video_duration: float | None = None
    available_tags: list[str] = Field(default_factory=list)
    cloud_consent: bool = False


@router.post("/plan", response_model=ParsePromptResponse)
async def editing_plan(req: PlanRequest):
    from .services.ai_parser import SYSTEM_INSTRUCTION, _build_user_prompt, _validate_warnings
    try:
        choice = ai_preferences.resolve("editing")
        if choice.provider != "ollama" and not req.cloud_consent:
            raise ValueError("AI editing instructions can consume provider credits. Approve this request before planning.")
        plan = await generate_json(choice, SYSTEM_INSTRUCTION+"\n"+_build_user_prompt(req.prompt, req.video_duration, req.available_tags), [], None, EditPlan)
        return ParsePromptResponse(edit_plan=plan, mode_used=choice.provider, model_used=choice.model,
                                   warnings=_validate_warnings(plan, req.available_tags, req.video_duration))
    except Exception as exc:
        raise HTTPException(400, safe_error(exc)) from None
