from __future__ import annotations

import asyncio
import json
import shutil
import uuid
import zipfile
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import AsyncGenerator, Optional

from ..config import settings
from ..models import (
    JobStatusResponse,
    MediaAsset,
    RenderJobRequest,
    SubtitleWindow,
    VerticalRenderRequest,
    VerticalBatchStatus,
    compute_download_window,
    format_timestamp,
    remap_plan_to_relative,
)
from .enhancer import get_preset_spec
from .ffmpeg_engine import detect_video_encoder, render_video
from .transcriber import transcribe_subtitle_windows
from .vertical_engine import get_vertical_dimensions, render_vertical_video
from .youtube import download_video_section, DownloadError, trim_local_section
from .processes import safe_error


@dataclass
class JobRecord:
    job_id: str
    stage: str = "queued"
    progress: float = 0.0
    message: str = "Queued"
    output_url: Optional[str] = None
    output_filename: Optional[str] = None
    encoder_used: Optional[str] = None
    enhancer_used: Optional[str] = None
    quality_preset: Optional[str] = None
    error: Optional[str] = None
    full_download_available: bool = False
    logs: list[str] = field(default_factory=list)
    subscribers: list[asyncio.Queue] = field(default_factory=list)

    def to_model(self) -> JobStatusResponse:
        return JobStatusResponse(
            job_id=self.job_id,
            stage=self.stage,  # type: ignore[arg-type]
            progress=round(self.progress, 2),
            message=self.message,
            output_url=self.output_url,
            output_filename=self.output_filename,
            encoder_used=self.encoder_used,
            enhancer_used=self.enhancer_used,
            quality_preset=self.quality_preset,
            error=self.error,
            full_download_available=self.full_download_available,
            logs=[safe_error(RuntimeError(line)) for line in self.logs[-50:]],
        )


class JobManager:
    def __init__(self) -> None:
        self.jobs: dict[str, JobRecord] = {}
        self.assets: dict[str, MediaAsset] = {}  # keyed by lowercase tag without '@'
        self.batches: dict[str, VerticalBatchStatus] = {}
        self._vertical_lock = asyncio.Lock()
        self._tasks: set[asyncio.Task] = set()

    def start_vertical_batch(self, requests: list[VerticalRenderRequest]) -> VerticalBatchStatus:
        batch_id = uuid.uuid4().hex[:12]
        records = [JobRecord(job_id=uuid.uuid4().hex[:12], message="Waiting to create this clip") for _ in requests]
        for job in records:
            self.jobs[job.job_id] = job
        batch = VerticalBatchStatus(batch_id=batch_id, stage="running", clips=[j.to_model() for j in records])
        self.batches[batch_id] = batch
        task = asyncio.create_task(self._run_vertical_batch(batch, records, requests))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return batch

    def get_vertical_batch(self, batch_id: str) -> Optional[VerticalBatchStatus]:
        batch = self.batches.get(batch_id)
        if batch:
            batch.clips = [self.jobs[j.job_id].to_model() for j in batch.clips]
        return batch

    async def _run_vertical_batch(self, batch: VerticalBatchStatus, records: list[JobRecord], requests: list[VerticalRenderRequest]) -> None:
        # Process one clip at a time to keep GPU and memory use predictable.
        try:
            for job, req in zip(records, requests):
                async with self._vertical_lock:
                    await self._run_vertical_pipeline(job, req)
            successful = [(i, job) for i, job in enumerate(records, 1) if job.stage == "ready"]
            if successful:
                archive = settings.outputs_dir / f"shorts_{batch.batch_id}.zip"

                def build_archive() -> None:
                    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_STORED) as bundle:
                        for index, job in successful:
                            bundle.write(settings.outputs_dir / job.output_filename, f"clip_{index:02d}.mp4")

                await asyncio.to_thread(build_archive)
                batch.download_url = f"/api/vertical-batches/{batch.batch_id}/download"
            batch.stage = "ready" if len(successful) == len(records) else "error"
            if batch.stage == "error":
                batch.error = f"{len(records) - len(successful)} clip(s) could not be created. You can download the finished clips."
        except Exception as exc:
            batch.stage = "error"
            batch.error = safe_error(exc)

    def _emit(self, job: JobRecord) -> None:
        payload = job.to_model().model_dump()
        for q in list(job.subscribers):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass

    def _update_job(
        self,
        job: JobRecord,
        *,
        stage: Optional[str] = None,
        progress: Optional[float] = None,
        message: Optional[str] = None,
        log: Optional[str] = None,
    ) -> None:
        if stage is not None:
            job.stage = stage
        if progress is not None:
            job.progress = progress
        if message is not None:
            job.message = message
        if log:
            job.logs.append(safe_error(RuntimeError(log)))
        self._emit(job)

    async def subscribe(self, job_id: str) -> AsyncGenerator[str, None]:
        job = self.jobs.get(job_id)
        if not job:
            yield f"data: {json.dumps({'error': 'Job not found'})}\n\n"
            return

        queue: asyncio.Queue = asyncio.Queue(maxsize=200)
        job.subscribers.append(queue)
        try:
            # Send immediate snapshot
            yield f"data: {json.dumps(job.to_model().model_dump())}\n\n"
            while job.stage not in ("ready", "error"):
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
            # Flush any remaining messages
            while not queue.empty():
                event = queue.get_nowait()
                yield f"data: {json.dumps(event)}\n\n"
        finally:
            if queue in job.subscribers:
                job.subscribers.remove(queue)

    def start_render_job(self, req: RenderJobRequest) -> JobRecord:
        job_id = uuid.uuid4().hex[:12]
        job = JobRecord(job_id=job_id, stage="parsing", progress=5.0, message="Validating edit plan...")
        self.jobs[job_id] = job
        asyncio.create_task(self._run_pipeline(job, req))
        return job

    def start_vertical_render_job(self, req: VerticalRenderRequest) -> JobRecord:
        job_id = uuid.uuid4().hex[:12]
        job = JobRecord(
            job_id=job_id,
            stage="downloading",
            progress=5.0,
            message="Preparing 9:16 vertical short...",
        )
        self.jobs[job_id] = job
        asyncio.create_task(self._run_vertical_pipeline(job, req))
        return job

    async def _run_vertical_pipeline(self, job: JobRecord, req: VerticalRenderRequest) -> None:
        loop = asyncio.get_running_loop()
        work_dir = settings.temp_dir / job.job_id
        work_dir.mkdir(parents=True, exist_ok=True)

        try:
            start_sec, end_sec = req.resolve_time_bounds()
            w, h, preset = get_vertical_dimensions(req.quality_preset)
            prefer_60fps = preset.fps == 60
            job.quality_preset = preset.id

            buffer_sec = 5.0
            dl_start = max(0.0, start_sec - buffer_sec)
            dl_end = end_sec + buffer_sec
            if req.video_duration and req.video_duration > 0:
                dl_end = min(float(req.video_duration), dl_end)
            trim_start_rel = max(0.0, start_sec - dl_start)
            trim_end_rel = max(trim_start_rel + 0.5, end_sec - dl_start)

            self._update_job(
                job,
                stage="downloading",
                progress=10.0,
                message=f"Downloading section {format_timestamp(dl_start)} -> {format_timestamp(dl_end)} ({w}x{h})...",
                log=(
                    f"Vertical Short ({w}x{h}@{preset.fps}fps): clip {format_timestamp(start_sec)} -> {format_timestamp(end_sec)} "
                    f"(buffered download {format_timestamp(dl_start)} -> {format_timestamp(dl_end)}, prefer_60fps={prefer_60fps})"
                ),
            )

            def on_dl_progress(pct: float, line: str) -> None:
                mapped_pct = 10.0 + (pct / 100.0) * 30.0
                loop.call_soon_threadsafe(
                    partial(
                        self._update_job,
                        job,
                        stage="downloading",
                        progress=mapped_pct,
                        message=f"Downloading section ({pct:.1f}%)...",
                    )
                )

            downloaded_path = await download_video_section(
                url=req.url,
                start_seconds=dl_start,
                end_seconds=dl_end,
                job_id=job.job_id,
                progress_callback=on_dl_progress,
                prefer_60fps=prefer_60fps,
                allow_full_download=req.allow_full_download,
            )
            self._update_job(
                job,
                stage="downloading",
                progress=42.0,
                message="Section downloaded.",
                log=f"Downloaded section to {downloaded_path.name}",
            )

            # Transcribe ONLY when subtitles_enabled == True
            words = []
            if req.subtitles_enabled:
                self._update_job(
                    job,
                    stage="transcribing",
                    progress=46.0,
                    message="Transcribing clip audio for pop-up subtitles...",
                    log="Extracting clip audio for word-level transcription...",
                )

                def on_tx_log(msg: str) -> None:
                    loop.call_soon_threadsafe(
                        partial(
                            self._update_job,
                            job,
                            stage="transcribing",
                            message=msg,
                            log=msg,
                        )
                    )

                win = SubtitleWindow(
                    start=format_timestamp(trim_start_rel, include_ms=True),
                    end=format_timestamp(trim_end_rel, include_ms=True),
                    style="gaming_pop",
                )
                tx_results = await transcribe_subtitle_windows(
                    video_path=downloaded_path,
                    windows=[win],
                    work_dir=work_dir,
                    ai_mode=req.ai_mode,
                    transcribe_backend=req.transcribe_mode,
                    api_key_override=req.gemini_api_key,
                    log_callback=on_tx_log,
                )
                if tx_results:
                    words = tx_results[0][1]
            else:
                self._update_job(
                    job,
                    stage="transcribing",
                    progress=55.0,
                    message="Subtitles disabled, skipping transcription.",
                    log="Skipped transcription (subtitles disabled).",
                )

            encoder_preview = detect_video_encoder()
            job.encoder_used = encoder_preview
            self._update_job(
                job,
                stage="rendering",
                progress=58.0,
                message=f"Rendering {w}x{h} Vertical Short via {encoder_preview}...",
                log=f"Starting 9:16 FFmpeg render: {w}x{h}@{preset.fps}fps ({preset.bitrate}), style={req.vertical_style}, tier={req.enhancer_mode}",
            )

            def on_render_progress(pct: float, msg: str) -> None:
                mapped_pct = 58.0 + (pct / 100.0) * 41.0
                loop.call_soon_threadsafe(
                    partial(
                        self._update_job,
                        job,
                        stage="rendering",
                        progress=mapped_pct,
                        message=f"Rendering 9:16 Short ({pct:.1f}%) via {encoder_preview}",
                    )
                )

            def on_render_log(msg: str) -> None:
                loop.call_soon_threadsafe(partial(self._update_job, job, log=msg))

            out_filename = f"short_{preset.id}_{job.job_id}.mp4"
            out_path = settings.outputs_dir / out_filename

            _, encoder_used, enhancer_used = await render_vertical_video(
                source_video=downloaded_path,
                trim_start_rel=trim_start_rel,
                trim_end_rel=trim_end_rel,
                req=req,
                words=words,
                work_dir=work_dir,
                output_path=out_path,
                progress_callback=on_render_progress,
                log_callback=on_render_log,
            )

            job.encoder_used = encoder_used
            job.enhancer_used = enhancer_used
            job.output_filename = out_filename
            job.output_url = f"/api/outputs/{out_filename}"
            self._update_job(
                job,
                stage="ready",
                progress=100.0,
                message=f"Vertical Short ready ({w}x{h}, {enhancer_used})!",
                log=f"Vertical render finished: {out_filename} ({encoder_used}, {enhancer_used})",
            )

        except Exception as exc:
            job.full_download_available = isinstance(exc, DownloadError) and exc.fallback_allowed and not req.allow_full_download
            if isinstance(exc, DownloadError):
                job.logs.extend(exc.technical.splitlines())
            job.error = safe_error(exc)
            self._update_job(
                job,
                stage="error",
                message=f"Failed: {safe_error(exc)}",
                log=f"ERROR: {safe_error(exc)}",
            )
        finally:
            try:
                shutil.rmtree(work_dir, ignore_errors=True)
            except Exception:
                pass

    async def _run_pipeline(self, job: JobRecord, req: RenderJobRequest) -> None:
        loop = asyncio.get_running_loop()
        work_dir = settings.temp_dir / job.job_id
        work_dir.mkdir(parents=True, exist_ok=True)
        downloaded_path: Optional[Path] = None

        try:
            preset = get_preset_spec(req.export_config.quality_preset)
            prefer_60fps = preset.fps == 60
            job.quality_preset = preset.id

            # Stage 1: Plan & Buffered Download Window
            dl_start, dl_end = compute_download_window(
                req.edit_plan,
                video_duration=req.video_duration,
                buffer_seconds=5.0,
            )
            rel_plan = remap_plan_to_relative(req.edit_plan, dl_start)
            self._update_job(
                job,
                stage="downloading",
                progress=10.0,
                message=f"Downloading section {format_timestamp(dl_start)} -> {format_timestamp(dl_end)} ({preset.label})...",
                log=(
                    f"Computed buffered section: {format_timestamp(dl_start)} to {format_timestamp(dl_end)} "
                    f"(offset -{dl_start:.2f}s, prefer_60fps={prefer_60fps})"
                ),
            )

            def on_dl_progress(pct: float, line: str) -> None:
                mapped_pct = 10.0 + (pct / 100.0) * 30.0
                loop.call_soon_threadsafe(
                    partial(
                        self._update_job,
                        job,
                        stage="downloading",
                        progress=mapped_pct,
                        message=f"Downloading section ({pct:.1f}%)...",
                    )
                )

            if req.source_id:
                from .source_store import source_store
                media = source_store.media_path(req.source_id)
                if media is None:
                    raise ValueError("Local source is unavailable. Upload it again.")
                downloaded_path = await trim_local_section(media, dl_start, dl_end, settings.downloads_dir / f"{job.job_id}_local.mp4")
            else:
                downloaded_path = await download_video_section(
                    url=req.url,
                    start_seconds=dl_start,
                    end_seconds=dl_end,
                    job_id=job.job_id,
                    progress_callback=on_dl_progress,
                    prefer_60fps=prefer_60fps,
                    allow_full_download=req.allow_full_download,
                )
            self._update_job(
                job,
                stage="downloading",
                progress=42.0,
                message="Section downloaded.",
                log=f"Downloaded section to {downloaded_path.name}",
            )

            # Stage 2: Transcribe ONLY subtitle windows
            word_segments = []
            if rel_plan.subtitle_windows:
                self._update_job(
                    job,
                    stage="transcribing",
                    progress=46.0,
                    message=f"Transcribing {len(rel_plan.subtitle_windows)} subtitle window(s)...",
                    log=f"Transcribing {len(rel_plan.subtitle_windows)} subtitle window(s)...",
                )

                def on_tx_log(msg: str) -> None:
                    loop.call_soon_threadsafe(
                        partial(
                            self._update_job,
                            job,
                            stage="transcribing",
                            message=msg,
                            log=msg,
                        )
                    )

                word_segments = await transcribe_subtitle_windows(
                    video_path=downloaded_path,
                    windows=rel_plan.subtitle_windows,
                    work_dir=work_dir,
                    ai_mode=req.ai_mode,
                    transcribe_backend=req.transcribe_backend,
                    api_key_override=req.gemini_api_key,
                    log_callback=on_tx_log,
                )
            else:
                self._update_job(
                    job,
                    stage="transcribing",
                    progress=55.0,
                    message="No subtitle windows requested, skipping transcription.",
                    log="Skipped transcription (no subtitle windows).",
                )

            # Stage 3: Render Video with FFmpeg
            encoder_preview = detect_video_encoder()
            job.encoder_used = encoder_preview
            self._update_job(
                job,
                stage="rendering",
                progress=58.0,
                message=f"Rendering {preset.label} MP4 ({req.edit_plan.title}) via {encoder_preview}...",
                log=f"Starting FFmpeg render: {preset.width}x{preset.height}@{preset.fps}fps ({preset.bitrate}), tier={req.export_config.enhancer_tier}, encoder={encoder_preview}",
            )

            def on_render_progress(pct: float, msg: str) -> None:
                mapped_pct = 58.0 + (pct / 100.0) * 41.0
                loop.call_soon_threadsafe(
                    partial(
                        self._update_job,
                        job,
                        stage="rendering",
                        progress=mapped_pct,
                        message=f"Rendering {preset.label} ({pct:.1f}%) via {encoder_preview}",
                    )
                )

            def on_render_log(msg: str) -> None:
                loop.call_soon_threadsafe(
                    partial(
                        self._update_job,
                        job,
                        log=msg,
                    )
                )

            safe_title = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in req.edit_plan.title).strip("_") or "streamcut"
            out_filename = f"{safe_title}_{preset.id}_{job.job_id}.mp4"
            out_path = settings.outputs_dir / out_filename

            _, encoder_used, enhancer_used = await render_video(
                source_video=downloaded_path,
                relative_plan=rel_plan,
                asset_map=dict(self.assets),
                word_segments=word_segments,
                work_dir=work_dir,
                output_path=out_path,
                progress_callback=on_render_progress,
                export_config=req.export_config,
                log_callback=on_render_log,
            )

            job.encoder_used = encoder_used
            job.enhancer_used = enhancer_used
            job.output_filename = out_filename
            job.output_url = f"/api/outputs/{out_filename}"
            self._update_job(
                job,
                stage="ready",
                progress=100.0,
                message=f"Video ready ({preset.label}, {enhancer_used})!",
                log=f"Render finished: {out_filename} ({encoder_used}, {enhancer_used})",
            )

        except Exception as exc:
            job.full_download_available = isinstance(exc, DownloadError) and exc.fallback_allowed and not req.allow_full_download
            if isinstance(exc, DownloadError):
                job.logs.extend(exc.technical.splitlines())
            job.error = safe_error(exc)
            self._update_job(
                job,
                stage="error",
                message=f"Failed: {safe_error(exc)}",
                log=f"ERROR: {safe_error(exc)}",
            )
        finally:
            try:
                shutil.rmtree(work_dir, ignore_errors=True)
            except Exception:
                pass


job_manager = JobManager()
