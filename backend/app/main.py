from __future__ import annotations

import asyncio
import os
import signal
import uuid
from pathlib import Path
from typing import Optional

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, UploadFile, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .config import DATA_DIR, FRONTEND_DIST_DIR, is_desktop_mode, settings
from .gaming_api import router as gaming_router
from .ai_api import router as ai_router
from .download_api import router as download_router
from .local_access import require_local_client
from .services.credential_vault import credential_vault
from .services.ai_catalog import model_catalog
from .models import (
    EnhancerHealth,
    JobStatusResponse,
    MediaAsset,
    ParsePromptRequest,
    ParsePromptResponse,
    RenderJobRequest,
    VerticalRenderRequest,
    VerticalBatchRequest,
    VerticalBatchStatus,
    VideoMetadata,
    normalize_tag,
)
from .services.ai_parser import list_ollama_models, parse_prompt_to_edit_plan
from .services.enhancer import (
    QUALITY_PRESETS,
    download_enhancer_binaries,
    get_enhancer_health,
)
from .services.ffmpeg_engine import detect_video_encoder, probe_media
from .services.job_manager import job_manager
from .services.youtube import fetch_video_metadata
from .services.processes import safe_error


settings.ensure_dirs()

app = FastAPI(
    title="StreamCut Studio 2.1 API",
    description="Multi-provider AI, private credentials, manual editing and gaming exports",
    version="2.1.0",
)
app.include_router(gaming_router)
app.include_router(ai_router)
app.include_router(download_router)


@app.exception_handler(RequestValidationError)
async def private_validation_error(request: Request, exc: RequestValidationError):
    # Pydantic's normal error output can echo input values, including an invalid API key.
    return JSONResponse(status_code=422, content={"detail": [{"loc": list(e["loc"]), "msg": e["msg"], "type": e["type"]} for e in exc.errors()]})

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.trusted_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/api/media/files", StaticFiles(directory=str(settings.uploads_dir)), name="media-files")

VIDEO_EXTS = {".mp4", ".mov", ".gif", ".webm", ".mkv"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".ogg"}
ALLOWED_EXTS = VIDEO_EXTS | IMAGE_EXTS | AUDIO_EXTS


class MetadataRequest(BaseModel):
    url: str


class RenameTagRequest(BaseModel):
    tag: str


class EnhancerDownloadRequest(BaseModel):
    targets: list[str] = ["shader", "realesrgan", "rife"]


@app.get("/api/health")
async def health_check():
    ollama_info = await list_ollama_models()
    encoder = detect_video_encoder()
    enhancer_health = get_enhancer_health(encoder)
    gemini_configured = bool(credential_vault.get("gemini"))
    return {
        "status": "ok",
        "encoder": encoder,
        "enhancer_health": enhancer_health.model_dump(),
        "quality_presets": [
            {
                "id": p.id,
                "label": p.label,
                "width": p.width,
                "height": p.height,
                "fps": p.fps,
                "bitrate": p.bitrate,
            }
            for p in QUALITY_PRESETS.values()
        ],
        "default_ai_mode": settings.default_ai_mode,
        "gemini_configured": gemini_configured,
        "gemini_models": [m.id for m in model_catalog.cached("gemini")],
        "gemini_transcribe_model": settings.gemini_transcribe_model,
        "ollama": ollama_info,
        "default_ollama_model": settings.ollama_model,
        "whisper_model": settings.whisper_model_size,
        "desktop_mode": is_desktop_mode(),
        "data_dir": str(DATA_DIR) if is_desktop_mode() else None,
        "outputs_dir": str(settings.outputs_dir) if is_desktop_mode() else None,
    }


@app.get("/api/enhancer/health", response_model=EnhancerHealth)
async def enhancer_health_endpoint():
    encoder = detect_video_encoder()
    return get_enhancer_health(encoder)


@app.post("/api/desktop/shutdown", dependencies=[Depends(require_local_client)])
async def desktop_shutdown():
    if not is_desktop_mode():
        raise HTTPException(status_code=403, detail="Shutdown endpoint is only active in desktop mode.")

    async def _terminate():
        await asyncio.sleep(0.15)
        os.kill(os.getpid(), signal.SIGTERM)

    asyncio.create_task(_terminate())
    return {"shutting_down": True}


@app.post("/api/enhancer/download")
async def enhancer_download_endpoint(req: EnhancerDownloadRequest):
    results = await download_enhancer_binaries(req.targets)
    encoder = detect_video_encoder()
    return {
        "results": results,
        "enhancer_health": get_enhancer_health(encoder).model_dump(),
    }


@app.post("/api/metadata", response_model=VideoMetadata)
async def get_video_metadata(req: MetadataRequest):
    if not req.url.strip():
        raise HTTPException(status_code=400, detail="YouTube URL is required")
    try:
        return await fetch_video_metadata(req.url.strip())
    except Exception as exc:
        raise HTTPException(status_code=400, detail=safe_error(exc)) from None


@app.get("/api/media", response_model=list[MediaAsset])
async def list_media_assets():
    return list(job_manager.assets.values())


@app.post("/api/media/upload", response_model=MediaAsset)
async def upload_media_asset(
    file: UploadFile = File(...),
    tag: Optional[str] = Form(default=None),
):
    original_name = file.filename or "asset"
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTS))}",
        )

    if ext in VIDEO_EXTS:
        media_type = "video"
        default_prefix = "meme"
    elif ext in IMAGE_EXTS:
        media_type = "image"
        default_prefix = "img"
    else:
        media_type = "audio"
        default_prefix = "sfx"

    if tag and tag.strip():
        norm_tag = normalize_tag(tag.strip())
    else:
        idx = 1
        while f"{default_prefix}{idx}" in job_manager.assets:
            idx += 1
        norm_tag = f"@{default_prefix}{idx}"

    tag_key = norm_tag.lstrip("@").lower()
    asset_id = uuid.uuid4().hex[:10]
    stored_name = f"{tag_key}_{asset_id}{ext}"
    dest_path = settings.uploads_dir / stored_name

    content = await file.read()
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.max_upload_mb} MB limit")

    dest_path.write_bytes(content)

    try:
        info = probe_media(dest_path)
    except Exception:
        info = None

    asset = MediaAsset(
        id=asset_id,
        tag=norm_tag,
        filename=stored_name,
        original_name=original_name,
        media_type=media_type,  # type: ignore[arg-type]
        file_path=str(dest_path),
        url=f"/api/media/files/{stored_name}",
        size_bytes=len(content),
        duration=(info.duration if info and info.duration > 0 else (3.0 if media_type == "image" else None)),
        has_audio=(info.has_audio if info else (media_type == "audio")),
        width=(info.width if info and info.width > 0 else None),
        height=(info.height if info and info.height > 0 else None),
    )

    # Replace existing asset if same tag key reused
    if tag_key in job_manager.assets:
        old = Path(job_manager.assets[tag_key].file_path)
        if old.exists() and old != dest_path:
            old.unlink(missing_ok=True)
    job_manager.assets[tag_key] = asset
    return asset


@app.patch("/api/media/{asset_id}", response_model=MediaAsset)
async def rename_media_asset(asset_id: str, req: RenameTagRequest):
    found_key = None
    found_asset = None
    for k, v in job_manager.assets.items():
        if v.id == asset_id:
            found_key = k
            found_asset = v
            break
    if not found_asset or found_key is None:
        raise HTTPException(status_code=404, detail="Media asset not found")

    new_tag = normalize_tag(req.tag)
    new_key = new_tag.lstrip("@").lower()
    if new_key != found_key and new_key in job_manager.assets:
        raise HTTPException(status_code=409, detail=f"Tag {new_tag} is already in use")

    del job_manager.assets[found_key]
    updated = found_asset.model_copy(update={"tag": new_tag})
    job_manager.assets[new_key] = updated
    return updated


@app.delete("/api/media/{asset_id}")
async def delete_media_asset(asset_id: str):
    for k, v in list(job_manager.assets.items()):
        if v.id == asset_id:
            Path(v.file_path).unlink(missing_ok=True)
            del job_manager.assets[k]
            return {"deleted": True, "id": asset_id}
    raise HTTPException(status_code=404, detail="Media asset not found")


@app.post("/api/plan", response_model=ParsePromptResponse)
async def generate_edit_plan(
    req: ParsePromptRequest,
    x_gemini_api_key: Optional[str] = Header(default=None),
):
    tags = req.available_tags or [a.tag for a in job_manager.assets.values()]
    try:
        return await parse_prompt_to_edit_plan(
            prompt=req.prompt,
            ai_mode=req.ai_mode,
            gemini_model=req.gemini_model,
            ollama_model=req.ollama_model,
            api_key_override=x_gemini_api_key,
            video_duration=req.video_duration,
            available_tags=tags,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=safe_error(exc)) from None
    except Exception as exc:
        raise HTTPException(status_code=502, detail=safe_error(exc)) from None


@app.post("/api/render", response_model=JobStatusResponse)
async def start_render(
    req: RenderJobRequest,
    x_gemini_api_key: Optional[str] = Header(default=None),
):
    if req.source_id:
        from .services.source_store import source_store
        try:
            if req.url.strip() or source_store.media_path(req.source_id) is None:
                raise ValueError("Choose either a loaded local video or a YouTube link. Local files must finish uploading first.")
        except ValueError as exc:
            raise HTTPException(400, safe_error(exc)) from None
    elif not req.url.strip():
        raise HTTPException(status_code=400, detail="Load a local video or add a YouTube link first.")

    # Verify referenced tags exist before launching pipeline
    missing_tags: list[str] = []
    for ins in req.edit_plan.meme_insertions:
        if ins.asset_tag.lstrip("@").lower() not in job_manager.assets:
            missing_tags.append(ins.asset_tag)
    for ov in req.edit_plan.overlays:
        if ov.asset_tag.lstrip("@").lower() not in job_manager.assets:
            missing_tags.append(ov.asset_tag)
    if missing_tags:
        raise HTTPException(
            status_code=400,
            detail=f"Missing media assets for tags: {', '.join(sorted(set(missing_tags)))}. Upload them to the Media Tray first.",
        )

    effective_req = req
    if x_gemini_api_key and not req.gemini_api_key:
        effective_req = req.model_copy(update={"gemini_api_key": x_gemini_api_key})

    job = job_manager.start_render_job(effective_req)
    return job.to_model()


@app.post("/api/render-vertical", response_model=JobStatusResponse)
async def start_vertical_render(
    req: VerticalRenderRequest,
    x_gemini_api_key: Optional[str] = Header(default=None),
):
    if not req.url.strip():
        raise HTTPException(status_code=400, detail="YouTube livestream URL is required")
    try:
        req.resolve_time_bounds()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    effective_req = req
    if x_gemini_api_key and not req.gemini_api_key:
        effective_req = req.model_copy(update={"gemini_api_key": x_gemini_api_key})

    job = job_manager.start_vertical_render_job(effective_req)
    return job.to_model()


@app.post("/api/vertical-batches", response_model=VerticalBatchStatus)
async def start_vertical_batch(req: VerticalBatchRequest, x_gemini_api_key: Optional[str] = Header(default=None)):
    clips = []
    for index, clip in enumerate(req.clips, 1):
        if not clip.url.strip():
            raise HTTPException(status_code=400, detail=f"Clip {index}: add a YouTube video link.")
        try:
            clip.resolve_time_bounds()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Clip {index}: {exc}") from exc
        clips.append(clip.model_copy(update={"gemini_api_key": x_gemini_api_key}) if x_gemini_api_key and not clip.gemini_api_key else clip)
    return job_manager.start_vertical_batch(clips)


@app.get("/api/vertical-batches/{batch_id}", response_model=VerticalBatchStatus)
async def get_vertical_batch(batch_id: str):
    batch = job_manager.get_vertical_batch(batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Clip batch not found")
    return batch


@app.get("/api/vertical-batches/{batch_id}/download")
async def download_vertical_batch(batch_id: str):
    batch = job_manager.get_vertical_batch(batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Clip batch not found")
    if not batch.download_url:
        raise HTTPException(status_code=409, detail="The ZIP download is not ready yet.")
    archive = settings.outputs_dir / f"shorts_{batch.batch_id}.zip"
    if not archive.is_file():
        raise HTTPException(status_code=404, detail="ZIP file not found")
    return FileResponse(archive, media_type="application/zip", filename="streamcut_shorts.zip")


@app.get("/api/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str):
    job = job_manager.jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.to_model()


@app.get("/api/jobs/{job_id}/events")
async def stream_job_events(job_id: str):
    if job_id not in job_manager.jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    return StreamingResponse(
        job_manager.subscribe(job_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/outputs/{filename}")
async def serve_output_video(filename: str, download: bool = Query(default=False)):
    safe_name = Path(filename).name
    target = settings.outputs_dir / safe_name
    if not target.exists():
        raise HTTPException(status_code=404, detail="Rendered video not found")
    headers = {}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{safe_name}"'
    return FileResponse(path=str(target), media_type="video/mp4", headers=headers)


if FRONTEND_DIST_DIR and FRONTEND_DIST_DIR.is_dir():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="API route not found")
        if full_path:
            candidate = (FRONTEND_DIST_DIR / full_path).resolve()
            if str(candidate).startswith(str(FRONTEND_DIST_DIR.resolve())) and candidate.is_file():
                return FileResponse(path=str(candidate))
        index_file = FRONTEND_DIST_DIR / "index.html"
        if index_file.is_file():
            return FileResponse(path=str(index_file))
        raise HTTPException(status_code=404, detail="Frontend bundle not found")
