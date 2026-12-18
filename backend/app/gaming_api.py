from fastapi import APIRouter, File, HTTPException, UploadFile, Depends
from fastapi.responses import FileResponse

from .config import settings
from .gaming_models import AnalysisRequest, AnalysisStatus, ExportBatch, ExportBatchRequest, ProviderTestRequest, SourceInfo
from .services.ai_parser import list_ollama_models
from .services.cinematic_export import cinematic_export_manager
from .services.gaming_analysis import analysis_manager, estimate
from .services import gaming_provider
from .services.source_store import source_store
from .services.processes import safe_error
from .services.credential_vault import credential_vault
from .local_access import require_local_client


router = APIRouter(prefix="/api", tags=["StreamCut Studio"])


@router.get("/providers")
async def providers():
    return {"gemini_configured": bool(credential_vault.get("gemini")),
            "gemini_model": settings.gemini_analysis_model, "ollama_model": settings.ollama_vision_model,
            "ollama": await list_ollama_models(), "chunk_seconds": max(30, min(300, settings.analysis_chunk_seconds)),
            "frames_per_chunk": max(2, min(16, settings.analysis_frames_per_chunk)), "max_hours": settings.analysis_max_hours,
            "max_source_upload_mb": settings.max_source_upload_mb}


@router.post("/providers/test", dependencies=[Depends(require_local_client)])
async def provider_test(req: ProviderTestRequest):
    try:
        if req.provider != "ollama" and not req.cloud_consent:
            raise ValueError("Approve the small cloud image request before testing this provider.")
        return await gaming_provider.test_connection(req)
    except Exception as exc:
        raise HTTPException(400, safe_error(exc)) from None


@router.get("/sources", response_model=list[SourceInfo])
async def sources():
    return source_store.list()


@router.post("/sources/youtube", response_model=SourceInfo)
async def youtube_source(req: dict):
    try:
        url = req.get("url")
        if not isinstance(url, str):
            raise ValueError("Add a YouTube link.")
        return await source_store.register_youtube(url)
    except Exception as exc:
        raise HTTPException(400, safe_error(exc)) from None


@router.post("/sources/upload", response_model=SourceInfo)
async def upload_source(file: UploadFile = File(...)):
    try:
        return await source_store.upload(file)
    except Exception as exc:
        raise HTTPException(400, safe_error(exc)) from None


@router.get("/sources/{source_id}/file")
async def source_file(source_id: str):
    try:
        source_store.get(source_id)
        path = source_store.media_path(source_id)
        if not path:
            raise ValueError("Source has not been downloaded. Start analysis or export first.")
        return FileResponse(path, media_type="video/mp4" if path.suffix == ".mp4" else "video/webm" if path.suffix == ".webm" else "application/octet-stream")
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from None


@router.get("/sources/{source_id}/preview")
async def preview(source_id: str, start: float = 0, end: float = 20):
    try:
        return FileResponse(await source_store.preview(source_id, start, end), media_type="video/mp4")
    except Exception as exc:
        raise HTTPException(400, safe_error(exc)) from None


@router.post("/highlights/estimate")
async def analysis_estimate(req: AnalysisRequest):
    try:
        return estimate(req, source_store.get(req.source_id))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@router.post("/highlights", response_model=AnalysisStatus)
async def start_analysis(req: AnalysisRequest):
    try:
        return analysis_manager.start(req)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
    except gaming_provider.ProviderError as exc:
        raise HTTPException(400, str(exc)) from None


@router.get("/highlights/{job_id}", response_model=AnalysisStatus)
async def analysis_status(job_id: str):
    try:
        return analysis_manager.get(job_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from None


@router.post("/highlights/{job_id}/cancel", response_model=AnalysisStatus)
async def cancel_analysis(job_id: str):
    try:
        return analysis_manager.cancel(job_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from None


@router.post("/cinematic-exports", response_model=ExportBatch)
async def start_exports(req: ExportBatchRequest):
    try:
        return cinematic_export_manager.start(req)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@router.get("/cinematic-exports", response_model=list[ExportBatch])
async def exports():
    return cinematic_export_manager.list()


@router.get("/cinematic-exports/{batch_id}", response_model=ExportBatch)
async def export_status(batch_id: str):
    try:
        return cinematic_export_manager.get(batch_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from None


@router.post("/cinematic-exports/{batch_id}/retry/{item_id}", response_model=ExportBatch)
async def retry_export(batch_id: str, item_id: str):
    try:
        return cinematic_export_manager.retry(batch_id, item_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None


@router.get("/cinematic-exports/{batch_id}/download")
async def download_exports(batch_id: str):
    try:
        batch = cinematic_export_manager.get(batch_id)
        path = settings.outputs_dir / f"cinematic_{batch.id}.zip"
        if not batch.download_url or not path.is_file():
            raise ValueError("The ZIP is not ready. Individual finished clips can be downloaded now.")
        return FileResponse(path, media_type="application/zip", filename="streamcut_cinematic_clips.zip")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from None
