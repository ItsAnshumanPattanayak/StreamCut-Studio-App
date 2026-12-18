"""Download reliability contracts and real FFmpeg local-file rendering."""
import asyncio
import importlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.config import settings
from app.models import RenderJobRequest, EditPlan
from app.services import youtube
from app.services.ffmpeg_engine import probe_media
from app.services.job_manager import JobManager, JobRecord
from app.services.processes import safe_error
from app.services.source_store import source_store
from test_gaming import workspace, sample_video, register_sample


def test_one_backend_downloader_source_cap_and_runtime(monkeypatch):
    monkeypatch.setattr(youtube.shutil, "which", lambda name: {"node": "C:/tools/node.exe", "ffmpeg": "C:/tools/ffmpeg.exe"}.get(name))
    monkeypatch.setattr(settings, "youtube_source_height", 720)
    cmd = youtube.build_ytdlp_download_command("https://youtu.be/example", 280, 625, Path("clip.mp4"), True)
    assert cmd[:3] == [sys.executable, "-m", "yt_dlp"]
    assert "--ignore-config" in cmd and "--no-geo-bypass" in cmd
    assert cmd[cmd.index("--js-runtimes")+1] == "node:C:/tools/node.exe"
    assert cmd[cmd.index("--download-sections")+1] == "*00:04:40.000-00:10:25.000"
    formats = cmd[cmd.index("-f")+1]
    assert all("height<=720" in branch for branch in formats.split("/"))
    assert cmd[cmd.index("-S")+1] == "res:720,fps:60,vext:mp4,aext:m4a"
    assert "--load-info-json" not in cmd and cmd[-2:] == ["--", "https://youtu.be/example"]


@pytest.mark.asyncio
async def test_403_gets_only_one_fresh_retry_without_reusing_output(monkeypatch, tmp_path):
    calls = []
    async def attempt(cmd, *args):
        calls.append(cmd)
        if len(calls) == 1:
            raise youtube.download_error("HTTP Error 403 Forbidden", section=True)
        return tmp_path / "success.mp4"
    monkeypatch.setattr(youtube, "_download_attempt", attempt)
    result = await youtube._download_with_retry("https://youtu.be/example", tmp_path / "clip", 0, 2)
    assert result.name == "success.mp4" and len(calls) == 2
    assert calls[0][-1] == calls[1][-1] == "https://youtu.be/example"
    assert calls[0][calls[0].index("-o")+1] != calls[1][calls[1].index("-o")+1]
    assert all("--no-continue" in c for c in calls)
    calls.clear()
    async def fail(cmd, *args):
        calls.append(cmd)
        raise youtube.download_error("HTTP Error 403 Forbidden", section=True)
    monkeypatch.setattr(youtube, "_download_attempt", fail)
    with pytest.raises(youtube.DownloadError):
        await youtube._download_with_retry("https://youtu.be/example", tmp_path / "clip", 0, 2)
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_restricted_content_never_retries_or_uses_full_fallback(monkeypatch, tmp_path):
    calls = []
    async def attempt(*args):
        calls.append("section")
        raise youtube.download_error("Sign in to confirm your age. HTTP 403", section=True)
    async def forbidden(*args):
        pytest.fail("A restricted source must never trigger the full download fallback")
    monkeypatch.setattr(youtube, "_download_attempt", attempt)
    monkeypatch.setattr(source_store, "register_youtube", forbidden)
    with pytest.raises(youtube.DownloadError, match="not be bypassed"):
        await youtube.download_video_section("https://youtu.be/example", 0, 2, "restricted", allow_full_download=True)
    assert calls == ["section"]


@pytest.mark.asyncio
async def test_full_download_requires_explicit_approval_and_locally_trims(sample_video, monkeypatch):
    calls = []
    async def section(*args):
        raise youtube.download_error("FFmpeg input HTTP 403 Forbidden", section=True)
    async def register(url):
        calls.append("metadata")
        return SimpleNamespace(id="a"*24)
    async def full(source_id, progress):
        calls.append("full")
        return sample_video
    monkeypatch.setattr(youtube, "_download_with_retry", section)
    monkeypatch.setattr(source_store, "register_youtube", register)
    monkeypatch.setattr(source_store, "ensure", full)
    with pytest.raises(youtube.DownloadError):
        await youtube.download_video_section("https://youtu.be/example", .5, 2.5, "no-consent")
    assert calls == []
    result = await youtube.download_video_section("https://youtu.be/example", .5, 2.5, "approved", allow_full_download=True)
    info = probe_media(result)
    assert calls == ["metadata", "full"] and abs(info.duration-2) < .1 and info.has_audio


def test_metadata_retry_refreshes_original_link_and_returns_actionable_error(monkeypatch):
    calls = []
    def run(cmd, **kwargs):
        calls.append(cmd)
        if len(calls) == 1:
            return SimpleNamespace(returncode=1, stderr="HTTP Error 403 Forbidden", stdout="")
        return SimpleNamespace(returncode=0, stderr="", stdout='{"id":"test","duration":100}')
    monkeypatch.setattr(youtube.subprocess, "run", run)
    monkeypatch.setattr(youtube.time, "sleep", lambda seconds: None)
    assert youtube._run_ytdlp_json("https://youtu.be/example")["duration"] == 100
    assert len(calls) == 2 and all(c[-1] == "https://youtu.be/example" for c in calls)
    assert all("--skip-download" in c for c in calls)


def test_logs_redact_network_details_and_credentials_preserving_timecodes():
    text = "time 00:04:40 https://media.example.test/videoplayback?token=test-private-value host r1.googlevideo.com 192.0.2.42 2001:db8::1\nAuthorization: Bearer test-private-value\nCookie: session=test-private-value"
    redacted = safe_error(RuntimeError(text))
    for value in ("https://", "media.example", "r1.googlevideo", "192.0.2.42", "2001:db8::1", "test-private-value"):
        assert value not in redacted
    assert "00:04:40" in redacted
    record = JobRecord(job_id="test", logs=[text])
    assert "test-private-value" not in record.to_model().model_dump_json()


@pytest.mark.asyncio
async def test_manual_metadata_preserves_live_status_but_full_sources_require_completion(monkeypatch):
    monkeypatch.setattr(youtube, "_run_ytdlp_json", lambda url: {"id": "example", "duration": 3600, "is_live": True})
    metadata = await youtube.fetch_video_metadata("https://youtu.be/example")
    assert metadata.is_live is True and metadata.duration == 3600
    async def fetch(url):
        return metadata
    module = importlib.import_module("app.services.source_store")
    monkeypatch.setattr(module, "fetch_video_metadata", fetch)
    with pytest.raises(ValueError, match="completed"):
        await source_store.register_youtube("https://youtu.be/example")


@pytest.mark.asyncio
async def test_progress_reader_handles_long_carriage_return_ffmpeg_output(sample_video, monkeypatch):
    data = (b"frame=4 time=00:00:01.00 speed=2x\r"*4000)+b"Done\n"
    class Stream:
        def __init__(self):
            self.offset = 0
        async def read(self, size):
            chunk = data[self.offset:self.offset+size]
            self.offset += size
            return chunk
    class Process:
        stdout = Stream()
        returncode = None
        async def wait(self):
            self.returncode = 0
    async def create(*args, **kwargs):
        return Process()
    monkeypatch.setattr(youtube.asyncio, "create_subprocess_exec", create)
    progress = []
    path = await youtube._download_attempt(["downloader", "-o", str(sample_video)], lambda pct, text: progress.append(pct), expected_duration=3, section=True)
    assert path == sample_video and len(progress) == 4001
    assert progress[-1] == 100 and 30 < progress[0] < 40


@pytest.mark.asyncio
async def test_manual_local_source_renders_without_any_youtube_download(sample_video, monkeypatch):
    source = register_sample(sample_video)
    module = importlib.import_module("app.services.job_manager")
    async def forbidden(*args, **kwargs):
        pytest.fail("Local Manual Editor must not invoke YouTube")
    monkeypatch.setattr(module, "download_video_section", forbidden)
    manager = JobManager()
    record = JobRecord(job_id="local_manual")
    request = RenderJobRequest(source_id=source.id, video_duration=source.duration,
                               edit_plan=EditPlan(trim_range={"start": "0.5", "end": "2.5"}))
    await manager._run_pipeline(record, request)
    assert record.stage == "ready", record.error
    info = probe_media(settings.outputs_dir / record.output_filename)
    assert info.has_audio and abs(info.duration-2) < .15 and info.width == 1920


def test_render_api_accepts_ready_local_id_and_rejects_file_paths(sample_video, monkeypatch):
    source = register_sample(sample_video)
    captured = []
    from app.services.job_manager import job_manager
    def start(req):
        captured.append(req)
        return JobRecord(job_id="test")
    monkeypatch.setattr(job_manager, "start_render_job", start)
    with TestClient(app) as client:
        payload = {"source_id": source.id, "edit_plan": {"trim_range": {"start": "0", "end": "2"}}}
        assert client.post("/api/render", json=payload).status_code == 200
        assert captured[0].url == "" and captured[0].source_id == source.id
        assert captured[0].allow_full_download is False
        payload["allow_full_download"] = "true"
        assert client.post("/api/render", json=payload).status_code == 422
        payload.pop("allow_full_download")
        payload["source_id"] = "C:/private-file.mp4"
        assert client.post("/api/render", json=payload).status_code == 422
        payload["source_id"] = "f"*24
        assert client.post("/api/render", json=payload).status_code == 400


@pytest.mark.asyncio
async def test_download_errors_offer_fallback_only_when_eligible(workspace, monkeypatch):
    module = importlib.import_module("app.services.job_manager")
    async def failed(*args, **kwargs):
        raise youtube.download_error("FFmpeg HTTP 403 https://media.example.test/?key=test-private-value", section=True)
    monkeypatch.setattr(module, "download_video_section", failed)
    request = RenderJobRequest(url="https://youtu.be/example", video_duration=10, edit_plan=EditPlan(trim_range={"start": "0", "end": "2"}))
    record = JobRecord(job_id="failed")
    await JobManager()._run_pipeline(record, request)
    assert record.stage == "error" and record.full_download_available
    assert "HTTP 403" in record.error and "example.test" not in record.to_model().model_dump_json()
    assert "test-private-value" not in record.to_model().model_dump_json()


def test_update_check_uses_official_source_reports_actual_package_and_is_guarded(monkeypatch):
    from app import download_api
    monkeypatch.setattr(download_api, "tool_version", lambda name: "available")
    calls = []
    def handler(request):
        calls.append(request)
        assert str(request.url) == "https://pypi.org/pypi/yt-dlp/json"
        return httpx.Response(200, json={"info": {"version": "2099.1.1"}})
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: original(transport=httpx.MockTransport(handler), **kw))
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50), headers={"X-StreamCut-Client": "studio"}) as client:
        result = client.get("/api/downloader/updates")
        assert result.status_code == 200 and result.json()["update_available"]
        assert "system yt-dlp.exe is ignored" in result.json()["backend_uses"]
        assert "backend/.venv/Scripts/python.exe" in result.json()["uv_update_command"]
        assert client.get("/api/downloader/updates", headers={"Origin": "https://untrusted.example"}).status_code == 403
    assert len(calls) == 1
