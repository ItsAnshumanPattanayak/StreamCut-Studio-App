"""Read-only update checks against the official yt-dlp PyPI project."""
import asyncio
import importlib.metadata
import shutil
import subprocess
import sys

import httpx
from fastapi import APIRouter, Depends, HTTPException
from packaging.version import Version

from .local_access import require_local_client
from .services.processes import safe_error, windows_subprocess_kwargs

router = APIRouter(prefix="/api/downloader", tags=["Downloader"], dependencies=[Depends(require_local_client)])


def tool_version(name):
    path = shutil.which(name)
    if not path:
        return "Not found"
    try:
        result = subprocess.run(
            [path, "-version" if name in ("ffmpeg", "ffprobe") else "--version"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10,
            **windows_subprocess_kwargs(),
        )
        return safe_error(RuntimeError(result.stdout.splitlines()[0]))
    except (OSError, subprocess.SubprocessError, IndexError):
        return "Could not read version"


@router.get("/updates")
async def check_updates():
    try:
        installed = importlib.metadata.version("yt-dlp")
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get("https://pypi.org/pypi/yt-dlp/json")
            response.raise_for_status()
            latest = str(Version(response.json()["info"]["version"]))
        try:
            ejs = importlib.metadata.version("yt-dlp-ejs")
        except importlib.metadata.PackageNotFoundError:
            ejs = "Not installed"
        frozen = getattr(sys, "frozen", False)
        return {"installed": installed, "latest": latest, "update_available": Version(latest) > Version(installed),
                "backend_uses": ("Bundled StreamCut Desktop yt-dlp runtime (system yt-dlp.exe is ignored)" if frozen else "Its own Python environment: python -m yt_dlp (system yt-dlp.exe is ignored)"),
                "ejs": ejs, "node": await asyncio.to_thread(tool_version, "node"),
                "ffmpeg": await asyncio.to_thread(tool_version, "ffmpeg"),
                "message": "Check complete. This button never installs software automatically.",
                "update_command": ("Download the latest StreamCut Studio Windows release from GitHub Releases to update bundled yt-dlp." if frozen else '.\\backend\\.venv\\Scripts\\python.exe -m pip install --index-url https://pypi.org/simple --upgrade "yt-dlp[default]"'),
                "uv_update_command": ("Or update via GitHub Releases (portable ZIP or setup installer)." if frozen else 'uv pip install --python backend/.venv/Scripts/python.exe --index-url https://pypi.org/simple --upgrade "yt-dlp[default]"')}
    except (httpx.HTTPError, ValueError, KeyError, importlib.metadata.PackageNotFoundError):
        raise HTTPException(502, "Could not check the official yt-dlp release. Check your connection and retry. Existing downloads are unchanged.") from None
