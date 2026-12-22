"""Tests for Windows desktop packaging support, data persistence, and credential isolation."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path


def test_desktop_config_uses_data_dir_and_dynamic_port(tmp_path: Path):
    data_dir = tmp_path / "StreamCutData"
    res_dir = tmp_path / "Resources"
    bin_dir = res_dir / "bin"
    bin_dir.mkdir(parents=True)
    fe_dir = res_dir / "frontend"
    fe_dir.mkdir(parents=True)
    (fe_dir / "index.html").write_text("<html><body>StreamCut Desktop</body></html>", encoding="utf-8")

    env = os.environ.copy()
    env["STREAMCUT_DESKTOP"] = "1"
    env["STREAMCUT_DATA_DIR"] = str(data_dir)
    env["STREAMCUT_RESOURCES_DIR"] = str(res_dir)
    env["STREAMCUT_FRONTEND_DIR"] = str(fe_dir)
    env["STREAMCUT_PORT"] = "19455"

    script = """
import json
from fastapi.testclient import TestClient
import app.config as cfg
import app.services.credential_vault as cv
import app.services.enhancer as enh
import app.main as main_mod

with TestClient(main_mod.app) as client:
    health = client.get("/api/health").json()
    root = client.get("/")
    print(json.dumps({
        "data_dir": str(cfg.DATA_DIR),
        "storage_dir": str(cfg.STORAGE_DIR),
        "port": cfg.settings.port,
        "trusted": cfg.settings.trusted_origins,
        "namespace": cv.credential_vault.namespace,
        "bin_dir": str(enh.BIN_DIR),
        "health_desktop": health["desktop_mode"],
        "health_data_dir": health["data_dir"],
        "root_status": root.status_code,
        "root_text": root.text,
    }))
"""
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(Path(__file__).resolve().parents[1]),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    out = json.loads(proc.stdout.strip().splitlines()[-1])
    assert out["data_dir"] == str(data_dir.resolve())
    assert out["storage_dir"] == str((data_dir / "storage").resolve())
    assert out["port"] == 19455
    assert "http://127.0.0.1:19455" in out["trusted"]
    assert out["namespace"] == "StreamCutStudio/desktop"
    assert out["bin_dir"] == str((data_dir / "bin").resolve())
    assert out["health_desktop"] is True
    assert out["health_data_dir"] == str(data_dir.resolve())
    assert out["root_status"] == 200
    assert "StreamCut Desktop" in out["root_text"]


def test_windows_subprocess_kwargs_and_frozen_ytdlp(monkeypatch):
    from app.services.processes import windows_subprocess_kwargs
    from app.services import youtube

    kw = windows_subprocess_kwargs()
    if sys.platform == "win32":
        assert kw["creationflags"] == subprocess.CREATE_NO_WINDOW
    else:
        assert kw == {}

    monkeypatch.setattr(sys, "frozen", True, raising=False)
    cmd = youtube.downloader_command()
    assert cmd[:2] == [sys.executable, "--yt-dlp"]
