import asyncio
import io
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.config import settings
from app.services.job_manager import job_manager


def clip(**updates):
    return {"url": "https://youtu.be/example", "start_time": "00:00:10", **updates}


def test_batch_validates_all_clips_before_starting(monkeypatch):
    def unexpected_start(*args):
        pytest.fail("Invalid batches must not launch any jobs")

    monkeypatch.setattr(job_manager, "start_vertical_batch", unexpected_start)
    with TestClient(app) as client:
        assert client.post("/api/vertical-batches", json={"clips": []}).status_code == 422
        assert client.post("/api/vertical-batches", json={"clips": [clip()] * 11}).status_code == 422
        response = client.post("/api/vertical-batches", json={"clips": [clip(), clip(end_mode="timestamp", end_time="00:00:01")]})
        assert response.status_code == 400
        assert "Clip 2" in response.json()["detail"]
        assert client.get("/api/vertical-batches/missing/download").status_code == 404


@pytest.mark.parametrize("clip_count,failed_index", [(1, None), (3, None), (3, 1), (10, None)])
def test_batch_processes_in_order_preserves_settings_and_packages_finished_clips(monkeypatch, tmp_path, clip_count, failed_index):
    monkeypatch.setattr(settings, "outputs_dir", tmp_path)
    calls = []
    active = 0

    async def fake_pipeline(job, req):
        nonlocal active
        active += 1
        assert active == 1
        index = len(calls)
        calls.append((req.start_time, req.subtitle_config.highlight_color, req.gemini_api_key))
        job.stage = "rendering"
        await asyncio.sleep(0.02)
        if index == failed_index:
            job.stage = "error"
            job.error = "Simulated clip failure"
        else:
            job.output_filename = f"{job.job_id}.mp4"
            (tmp_path / job.output_filename).write_bytes(f"video {index}".encode())
            job.output_url = f"/api/outputs/{job.output_filename}"
            job.progress = 100
            job.stage = "ready"
        active -= 1

    monkeypatch.setattr(job_manager, "_run_vertical_pipeline", fake_pipeline)
    colors = ["#FF3B30", "#FFD60A", "#0A84FF"]
    with TestClient(app) as client:
        response = client.post("/api/vertical-batches", headers={"X-Gemini-Api-Key": "test-key"}, json={"clips": [
            clip(start_time=f"00:00:{i + 10}", subtitle_config={"highlight_color": color})
            for i, color in [(i, colors[i % len(colors)]) for i in range(clip_count)]
        ]})
        assert response.status_code == 200
        batch_id = response.json()["batch_id"]
        assert client.get(f"/api/vertical-batches/{batch_id}/download").status_code == 409
        for _ in range(200):
            batch = client.get(f"/api/vertical-batches/{batch_id}").json()
            if batch["stage"] != "running":
                break
            time.sleep(0.01)
        assert batch["stage"] == ("ready" if failed_index is None else "error")
        assert len(batch["clips"]) == clip_count
        assert calls == [(f"00:00:{i + 10}", colors[i % len(colors)], "test-key") for i in range(clip_count)]
        archive_response = client.get(batch["download_url"])
        assert archive_response.status_code == 200
        assert archive_response.headers["content-type"] == "application/zip"
        with zipfile.ZipFile(io.BytesIO(archive_response.content)) as archive:
            assert archive.namelist() == [f"clip_{i + 1:02d}.mp4" for i in range(clip_count) if i != failed_index]
            for i in range(clip_count):
                if i != failed_index:
                    assert archive.read(f"clip_{i + 1:02d}.mp4") == f"video {i}".encode()
                    output = client.get(batch["clips"][i]["output_url"] + "?download=1")
                    assert output.content == f"video {i}".encode()
