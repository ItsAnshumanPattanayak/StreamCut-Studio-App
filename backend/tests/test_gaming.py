import asyncio
import json
from pathlib import Path
import shutil
import subprocess
import zipfile
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.gaming_models import AnalysisRequest, ChunkFindings, ClipMetadata, ExportBatchRequest, ExportClip, SourceInfo
from app.main import app
from app.models import AudioConfig, CutSegment, ExportConfig, VerticalRenderRequest, parse_timestamp
from app.services import gaming_analysis, gaming_provider
from app.services.cinematic_export import CinematicExportManager
from app.services.ffmpeg_engine import probe_media
from app.services.gaming_analysis import AnalysisManager, analysis_bounds, estimate, recommend, validate_findings, windows
from app.services.processes import safe_error
from app.services.source_store import source_store, validate_youtube_url
from app.services.vertical_engine import build_vertical_ffmpeg_command
from app.services.youtube import build_ytdlp_download_command


@pytest.fixture
def workspace(monkeypatch, tmp_path):
    for field in ("sources_dir", "analysis_cache_dir", "export_queue_dir", "outputs_dir", "temp_dir"):
        directory = tmp_path / field
        directory.mkdir()
        monkeypatch.setattr(settings, field, directory)
    monkeypatch.setattr(settings, "gemini_api_key", "")
    monkeypatch.setattr(settings, "prefer_nvenc", False)
    source_store._locks.clear()
    return tmp_path


@pytest.fixture
def sample_video(workspace):
    if not shutil.which("ffmpeg"):
        pytest.skip("FFmpeg is required for media integration tests")
    path = workspace / "sample.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24:duration=3",
                    "-f", "lavfi", "-i", "sine=frequency=880:sample_rate=48000:duration=3",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(path)], check=True)
    return path


def register_sample(path: Path, source_id="a"*24, duration=None):
    info = probe_media(path)
    folder = source_store.folder(source_id)
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(path, folder / "video.mp4")
    source = SourceInfo(id=source_id, title="Generated test pattern", kind="local", duration=duration or info.duration,
                        width=info.width, height=info.height, fps=info.fps, has_audio=info.has_audio, ready=True)
    source_store.save(source)
    return source


def metadata():
    return ClipMetadata(titles=["Observed test action", "A colorful test moment", "The moving pattern"], description="A generated test pattern.",
                        tags=["test"], thumbnail_text="TEST", thumbnail_concept="A frame from the pattern", game_category="Gaming",
                        selection_reason="Test evidence only")


def finding(start=0, end=2, evidence=0, kind="action"):
    return ChunkFindings.model_validate({"observations": [{"start": start, "end": end, "description": "A moving test pattern is visible.",
        "kind": kind, "interesting": True, "confidence": .9, "evidence_times": [evidence], "metadata": metadata().model_dump()}]})


def test_modes_bounds_nonfinite_and_unsafe_sources():
    req = AnalysisRequest(source_id="a"*24, model="vision", mode="cinematic", min_duration=1, max_duration=2)
    assert (req.min_duration, req.max_duration) == (300, 600)
    shorts = AnalysisRequest(source_id="a"*24, model="vision", mode="shorts")
    assert (shorts.min_duration, shorts.max_duration) == (15, 40)
    source = SourceInfo(id="a"*24, title="test", kind="local", duration=300)
    assert analysis_bounds(req, source) == (0, 300)
    for values in ({"mode": "custom", "prompt": ""}, {"range_start": float("nan")}, {"range_end": float("inf")},
                   {"mode": "action", "min_duration": 40, "max_duration": 15}):
        with pytest.raises(ValueError):
            AnalysisRequest(source_id=source.id, model="vision", **values)
    with pytest.raises(ValueError):
        analysis_bounds(req, source.model_copy(update={"duration": 200}))
    for url in ("file:///etc/passwd", "https://youtube.com.evil.test/watch?v=abc", "--exec=bad", "http://127.0.0.1", "https://u:p@youtube.com/watch?v=x"):
        with pytest.raises(ValueError):
            validate_youtube_url(url)
    assert validate_youtube_url("https://youtu.be/example") == "https://youtu.be/example"
    for value in (float("nan"), float("inf"), -1):
        with pytest.raises(ValueError):
            parse_timestamp(value)
    command = build_ytdlp_download_command("--exec=unexpected", 0, 2, Path("test.mp4"))
    assert command[-2:] == ["--", "--exec=unexpected"]


def test_chunking_estimates_grounding_and_duration_validation():
    req = AnalysisRequest(source_id="a"*24, model="vision", mode="cinematic")
    source = SourceInfo(id="a"*24, title="long video", kind="local", duration=4*3600)
    chunks = windows(0, source.duration, 120)
    assert chunks[0][0] == 0 and chunks[-1][1] == source.duration
    assert all(0 < end-start <= 120 for start, end in chunks)
    assert all(right[0] < left[1] for left, right in zip(chunks, chunks[1:]))
    usage = estimate(req, source)
    assert usage["provider_requests"] == len(chunks)
    assert usage["frames"] == settings.analysis_frames_per_chunk*len(chunks)
    valid = validate_findings(finding(10, 20, 10, "cinematic"), 0, 120, [0, 10, 20])
    assert len(valid.observations) == 1
    for bad in (finding(10, 200, 10), finding(10, 20, 11), finding(20, 10, 10)):
        with pytest.raises(ValueError, match="out-of-range"):
            validate_findings(bad, 0, 120, [0, 10, 20])
    recommendations = recommend(req, [valid], 0, source.duration)
    assert all(300 <= c.duration <= 600 for c in recommendations)
    assert recommend(req, [finding(kind="action")], 0, 1000) == []
    assert "context" in recommendations[0].metadata.selection_reason or "Original footage" in recommendations[0].metadata.selection_reason


def test_export_rejects_invalid_or_entirely_removed_clips():
    for changes in ({"start": 10, "end": 5}, {"start": float("inf")}, {"cuts": [{"start": "0", "end": "10"}]}):
        args = {"id": "test", "source_id": "a"*24, "name": "Test", "start": 0, "end": 10, **changes}
        with pytest.raises(ValueError):
            ExportClip(**args)
    with pytest.raises(ValueError):
        ExportBatchRequest(clips=[])


def test_no_commentary_vertical_preserves_audio_processing_choice():
    req = VerticalRenderRequest(url="cached", start_time="0", audio_config=AudioConfig(normalize_loudnorm=False))
    cmd, _ = build_vertical_ffmpeg_command(Path("source.mp4"), True, 0, 2, req, None, None, Path("out.mp4"), "libx264", "fast_studio")
    assert "loudnorm" not in " ".join(cmd)
    assert "volume=" not in " ".join(cmd)
    assert "atrim=start=0.000:end=2.000" in " ".join(cmd)


def test_local_loading_preview_deduplication_and_secure_settings(sample_video, monkeypatch):
    with TestClient(app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 50000), headers={"X-StreamCut-Client": "studio"}) as client:
        with sample_video.open("rb") as content:
            response = client.post("/api/sources/upload", files={"file": ("test.mp4", content, "video/mp4")})
        assert response.status_code == 200
        source = response.json()
        assert source["ready"] and source["duration"] >= 3
        assert "file_path" not in source
        duplicate = client.post("/api/sources/upload", files={"file": ("again.mp4", sample_video.read_bytes(), "video/mp4")}).json()
        assert duplicate["id"] == source["id"]
        assert len(client.get("/api/sources").json()) == 1
        preview = client.get(f"/api/sources/{source['id']}/preview?start=0.5&end=1.5")
        assert preview.status_code == 200 and preview.headers["content-type"] == "video/mp4"
        preview_path = sample_video.parent / "browser_preview.mp4"
        preview_path.write_bytes(preview.content)
        info = probe_media(preview_path)
        assert abs(info.duration-1) < .15 and info.has_audio
        assert client.get(f"/api/sources/{source['id']}/preview?start=2&end=1").status_code == 400
        assert client.get("/api/sources/invalid/file").status_code == 404
        assert client.post("/api/sources/upload", files={"file": ("bad.mp4", b"not a video", "video/mp4")}).status_code == 400
        assert client.post("/api/sources/youtube", json={"url": "http://localhost:1234"}).status_code == 400
        monkeypatch.setattr(settings, "gemini_api_key", "test-secret-not-for-clients")
        info = client.get("/api/providers")
        assert info.status_code == 200 and "test-secret-not-for-clients" not in info.text
        assert client.post("/api/highlights", json={"source_id": source["id"], "provider": "gemini", "model": "vision", "mode": "custom", "prompt": "test", "min_duration": 1, "max_duration": 2}).status_code == 400
        assert "test-secret-not-for-clients" not in safe_error(RuntimeError("failed test-secret-not-for-clients"))


@pytest.mark.asyncio
async def test_real_evidence_and_cached_analysis_without_provider_calls_on_retry(sample_video, monkeypatch):
    source = register_sample(sample_video)
    monkeypatch.setattr(settings, "analysis_frames_per_chunk", 2)
    calls = []

    async def vision(_):
        return None

    async def provider(req, prompt, images, audio):
        assert len(images) == 2 and all(data.startswith(b"\xff\xd8") for _, data in images)
        assert "Original-video interval" in prompt
        calls.append((images, audio))
        return finding(0, 2, images[0][0])

    monkeypatch.setattr(gaming_provider, "ensure_vision", vision)
    monkeypatch.setattr(gaming_provider, "analyze_chunk", provider)
    req = AnalysisRequest(source_id=source.id, provider="ollama", model="test-vision", mode="custom", prompt="test pattern", min_duration=1, max_duration=2)
    manager = AnalysisManager()
    job = manager.start(req)
    await manager.tasks[job.id]
    assert job.stage == "ready", job.error
    assert len(job.clips) == 1 and job.requests_completed == 1
    assert calls[0][1] is None  # Local Ollama adapter never sends audio as if it understood it.
    cached = manager.start(req)
    await manager.tasks[cached.id]
    assert cached.stage == "ready" and cached.cache_hit
    assert len(calls) == 1
    assert len(list(settings.analysis_cache_dir.glob("*/evidence_*/frame_*.jpg"))) == 2


@pytest.mark.asyncio
async def test_cancellation_and_error_recovery_do_not_invent_results(sample_video, monkeypatch):
    source = register_sample(sample_video)
    started = asyncio.Event()

    async def vision(_):
        started.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(gaming_provider, "ensure_vision", vision)
    req = AnalysisRequest(source_id=source.id, provider="ollama", model="vision", mode="custom", prompt="test", min_duration=1, max_duration=2)
    manager = AnalysisManager()
    job = manager.start(req)
    task = manager.tasks[job.id]
    await started.wait()
    manager.cancel(job.id)
    await task
    assert job.stage == "cancelled" and not job.clips
    assert AnalysisManager().get(job.id).stage == "cancelled"


@pytest.mark.asyncio
async def test_real_mixed_batch_exports_approved_cuts_audio_sync_and_retry(sample_video, monkeypatch):
    source = register_sample(sample_video)
    clips = [ExportClip(id="h", source_id=source.id, name="Horizontal", start=.25, end=2.75,
                        cuts=[CutSegment(start="1", end="1.5")], metadata=metadata()),
             ExportClip(id="v", source_id=source.id, name="Vertical", start=.25, end=1.75, aspect_ratio="9:16")]
    manager = CinematicExportManager()
    real_render = manager.render_item
    failed = False

    async def fail_once(item):
        nonlocal failed
        if item.clip.id == "v" and not failed:
            failed = True
            raise RuntimeError("Test transient encoder failure")
        await real_render(item)

    monkeypatch.setattr(manager, "render_item", fail_once)
    batch = manager.start(ExportBatchRequest(clips=clips))
    await manager.tasks[batch.id]
    assert batch.stage == "error"
    assert [i.stage for i in batch.items] == ["ready", "error"]
    assert batch.download_url
    manager.retry(batch.id, batch.items[1].id)
    await manager.tasks[batch.id]
    assert batch.stage == "ready", batch.model_dump_json()
    assert batch.items[0].clip.audio.normalize_loudnorm is False
    for item, expected_duration, dimensions in [(batch.items[0], 2, (1920, 1080)), (batch.items[1], 1.5, (1080, 1920))]:
        video = settings.outputs_dir / Path(item.output_url).name
        info = probe_media(video)
        assert (info.width, info.height) == dimensions
        assert info.has_audio and abs(info.duration-expected_duration) < .2
        probe = json.loads(subprocess.check_output(["ffprobe", "-v", "quiet", "-show_streams", "-of", "json", str(video)]))
        streams = {s["codec_type"]: s for s in probe["streams"]}
        assert abs(float(streams["video"]["duration"])-float(streams["audio"]["duration"])) < .15
        assert abs(float(streams["video"].get("start_time", 0))-float(streams["audio"].get("start_time", 0))) < .05
    with zipfile.ZipFile(settings.outputs_dir / f"cinematic_{batch.id}.zip") as bundle:
        assert len([name for name in bundle.namelist() if name.endswith(".mp4")]) == 2
        assert json.loads(bundle.read("01_metadata.json"))["titles"] == metadata().titles
    restored = CinematicExportManager().get(batch.id)
    assert restored.stage == "ready" and len(restored.items) == 2


def test_provider_failure_is_exposed_honestly_without_credentials(workspace, monkeypatch):
    async def fail(choice):
        raise gaming_provider.ProviderError("No provider configured")
    monkeypatch.setattr(gaming_provider, "test_connection", fail)
    with TestClient(app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 50000), headers={"X-StreamCut-Client": "studio"}) as client:
        response = client.post("/api/providers/test", json={"provider": "ollama", "model": "vision"})
        assert response.status_code == 400
        assert response.json()["detail"] == "No provider configured"


@pytest.mark.asyncio
async def test_gemini_adapter_sends_real_modalities_and_never_returns_key(workspace, monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "test-backend-key")
    captured = []

    class FakeModels:
        async def generate_content(self, **kwargs):
            captured.append(kwargs)
            return SimpleNamespace(text=finding().model_dump_json())

    class FakeAio:
        models = FakeModels()
        async def aclose(self):
            pass

    monkeypatch.setattr(gaming_provider.genai, "Client", lambda **kwargs: SimpleNamespace(aio=FakeAio()))
    req = AnalysisRequest(source_id="a"*24, provider="gemini", model="vision", mode="custom", prompt="test", min_duration=1, max_duration=2)
    result = await gaming_provider.analyze_chunk(req, "Only describe supplied evidence", [(0, b"test-jpeg")], b"test-audio")
    assert result.observations
    parts = captured[0]["contents"]
    assert [(p.inline_data.mime_type, p.inline_data.data) for p in parts if p.inline_data] == [("image/jpeg", b"test-jpeg"), ("audio/mpeg", b"test-audio")]
    assert "test-backend-key" not in result.model_dump_json()


@pytest.mark.asyncio
async def test_text_only_ollama_is_rejected(workspace, monkeypatch):
    class Response:
        is_success = True
        def raise_for_status(self):
            pass
        def json(self):
            return {"capabilities": ["completion"]}

    class Client:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def post(self, *args, **kwargs):
            return Response()

    monkeypatch.setattr(gaming_provider.httpx, "AsyncClient", lambda **kwargs: Client())
    with pytest.raises(gaming_provider.ProviderError, match="vision capability"):
        await gaming_provider.ensure_vision(AnalysisRequest(source_id="a"*24, provider="ollama", model="text-only"))


def test_cloud_provider_test_requires_consent(workspace):
    with TestClient(app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 50000), headers={"X-StreamCut-Client": "studio"}) as client:
        response = client.post("/api/providers/test", json={"provider": "gemini", "model": "vision"})
        assert response.status_code == 400
        assert "Approve" in response.json()["detail"]


@pytest.mark.asyncio
async def test_failed_analysis_retries_only_uncached_chunks(sample_video, monkeypatch):
    source = register_sample(sample_video, duration=50)
    monkeypatch.setattr(settings, "analysis_chunk_seconds", 30)
    calls = []

    async def vision(_):
        pass

    async def evidence(video, start, end, folder, with_audio, has_audio):
        return [(start, b"test")], None, {}

    async def provider(req, prompt, images, audio):
        calls.append(images[0][0])
        if len(calls) == 2:
            raise gaming_provider.ProviderError("Test quota error")
        start = images[0][0]
        return finding(start, start+2, start)

    monkeypatch.setattr(gaming_provider, "ensure_vision", vision)
    monkeypatch.setattr(gaming_provider, "analyze_chunk", provider)
    monkeypatch.setattr(gaming_analysis, "extract_evidence", evidence)
    req = AnalysisRequest(source_id=source.id, provider="ollama", model="vision", mode="custom", prompt="test", min_duration=1, max_duration=2)
    manager = AnalysisManager()
    first = manager.start(req)
    await manager.tasks[first.id]
    assert first.stage == "error" and first.completed_chunks == 1
    second = manager.start(req)
    await manager.tasks[second.id]
    assert second.stage == "ready" and second.requests_completed == 1
    assert calls == [0, 22.5, 22.5]
