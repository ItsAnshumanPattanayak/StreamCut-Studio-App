"""Cancellable subprocesses for media preparation and provider-safe errors."""
import asyncio
import re
from ..config import settings


def safe_error(exc: Exception) -> str:
    text = str(exc)
    from .credential_vault import redact_known
    text = redact_known(text)
    for value in (settings.gemini_api_key, settings.openai_api_key, settings.openrouter_api_key):
        if value:
            text = text.replace(value, "[redacted]")
    text = re.sub(r"AIza[\w-]+|(?:gh[pousr]_|sk-)[\w-]+", "[redacted]", text)
    text = re.sub(r"(?i)(?:key|token|password)=([^\s&]+)", "credential=[redacted]", text)
    return text[:600]


async def run_process(*cmd: str, timeout: float = 600) -> tuple[bytes, bytes]:
    proc = await asyncio.create_subprocess_exec(*map(str, cmd), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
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
