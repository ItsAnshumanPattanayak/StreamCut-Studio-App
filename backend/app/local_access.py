"""Protect local credential/configuration endpoints against remote and cross-site access."""
import ipaddress
from urllib.parse import urlparse
from fastapi import HTTPException, Request
from .config import settings


async def require_local_client(request: Request):
    host = (urlparse("http://" + request.headers.get("host", "")).hostname or "").lower()
    try:
        local_address = ipaddress.ip_address(request.client.host).is_loopback if request.client else False
    except ValueError:
        local_address = False
    if not local_address or host not in {"localhost", "127.0.0.1", "::1"}:
        raise HTTPException(403, "AI configuration is available only through the local StreamCut application.")
    origin = request.headers.get("origin")
    if origin and origin not in settings.trusted_origins:
        raise HTTPException(403, "This website is not a trusted StreamCut origin.")
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "Cross-site configuration requests are not permitted.")
    if request.headers.get("x-streamcut-client") != "studio":
        raise HTTPException(403, "Open the local application to change AI settings (trusted client header required).")
