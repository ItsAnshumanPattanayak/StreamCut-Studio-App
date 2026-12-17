from __future__ import annotations

import asyncio
import json
import re
import subprocess
from pathlib import Path
from typing import Callable, Optional

from ..config import settings
from ..models import VideoMetadata, format_timestamp


_PROGRESS_RE = re.compile(r"\[download\]\s+(\d+(?:\.\d+)?)%")


def _run_ytdlp_json(url: str) -> dict:
    cmd = [
        "yt-dlp",
        "--dump-json",
        "--no-playlist",
        "--no-warnings",
        "--",
        url,
    ]
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
    )
    if proc.returncode != 0:
        err = proc.stderr.strip() or proc.stdout.strip() or "yt-dlp failed"
        raise RuntimeError(f"Failed to fetch video metadata: {err}")

    first_line = next((line for line in proc.stdout.splitlines() if line.strip()), "")
    if not first_line:
        raise RuntimeError("yt-dlp returned empty metadata")
    return json.loads(first_line)


async def fetch_video_metadata(url: str) -> VideoMetadata:
    """Fetch YouTube metadata using yt-dlp --dump-json without downloading video."""
    data = await asyncio.to_thread(_run_ytdlp_json, url)
    duration = float(data.get("duration") or 0.0)
    return VideoMetadata(
        url=url,
        id=str(data.get("id") or "unknown"),
        title=str(data.get("title") or "Untitled Livestream"),
        thumbnail=data.get("thumbnail"),
        duration=duration,
        duration_formatted=format_timestamp(duration),
        uploader=data.get("uploader") or data.get("channel"),
        is_live=data.get("is_live"),
        was_live=data.get("was_live"),
    )


def format_download_section(start_seconds: float, end_seconds: float) -> str:
    start_str = format_timestamp(max(0.0, start_seconds), include_ms=True)
    end_str = format_timestamp(max(start_seconds + 1.0, end_seconds), include_ms=True)
    return f"*{start_str}-{end_str}"


def build_ytdlp_download_command(
    url: str,
    start_seconds: float,
    end_seconds: float,
    output_path: Path,
    prefer_60fps: bool = False,
) -> list[str]:
    """Build yt-dlp command for buffered section download with optional 60fps stream preference."""
    section_spec = format_download_section(start_seconds, end_seconds)
    cmd = [
        "yt-dlp",
        "--no-playlist",
        "--newline",
        "--download-sections",
        section_spec,
        "--force-keyframes-at-cuts",
    ]
    if prefer_60fps:
        cmd.extend(["-S", "res:1080,fps:60,ext:mp4:m4a"])
    cmd.extend(
        [
            "-f",
            "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<=1080]+bestaudio/best[height<=1080]/best",
            "--merge-output-format",
            "mp4",
            "-o",
            str(output_path),
            "--",
            url,
        ]
    )
    return cmd


def download_video_section_sync(
    url: str,
    start_seconds: float,
    end_seconds: float,
    output_path: Path,
    progress_callback: Optional[Callable[[float, str], None]] = None,
    prefer_60fps: bool = False,
) -> Path:
    """Download only the requested buffered section in up to 1080p MP4."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()

    cmd = build_ytdlp_download_command(
        url=url,
        start_seconds=start_seconds,
        end_seconds=end_seconds,
        output_path=output_path,
        prefer_60fps=prefer_60fps,
    )

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    last_lines: list[str] = []
    assert proc.stdout is not None
    for raw_line in proc.stdout:
        line = raw_line.strip()
        if not line:
            continue
        last_lines.append(line)
        if len(last_lines) > 25:
            last_lines.pop(0)
        match = _PROGRESS_RE.search(line)
        if match and progress_callback:
            pct = float(match.group(1))
            progress_callback(pct, line)

    ret = proc.wait()
    if ret != 0 or not output_path.exists():
        # yt-dlp sometimes appends extension if template didn't match; check stem
        candidates = list(output_path.parent.glob(f"{output_path.stem}*"))
        mp4_candidates = [c for c in candidates if c.suffix.lower() in (".mp4", ".mkv", ".webm") and c.stat().st_size > 0]
        if ret == 0 and mp4_candidates:
            return mp4_candidates[0]
        tail = "\n".join(last_lines[-6:])
        raise RuntimeError(f"yt-dlp section download failed (exit {ret}): {tail}")

    return output_path


async def download_video_section(
    url: str,
    start_seconds: float,
    end_seconds: float,
    job_id: str,
    progress_callback: Optional[Callable[[float, str], None]] = None,
    prefer_60fps: bool = False,
) -> Path:
    output_path = settings.downloads_dir / f"{job_id}_section.mp4"
    return await asyncio.to_thread(
        download_video_section_sync,
        url,
        start_seconds,
        end_seconds,
        output_path,
        progress_callback,
        prefer_60fps,
    )
