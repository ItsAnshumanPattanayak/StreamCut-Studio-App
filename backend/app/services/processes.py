"""Cancellable subprocesses for media preparation and provider-safe errors."""
import asyncio
import ipaddress
import re
import subprocess
import sys
from ..config import settings


def windows_subprocess_kwargs() -> dict:
    """Suppress console window popups for child processes on Windows."""
    if sys.platform == "win32":
        return {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)}
    return {}


def safe_error(exc: Exception) -> str:
    text = str(exc)
    from .credential_vault import redact_known
    text = redact_known(text)
    for value in (settings.gemini_api_key, settings.openai_api_key, settings.openrouter_api_key):
        if value:
            text = text.replace(value, "[redacted]")
    text = re.sub(r"AIza[\w-]+|(?:gh[pousr]_|sk-)[\w-]+", "[redacted]", text)
    text = re.sub(r"(?i)(?:key|token|password)=([^\s&]+)", "credential=[redacted]", text)
    text = re.sub(r"(?:https?|tcp|udp|tls|socks5?|ftp|rtmps?)://[^\s<>\"']+", "[URL redacted]", text)
    text = re.sub(r"(?i)\b(?:authorization|cookie|set-cookie|proxy-authorization)\s*[:=][^\r\n]+", "[authentication redacted]", text)
    text = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "[IP redacted]", text)
    def redact_ipv6(match):
        try:
            ipaddress.ip_address(match[0])
            return "[IP redacted]"
        except ValueError:
            return match[0]
    text = re.sub(r"(?i)\b(?:[0-9a-f]{1,4}:){2,}[0-9a-f:]+(?:%\w+)?", redact_ipv6, text)
    text = re.sub(r"(?i)\b(?:[a-z0-9-]+\.)+(?:com|net|org|io|test|local|lan)\b", "[host redacted]", text)
    text = re.sub(r"(?i)\b(?:proxy|hostname|host|ip|address)\s*[:=]\s*[^\s,;]+", "[network identifier redacted]", text)
    return text[:600]


async def run_process(*cmd: str, timeout: float = 600) -> tuple[bytes, bytes]:
    proc = await asyncio.create_subprocess_exec(
        *map(str, cmd),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        **windows_subprocess_kwargs(),
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout)
        if proc.returncode:
            # Do not return command lines, input URLs, or provider credentials.
            detail = stderr.decode("utf-8", errors="replace")[-1000:]
            raise RuntimeError(f"{cmd[0]} failed: {safe_error(RuntimeError(detail))}")
        return stdout, stderr
    except (asyncio.CancelledError, asyncio.TimeoutError):
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            await proc.communicate()
        raise
