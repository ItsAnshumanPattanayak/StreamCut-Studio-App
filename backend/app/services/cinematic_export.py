from __future__ import annotations

import asyncio
import json
from pathlib import Path
import time
import uuid
import zipfile

from ..config import settings
from ..gaming_models import ExportBatch, ExportBatchRequest, ExportClip, ExportItem
from ..models import AudioConfig, EditPlan, ExportConfig, SubtitleWindow, TrimRange, VerticalRenderRequest, format_timestamp
from .ffmpeg_engine import probe_media, render_video
from .processes import safe_error
from .source_store import source_store
from .transcriber import transcribe_subtitle_windows
from .vertical_engine import render_vertical_video


def timestamp(value: float) -> str:
    return format_timestamp(value, include_ms=True)


class CinematicExportManager:
    def __init__(self):
        self.batches: dict[str, ExportBatch] = {}
        self.tasks: dict[str, asyncio.Task] = {}
        self._lock = asyncio.Lock()

    def validate(self, clips: list[ExportClip]):
        for clip in clips:
            source = source_store.get(clip.source_id)
            if clip.end > source.duration + 0.05 or clip.start >= source.duration:
                raise ValueError(f"{clip.name}: choose times inside the source video.")

    def start(self, req: ExportBatchRequest) -> ExportBatch:
        self.validate(req.clips)
        batch = ExportBatch(id=uuid.uuid4().hex[:24], items=[ExportItem(id=uuid.uuid4().hex[:12], clip=c.model_copy(deep=True)) for c in req.clips])
        self.batches[batch.id] = batch
        self.persist(batch)
        self._schedule(batch)
        return batch

    def _schedule(self, batch: ExportBatch):
        self.tasks[batch.id] = asyncio.create_task(self._run(batch))
        self.tasks[batch.id].add_done_callback(lambda _: self.tasks.pop(batch.id, None))

    def persist(self, batch: ExportBatch):
        target = settings.export_queue_dir / f"{batch.id}.json"
        temp = target.with_suffix(".tmp")
        temp.write_text(batch.model_dump_json(), encoding="utf-8")
        temp.replace(target)

    def get(self, batch_id: str) -> ExportBatch:
        if len(batch_id) != 24 or any(c not in "0123456789abcdef" for c in batch_id):
            raise ValueError("Invalid export queue ID.")
        if batch_id not in self.batches:
            path = settings.export_queue_dir / f"{batch_id}.json"
            if not path.is_file():
                raise ValueError("Export queue not found.")
            batch = ExportBatch.model_validate_json(path.read_text(encoding="utf-8"))
            if batch.stage == "running":
                batch.stage, batch.error = "error", "Backend restarted. Retry unfinished clips to continue."
                for item in batch.items:
                    if item.stage != "ready":
                        item.stage, item.error = "error", "Interrupted by backend restart."
            self.batches[batch_id] = batch
        return self.batches[batch_id]

    def list(self) -> list[ExportBatch]:
        for path in settings.export_queue_dir.glob("*.json"):
            try:
                self.get(path.stem)
            except (ValueError, OSError):
                continue
        return list(self.batches.values())

    def retry(self, batch_id: str, item_id: str) -> ExportBatch:
        batch = self.get(batch_id)
        if batch.id in self.tasks:
            raise ValueError("Wait for this queue to finish before retrying.")
        item = next((i for i in batch.items if i.id == item_id), None)
        if not item or item.stage != "error":
            raise ValueError("Choose a failed item to retry.")
        self.validate([item.clip])
        item.stage, item.progress, item.error = "queued", 0, None
        item.elapsed_seconds, item.remaining_seconds = 0, None
        batch.stage, batch.error, batch.download_url = "running", None, None
        self.persist(batch)
        self._schedule(batch)
        return batch

    async def render_item(self, item: ExportItem):
        clip = item.clip
        loop = asyncio.get_running_loop()
        started = time.monotonic()
        work = settings.temp_dir / f"cinematic_{item.id}"
        work.mkdir(parents=True, exist_ok=True)

        def update(stage: str, percent: float, message: str):
            item.stage, item.progress, item.message = stage, round(min(99.5, max(0, percent)), 2), message
            item.elapsed_seconds = round(time.monotonic()-started, 1)
            item.remaining_seconds = None

        def callback(stage: str, low: float, span: float):
            phase_started = time.monotonic()
            def apply(percent, message):
                update(stage, low+span*max(0, min(100, percent))/100, message)
                if stage == "rendering" and percent > 0:
                    item.remaining_seconds = round((time.monotonic()-phase_started)*max(0, 100-percent)/percent, 1)
            def on_progress(percent, message):
                loop.call_soon_threadsafe(apply, percent, message)
            return on_progress

        update("downloading", 0, "Preparing cached source")
        source = await source_store.ensure(clip.source_id, lambda p, m: update("downloading", p*0.1, m))
        portrait = clip.aspect_ratio == "9:16"
        plan = EditPlan(title=clip.name, trim_range=TrimRange(start=timestamp(clip.start), end=timestamp(clip.end)),
                        cut_segments=clip.cuts, audio_config=clip.audio, fade_config=clip.fades)
        # The cinematic preset adds nothing automatically: no captions, memes, music, or zooms.
        if clip.subtitles_enabled and not portrait:
            plan.subtitle_windows = [SubtitleWindow(start=timestamp(clip.start), end=timestamp(clip.end), style=clip.subtitle_style)]
        word_segments = []
        if plan.subtitle_windows:
            update("transcribing", 10, "Generating requested subtitles")
            word_segments = await transcribe_subtitle_windows(source, plan.subtitle_windows, work,
                                                             ai_mode="ollama", transcribe_backend="faster_whisper")
        filename = "".join(c if c.isalnum() or c in "_-" else "_" for c in clip.name).strip("_") or "highlight"
        output = settings.outputs_dir / f"{filename}_{item.id}.mp4"
        base = work / "edited_horizontal.mp4" if portrait else output
        source_fps = source_store.get(clip.source_id).fps
        base_cfg = ExportConfig(quality_preset="1080p60" if source_fps >= 50 and clip.export_config.quality_preset.endswith("60") else "1080p") if portrait else clip.export_config
        update("rendering", 15, "Rendering approved edit with original game audio")
        _, encoder, enhancer = await render_video(source, plan, {}, word_segments, work, base,
                                                  progress_callback=callback("rendering", 15, 35 if portrait else 84), export_config=base_cfg)
        if portrait:
            info = await asyncio.to_thread(probe_media, base)
            words = []
            if clip.subtitles_enabled:
                update("transcribing", 52, "Adding subtitles after approved cuts")
                windows = [SubtitleWindow(start="00:00:00", end=timestamp(info.duration))]
                result = await transcribe_subtitle_windows(base, windows, work, ai_mode="ollama", transcribe_backend="faster_whisper")
                words = result[0][1] if result else []
            req = VerticalRenderRequest(url="cached-source", start_time="00:00:00", end_mode="timestamp", end_time=timestamp(info.duration),
                                        quality_preset=clip.export_config.quality_preset, enhancer_mode=clip.export_config.enhancer_tier,
                                        deep_ai_model=clip.export_config.deep_ai_model, enable_rife_interpolation=clip.export_config.enable_rife_interpolation,
                                        vertical_style=clip.vertical_style, vertical_zoom=clip.vertical_zoom,
                                        subtitles_enabled=clip.subtitles_enabled, subtitle_config=clip.vertical_subtitles,
                                        audio_config=AudioConfig(normalize_loudnorm=False))
            update("rendering", 55, "Composing portrait video; blurred layout keeps the full game frame visible")
            _, encoder, enhancer = await render_vertical_video(base, 0, info.duration, req, words, work, output,
                                                               progress_callback=callback("rendering", 55, 44))
        item.stage, item.progress = "ready", 100
        item.message, item.output_url = "Video ready", f"/api/outputs/{output.name}"
        item.encoder, item.enhancer = encoder, enhancer
        item.elapsed_seconds, item.remaining_seconds = round(time.monotonic()-started, 1), 0

    async def _run(self, batch: ExportBatch):
        try:
            async with self._lock:
                for item in batch.items:
                    if item.stage != "queued":
                        continue
                    try:
                        await self.render_item(item)
                    except Exception as exc:
                        item.stage, item.error, item.message = "error", safe_error(exc), "Could not create this clip. Retry is available."
                        item.remaining_seconds = None
                    self.persist(batch)
                finished = [i for i in batch.items if i.stage == "ready"]
                if finished:
                    archive = settings.outputs_dir / f"cinematic_{batch.id}.zip"
                    def bundle():
                        temporary = archive.with_suffix(".zip.tmp")
                        with zipfile.ZipFile(temporary, "w", zipfile.ZIP_STORED) as zipout:
                            for index, item in enumerate(batch.items, 1):
                                if item.stage == "ready":
                                    name = Path(item.output_url).name
                                    zipout.write(settings.outputs_dir / name, f"{index:02d}_{name}")
                                    if item.clip.metadata:
                                        zipout.writestr(f"{index:02d}_metadata.json", json.dumps(item.clip.metadata.model_dump(), indent=2, ensure_ascii=False))
                        temporary.replace(archive)
                    await asyncio.to_thread(bundle)
                    batch.download_url = f"/api/cinematic-exports/{batch.id}/download"
                batch.stage = "ready" if len(finished) == len(batch.items) else "error"
                batch.error = None if batch.stage == "ready" else "Some clips failed. Download successful clips or retry failed items."
        except Exception as exc:
            batch.stage, batch.error = "error", safe_error(exc)
        finally:
            self.persist(batch)


cinematic_export_manager = CinematicExportManager()
