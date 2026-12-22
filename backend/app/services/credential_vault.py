"""OS-backed credentials. Never falls back to plaintext files."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
import hashlib
import os
import sys
import threading

from ..config import ROOT_DIR, is_desktop_mode, settings

PROVIDERS = ("gemini", "openrouter", "openai", "ollama")
_seen_secrets: set[str] = set()
_secret_lock = threading.RLock()


def redact_known(text: str) -> str:
    with _secret_lock:
        for value in sorted(_seen_secrets, key=len, reverse=True):
            if value:
                text = text.replace(value, "[redacted]")
    return text


def remember(value: str | None):
    if value:
        with _secret_lock:
            _seen_secrets.add(value)
    return value


class CredentialError(RuntimeError):
    pass


class WindowsCredentialBackend:
    name = "Windows Credential Manager"

    def __init__(self):
        class CREDENTIAL(ctypes.Structure):
            _fields_ = [("Flags", wintypes.DWORD), ("Type", wintypes.DWORD), ("TargetName", wintypes.LPWSTR),
                        ("Comment", wintypes.LPWSTR), ("LastWritten", wintypes.FILETIME),
                        ("CredentialBlobSize", wintypes.DWORD), ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
                        ("Persist", wintypes.DWORD), ("AttributeCount", wintypes.DWORD), ("Attributes", ctypes.c_void_p),
                        ("TargetAlias", wintypes.LPWSTR), ("UserName", wintypes.LPWSTR)]
        self.structure = CREDENTIAL
        self.api = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        self.api.CredWriteW.argtypes = [ctypes.POINTER(CREDENTIAL), wintypes.DWORD]
        self.api.CredWriteW.restype = wintypes.BOOL
        self.api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(CREDENTIAL))]
        self.api.CredReadW.restype = wintypes.BOOL
        self.api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
        self.api.CredDeleteW.restype = wintypes.BOOL
        self.api.CredFree.argtypes = [ctypes.c_void_p]
        self.api.CredFree.restype = None

    def get(self, target: str) -> str | None:
        pointer = ctypes.POINTER(self.structure)()
        if not self.api.CredReadW(target, 1, 0, ctypes.byref(pointer)):
            if ctypes.get_last_error() == 1168:
                return None
            raise CredentialError("Windows credential storage could not be read. Check your Windows session or use optional backend environment variables.")
        try:
            return ctypes.string_at(pointer.contents.CredentialBlob, pointer.contents.CredentialBlobSize).decode("utf-8")
        finally:
            self.api.CredFree(pointer)

    def set(self, target: str, value: str):
        raw = value.encode("utf-8")
        blob = (ctypes.c_ubyte * len(raw)).from_buffer_copy(raw)
        credential = self.structure()
        credential.Type, credential.TargetName = 1, target
        credential.UserName, credential.Comment = "StreamCut Studio", "StreamCut Studio private provider credential"
        credential.CredentialBlobSize = len(raw)
        credential.CredentialBlob = ctypes.cast(blob, ctypes.POINTER(ctypes.c_ubyte))
        credential.Persist = 2  # Local-machine persistence, protected for this Windows user.
        if not self.api.CredWriteW(ctypes.byref(credential), 0):
            raise CredentialError("Windows Credential Manager could not save this key. No plaintext copy was written.")

    def delete(self, target: str):
        if not self.api.CredDeleteW(target, 1, 0) and ctypes.get_last_error() != 1168:
            raise CredentialError("The saved credential could not be removed from Windows Credential Manager.")


class KeyringBackend:
    def __init__(self):
        try:
            import keyring
            backend = keyring.get_keyring()
            module = type(backend).__module__
            if not any(name in module for name in ("SecretService", "macOS", "kwallet", "Windows")):
                raise RuntimeError("No supported OS keyring")
            self.backend = backend
            self.name = f"OS keyring ({type(backend).__name__})"
        except Exception:
            raise CredentialError("A secure OS credential store is unavailable. Install/configure an OS keyring, or use backend environment variables. Plaintext storage is disabled.") from None

    def get(self, target):
        return self.backend.get_password("StreamCutStudio", target)

    def set(self, target, value):
        self.backend.set_password("StreamCutStudio", target, value)

    def delete(self, target):
        if self.get(target) is not None:
            self.backend.delete_password("StreamCutStudio", target)


class CredentialVault:
    def __init__(self):
        self.backend = None
        if is_desktop_mode():
            # Stable namespace across application updates in desktop/portable mode.
            self.namespace = "StreamCutStudio/desktop"
        else:
            self.namespace = "StreamCutStudio/" + hashlib.sha256(str(ROOT_DIR.resolve()).encode()).hexdigest()[:16]

    def _backend(self):
        if self.backend is None:
            self.backend = WindowsCredentialBackend() if sys.platform == "win32" else KeyringBackend()
        return self.backend

    def target(self, provider):
        if provider not in PROVIDERS:
            raise ValueError("Unknown AI provider.")
        return f"{self.namespace}/{provider}"

    def saved(self, provider):
        try:
            return remember(self._backend().get(self.target(provider)))
        except CredentialError:
            raise
        except Exception:
            raise CredentialError("The OS credential store is locked or unavailable. No plaintext fallback is used.") from None

    def get(self, provider):
        if provider == "ollama":
            return None
        self.target(provider)
        try:
            saved = self.saved(provider)
        except CredentialError:
            saved = None
        environment = getattr(settings, f"{provider}_api_key", "").strip()
        value = saved or (environment if environment and not environment.startswith("your_") else None)
        return remember(value)

    def set(self, provider, value):
        if provider == "ollama":
            raise ValueError("Local Ollama does not use a stored API key in this app.")
        remember(value)
        try:
            self._backend().set(self.target(provider), value)
        except CredentialError:
            raise
        except Exception:
            raise CredentialError("Could not save to the OS credential store. No plaintext fallback is used.") from None

    def delete(self, provider):
        try:
            self._backend().delete(self.target(provider))
        except CredentialError:
            raise
        except Exception:
            raise CredentialError("Could not remove the saved OS credential.") from None

    def status(self, provider):
        error = None
        try:
            saved = self.saved(provider) if provider != "ollama" else None
            storage = self._backend().name
        except CredentialError as exc:
            saved, storage, error = None, "Unavailable", str(exc)
        env = getattr(settings, f"{provider}_api_key", "").strip()
        source = "saved" if saved else "environment" if env and not env.startswith("your_") else "none"
        return {"has_key": source != "none", "key_source": source, "key_mask": "••••••••" if source != "none" else "",
                "storage": storage, "storage_error": error}


credential_vault = CredentialVault()
