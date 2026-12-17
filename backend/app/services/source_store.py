from __future__ import annotations

import asyncio
import hashlib
import math
import uuid
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from fastapi import UploadFile

from ..config import settings
from ..gaming_models import SourceInfo
from .ffmpeg_engine import probe_media
from .processes import run_process
from .youtube import fetch_video_metadata


def validate_youtube_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("https", "http") or not (host == "youtu.be" or host == "youtube.com" or host.endswith(".youtube.com")):
        raise ValueError("Use a YouTube video link, or upload a local video.")
    if parsed.username or parsed.password:
        raise ValueError("Video links must not contain credentials.")
    return url.strip()


class SourceStore:
    def __init__(self):
        self._locks: dict[str, asyncio.Lock] = {}

    def folder(self, source_id: str) -> Path:
        if not source_id or any(c not in "0123456789abcdef" for c in source_id) or len(source_id) != 24:
            raise ValueError("Invalid source ID.")
        return settings.sources_dir / source_id

    def get(self, source_id: str) -> SourceInfo:
        path = self.folder(source_id) / "source.json"
        if not path.is_file():
            raise ValueError("Source video not found. Load or upload it first.")
        source = SourceInfo.model_validate_json(path.read_text(encoding="utf-8"))
        source.ready = self.media_path(source_id) is not None
        return source

    def save(self, source: SourceInfo):
        folder = self.folder(source.id)
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / "source.json"
        temporary = folder / "source.json.tmp"
        temporary.write_text(source.model_dump_json(), encoding="utf-8")
        temporary.replace(target)

    def list(self) -> list[SourceInfo]:
        result = []
        for path in settings.sources_dir.glob("*/source.json"):
            try:
                result.append(self.get(path.parent.name))
            except (ValueError, OSError):
                continue
        return result

    def media_path(self, source_id: str) -> Path | None:
        folder = self.folder(source_id)
        for extension in (".mp4", ".mkv", ".webm", ".mov", ".m4v"):
            path = folder / ("video" + extension)
            if path.is_file() and path.stat().st_size:
                return path
        return None

    async def register_youtube(self, url: str) -> SourceInfo:
        url = validate_youtube_url(url)
        meta = await fetch_video_metadata(url)
        if meta.is_live or not math.isfinite(meta.duration) or meta.duration <= 0:
            raise ValueError("Use a completed video or livestream with a known duration.")
        source_id = hashlib.sha256(f"youtube:{meta.id}".encode()).hexdigest()[:24]
        source = SourceInfo(id=source_id, title=meta.title, kind="youtube", duration=meta.duration, url=url)
        async with self._locks.setdefault(source_id, asyncio.Lock()):
            if (self.folder(source_id) / "source.json").exists():
                return self.get(source_id)
            self.save(source)
        return source

    async def upload(self, file: UploadFile) -> SourceInfo:
        extension = Path(file.filename or "").suffix.lower()
        if extension not in {".mp4", ".mkv", ".webm", ".mov", ".m4v"}:
            raise ValueError("Choose an MP4, MKV, WebM, MOV, or M4V video.")
        staging = settings.sources_dir / (uuid.uuid4().hex + ".upload")
        digest = hashlib.sha256()
        size = 0
        try:
            with staging.open("wb") as output:
                while content := await file.read(1024 * 1024):
                    size += len(content)
                    if size > settings.max_source_upload_mb * 1024 * 1024:
                        raise ValueError(f"Source upload limit is {settings.max_source_upload_mb} MB.")
                    digest.update(content)
                    await asyncio.to_thread(output.write, content)
            info = await asyncio.to_thread(probe_media, staging)
            if not info.has_video or not math.isfinite(info.duration) or info.duration <= 0:
                raise ValueError("This file does not contain a playable video with a known duration.")
            source_id = digest.hexdigest()[:24]
            async with self._locks.setdefault(source_id, asyncio.Lock()):
                if (self.folder(source_id) / "source.json").exists() and self.media_path(source_id):
                    return self.get(source_id)
                folder = self.folder(source_id)
                folder.mkdir(parents=True, exist_ok=True)
                staging.replace(folder / ("video" + extension))
                source = SourceInfo(id=source_id, title=Path(file.filename or "Local video").name, kind="local",
                                    duration=info.duration, width=info.width, height=info.height,
                                    fps=info.fps, has_audio=info.has_audio, ready=True)
                self.save(source)
                return source
        finally:
            # Only this request's staging file is removed; original uploads are retained.
            staging.unlink(missing_ok=True)
            await file.close()

    async def ensure(self, source_id: str, progress: Callable[[float, str], None] | None = None) -> Path:
        async with self._locks.setdefault(source_id, asyncio.Lock()):
            source = self.get(source_id)
            if path := self.media_path(source_id):
                return path
            if source.kind != "youtube" or not source.url:
                raise ValueError("Cached source is unavailable. Upload it again.")
            folder = self.folder(source_id)
            # Download to a distinct name; only successful, probed downloads become reusable.
            target = folder / "download.%(ext)s"
            proc = await asyncio.create_subprocess_exec(
                "yt-dlp", "--no-playlist", "--newline", "--no-warnings",
                "--progress-template", "download:%(progress._percent_str)s",
                "-f", "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
                "--merge-output-format", "mp4", "-o", str(target), "--", source.url,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            )
            try:
                assert proc.stdout
                async for raw in proc.stdout:
                    line = raw.decode("utf-8", errors="replace").strip()
                    if line.startswith("download:") and progress:
                        try:
                            progress(float(line.split(":", 1)[1].strip().rstrip("%")), "Downloading reusable source")
                        except ValueError:
                            pass
                await proc.wait()
                if proc.returncode:
                    raise RuntimeError("YouTube download failed. Check video access, yt-dlp, FFmpeg, disk space, and network; retry to resume.")
            except asyncio.CancelledError:
                if proc.returncode is None:
                    proc.kill()
                    await proc.wait()
                raise
            files = [p for p in folder.glob("download.*") if p.suffix.lower() in {".mp4", ".mkv", ".webm"}]
            if not files:
                raise RuntimeError("The downloader did not produce a usable video.")
            info = await asyncio.to_thread(probe_media, files[0])
            if not info.has_video or info.duration <= 0 or not math.isfinite(info.duration):
                raise RuntimeError("The downloaded source could not be validated.")
            path = folder / ("video" + files[0].suffix)
            files[0].replace(path)
            source.width, source.height, source.fps = info.width, info.height, info.fps
            source.duration, source.has_audio, source.ready = info.duration, info.has_audio, True
            self.save(source)
            return path

    async def preview(self, source_id: str, start: float, end: float) -> Path:
        source = self.get(source_id)
        if not all(math.isfinite(t) for t in (start, end)) or start < 0 or end <= start or end > source.duration + 0.1 or end - start > 3600:
            raise ValueError("Preview times must be inside the video and no longer than one hour.")
        media = await self.ensure(source_id)
        key = hashlib.sha256(f"{media.stat().st_mtime_ns}:{start:.3f}:{end:.3f}".encode()).hexdigest()[:20]
        preview = self.folder(source_id) / f"preview_{key}.mp4"
        async with self._locks.setdefault(f"preview:{source_id}:{key}", asyncio.Lock()):
            if not preview.is_file():
                temp = preview.with_name(f"preview_{key}.pending.mp4")
                try:
                    await run_process("ffmpeg", "-y", "-v", "error", "-ss", str(start), "-i", str(media), "-t", str(end-start),
                                      "-map", "0:v:0", "-map", "0:a?", "-vf", "scale=960:540:force_original_aspect_ratio=decrease:force_divisible_by=2",
                                      "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-pix_fmt", "yuv420p",
                                      "-c:a", "aac", "-movflags", "+faststart", str(temp), timeout=1800)
                    temp.replace(preview)
                finally:
                    temp.unlink(missing_ok=True)
        return preview


source_store = SourceStore()
