"""Fresh YouTube extraction, bounded retries and explicit full-source consent."""
from __future__ import annotations
import asyncio
from collections import deque
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import urlparse
import uuid
from ..config import settings
from ..models import VideoMetadata, format_timestamp
from .processes import safe_error, run_process, windows_subprocess_kwargs

_PROGRESS_RE = re.compile(r'(?:\[download\]\s+|download:\s*)(\d+(?:\.\d+)?)%')

class DownloadError(RuntimeError):
    def __init__(self, message, *, technical='', retryable=False, fallback_allowed=False):
        super().__init__(message)
        self.technical = technical
        self.retryable, self.fallback_allowed = retryable, fallback_allowed

def validate_youtube_url(url):
    parsed = urlparse(url.strip())
    host = (parsed.hostname or '').lower()
    if parsed.scheme not in ('https', 'http') or not (host == 'youtu.be' or host == 'youtube.com' or host.endswith('.youtube.com')):
        raise ValueError('Use a YouTube video link, or upload a local video.')
    if parsed.username or parsed.password or parsed.port not in (None, 80, 443):
        raise ValueError('Video links must not contain credentials or custom ports.')
    return url.strip()

def downloader_command():
    # The backend package is authoritative; an unrelated system executable is never used.
    base = [sys.executable, '--yt-dlp'] if getattr(sys, 'frozen', False) else [sys.executable, '-m', 'yt_dlp']
    cmd = base + ['--ignore-config', '--no-playlist', '--no-geo-bypass',
                  '--socket-timeout', '20', '--retries', '1', '--fragment-retries', '1', '--extractor-retries', '1']
    if node := shutil.which('node'):
        cmd += ['--js-runtimes', 'node:'+node]
    if ffmpeg := shutil.which('ffmpeg'):
        cmd += ['--ffmpeg-location', str(Path(ffmpeg).parent)]
    return cmd

def download_error(detail, *, section=False):
    text = detail.lower()
    technical = '\n'.join(safe_error(RuntimeError(line)) for line in detail.splitlines()[-12:])
    if any(t in text for t in ('private video', 'sign in', 'sign-in', 'not a bot', 'members-only', 'age-restricted', 'not available in your country', 'copyright', 'drm', 'video unavailable', 'removed by', 'has been removed')):
        return DownloadError('YouTube requires access that this downloader does not have. Check availability in YouTube, or use your original local recording. Access restrictions will not be bypassed.', technical=technical)
    if 'requested format is not available' in text or 'no video formats' in text:
        return DownloadError('No usable YouTube format is available. Check for yt-dlp updates in Settings, reload the video, or use your original local recording.', technical=technical)
    if 'no space left' in text or 'not enough space' in text:
        return DownloadError('Not enough free disk space. Free space and try again.', technical=technical)
    if any(t in text for t in ('ffmpeg not found', 'ffprobe not found', 'unable to find ffmpeg')):
        return DownloadError('FFmpeg or ffprobe is missing. Install both and restart the backend.', technical=technical)
    temporary = any(t in text for t in ('403', 'forbidden', '429', 'timed out', 'timeout', 'connection', '502', '503', '504', 'fragment', 'network', 'reset by peer'))
    message = 'YouTube refused the media download (HTTP 403). Check for yt-dlp updates in Settings and reload the video.' if '403' in text or 'forbidden' in text else 'The video download could not finish. Check your connection, source availability and yt-dlp updates.'
    message += ' You can approve a full-video download and local trim, or load your original recording.' if section else ' You can use your original local recording instead.'
    return DownloadError(message, technical=technical, retryable=temporary, fallback_allowed=section)

def _run_ytdlp_json(url):
    url = validate_youtube_url(url)
    for attempt in range(2):
        try:
            proc = subprocess.run(
                downloader_command()+['--dump-single-json', '--skip-download', '--', url],
                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=90,
                **windows_subprocess_kwargs(),
            )
        except subprocess.TimeoutExpired:
            error = download_error('Metadata extraction timed out')
        else:
            if proc.returncode == 0:
                try:
                    return json.loads(proc.stdout)
                except ValueError:
                    raise DownloadError('YouTube returned unreadable information. Check for yt-dlp updates and reload the video.') from None
            error = download_error(proc.stderr or proc.stdout)
        if not error.retryable or attempt == 1:
            raise error
        time.sleep(1)

async def fetch_video_metadata(url):
    data = await asyncio.to_thread(_run_ytdlp_json, url)
    duration = float(data.get('duration') or 0)
    if not math.isfinite(duration) or duration < 0:
        raise ValueError('Video duration could not be read. Reload the video, or load a local recording.')
    return VideoMetadata(url=url, id=str(data.get('id') or 'unknown'), title=str(data.get('title') or 'YouTube video'), thumbnail=data.get('thumbnail'), duration=duration, duration_formatted=format_timestamp(duration), uploader=data.get('uploader') or data.get('channel'), is_live=data.get('is_live'), was_live=data.get('was_live'))

def format_download_section(start_seconds, end_seconds):
    if not all(math.isfinite(x) for x in (start_seconds, end_seconds)) or start_seconds < 0 or end_seconds <= start_seconds:
        raise ValueError('Choose valid start/end times inside the source video.')
    return f'*{format_timestamp(start_seconds, include_ms=True)}-{format_timestamp(end_seconds, include_ms=True)}'

def _download_arguments(url, output_path, prefer_60fps=False):
    height = max(144, min(4320, settings.youtube_source_height))
    selector = f'bestvideo[height<={height}][ext=mp4]+bestaudio[ext=m4a]/bestvideo[height<={height}]+bestaudio/best[height<={height}]'
    cmd = downloader_command()+['--newline', '--no-continue', '--no-overwrites', '--progress-template', 'download:%(progress._percent_str)s', '-f', selector]
    if prefer_60fps:
        cmd += ['-S', f'res:{height},fps:60,vext:mp4,aext:m4a']
    return cmd+['--merge-output-format', 'mp4', '-o', str(output_path), '--', url]

def build_ytdlp_download_command(url, start_seconds, end_seconds, output_path, prefer_60fps=False):
    cmd = _download_arguments(url, output_path, prefer_60fps)
    cmd[3:3] = ['--download-sections', format_download_section(start_seconds, end_seconds), '--force-keyframes-at-cuts']
    return cmd

async def _kill_download(proc):
    if proc.returncode is not None:
        return
    if sys.platform == 'win32':
        killer = await asyncio.create_subprocess_exec(
            'taskkill', '/PID', str(proc.pid), '/T', '/F',
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            **windows_subprocess_kwargs(),
        )
        await killer.wait()
    else:
        proc.kill()
    await proc.wait()

async def _download_attempt(cmd, progress_callback=None, expected_duration=None, section=False):
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
        **windows_subprocess_kwargs(),
    )
    lines = deque(maxlen=30)
    def consume(line):
        line = line.strip()
        if not line:
            return
        lines.append(safe_error(RuntimeError(line)))
        match = _PROGRESS_RE.search(line)
        if match and progress_callback:
            progress_callback(min(99, float(match[1])), 'Downloading video')
        elif expected_duration and progress_callback:
            clock = re.search(r'time=(\d+):(\d+):(\d+(?:\.\d+)?)', line)
            if clock:
                seconds = int(clock[1])*3600+int(clock[2])*60+float(clock[3])
                progress_callback(min(99, seconds/expected_duration*100), 'Downloading and preparing the video section')
    async def read():
        assert proc.stdout
        pending = ''
        while raw := await proc.stdout.read(4096):
            pending += raw.decode('utf-8', errors='replace')
            parts = re.split(r'[\r\n]', pending)
            pending = parts.pop()[-16000:]
            for line in parts:
                consume(line)
        consume(pending)
        await proc.wait()
    try:
        await asyncio.wait_for(read(), max(60, settings.youtube_download_timeout))
    except asyncio.CancelledError:
        await _kill_download(proc)
        raise
    except asyncio.TimeoutError:
        await _kill_download(proc)
        raise download_error('Download timed out.\n'+'\n'.join(lines), section=section) from None
    except Exception as exc:
        await _kill_download(proc)
        raise DownloadError('The downloader stopped while reading progress. Reload the video and try again.', technical=safe_error(exc), fallback_allowed=section) from None
    if proc.returncode:
        raise download_error('\n'.join(lines), section=section)
    template = Path(cmd[cmd.index('-o')+1])
    candidates = [template] if template.is_file() else list(template.parent.glob(template.name.replace('%(ext)s', '*')))
    from .ffmpeg_engine import probe_media
    for path in candidates:
        if path.suffix.lower() not in {'.mp4', '.mkv', '.webm'} or not path.stat().st_size:
            continue
        info = await asyncio.to_thread(probe_media, path)
        if info.has_video and math.isfinite(info.duration) and info.duration > 0 and (expected_duration is None or abs(info.duration-expected_duration) < 2):
            if progress_callback:
                progress_callback(100, 'Downloaded and validated video')
            return path
    raise DownloadError('The downloaded video is incomplete or has invalid timing. Reload and try again, or use a local recording.', fallback_allowed=section)

async def _download_with_retry(url, target, start=None, end=None, progress_callback=None, prefer_60fps=False):
    validate_youtube_url(url)
    target.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(2):
        # Each attempt starts with the page URL and a fresh extraction, never a cached signed media URL.
        filename = target.parent / f'{target.stem}_{uuid.uuid4().hex[:12]}.%(ext)s'
        cmd = build_ytdlp_download_command(url, start, end, filename, prefer_60fps) if start is not None else _download_arguments(url, filename, prefer_60fps)
        try:
            return await _download_attempt(cmd, progress_callback, end-start if start is not None else None, start is not None)
        except DownloadError as exc:
            if not exc.retryable or attempt == 1:
                raise
            if progress_callback:
                progress_callback(0, 'Refreshing YouTube information for one retry')
            await asyncio.sleep(1)

async def download_source_full(url, folder, progress_callback=None):
    return await _download_with_retry(url, folder / 'download', progress_callback=progress_callback)

async def trim_local_section(source, start, end, output):
    format_download_section(start, end)
    from .ffmpeg_engine import probe_media
    info = await asyncio.to_thread(probe_media, source)
    if end > info.duration + .1:
        raise ValueError('The selected end time is outside this source video. Reload it and check your times.')
    output.parent.mkdir(parents=True, exist_ok=True)
    await run_process('ffmpeg', '-y', '-v', 'error', '-ss', str(start), '-i', str(source), '-t', str(end-start), '-map', '0:v:0', '-map', '0:a:0?', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-c:a', 'aac', '-movflags', '+faststart', str(output), timeout=settings.youtube_download_timeout)
    result = await asyncio.to_thread(probe_media, output)
    if not result.has_video or abs(result.duration-(end-start)) > .25 or (info.has_audio and not result.has_audio):
        raise ValueError('The local trim could not be validated. Check source video/audio and free disk space.')
    return output

async def download_video_section(url, start_seconds, end_seconds, job_id, progress_callback=None, prefer_60fps=False, allow_full_download=False):
    try:
        return await _download_with_retry(url, settings.downloads_dir / f'{job_id}_section', start_seconds, end_seconds, progress_callback, prefer_60fps)
    except DownloadError as exc:
        if not allow_full_download or not exc.fallback_allowed:
            raise
        from .source_store import source_store
        if progress_callback:
            progress_callback(0, 'Approved full-source fallback; local trimming follows')
        source = await source_store.register_youtube(url)
        media = await source_store.ensure(source.id, progress_callback)
        return await trim_local_section(media, start_seconds, end_seconds, settings.downloads_dir / f'{job_id}_fallback.mp4')

def download_video_section_sync(url, start_seconds, end_seconds, output_path, progress_callback=None, prefer_60fps=False):
    path = asyncio.run(_download_with_retry(url, output_path, start_seconds, end_seconds, progress_callback, prefer_60fps))
    path.replace(output_path)
    return output_path
