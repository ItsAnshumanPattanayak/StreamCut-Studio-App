from fastapi.testclient import TestClient

from app.main import app
from app.services.job_manager import job_manager


client = TestClient(app)


def test_health_endpoint():
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["encoder"] in ("h264_nvenc", "libx264")
    assert isinstance(data["gemini_models"], list)  # Filled from the live catalog, not an outdated hardcoded list.


def test_media_upload_rename_and_delete():
    job_manager.assets.clear()
    files = {"file": ("funny.png", b"\x89PNG\r\n\x1a\nfake", "image/png")}
    resp = client.post("/api/media/upload", files=files, data={"tag": "@meme1"})
    assert resp.status_code == 200
    asset = resp.json()
    assert asset["tag"] == "@meme1"
    assert asset["media_type"] == "image"

    # Rename tag
    rename_resp = client.patch(f"/api/media/{asset['id']}", json={"tag": "laugh"})
    assert rename_resp.status_code == 200
    assert rename_resp.json()["tag"] == "@laugh"

    # List confirms renamed tag
    list_resp = client.get("/api/media")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1
    assert list_resp.json()[0]["tag"] == "@laugh"

    # Delete
    del_resp = client.delete(f"/api/media/{asset['id']}")
    assert del_resp.status_code == 200
    assert client.get("/api/media").json() == []


def test_render_rejects_missing_asset_tag():
    job_manager.assets.clear()
    payload = {
        "url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "edit_plan": {
            "title": "Test",
            "trim_range": {"start": "00:00:00", "end": "00:00:10"},
            "meme_insertions": [{"timestamp": "00:00:05", "asset_tag": "@missing_meme"}],
        },
    }
    resp = client.post("/api/render", json=payload)
    assert resp.status_code == 400
    assert "@missing_meme" in resp.json()["detail"]


def test_plan_endpoint_gemini_fallback_uses_sanitized_schema(monkeypatch):
    import json
    from types import SimpleNamespace
    from app.services import ai_parser

    captured_configs = []

    class FakeInteractions:
        def create(self, **kwargs):
            raise RuntimeError("interactions endpoint simulated fallback")

    class FakeModels:
        def generate_content(self, *, model, contents, config):
            captured_configs.append(config)
            return SimpleNamespace(
                parsed=None,
                text=json.dumps({
                    "title": "Test Highlight",
                    "trim_range": {"start": "01:30:00", "end": "01:40:00"},
                    "subtitle_windows": [{"start": "01:33:40", "end": "01:33:50", "style": "gaming_pop"}],
                    "meme_insertions": [{"timestamp": "01:35:20", "asset_tag": "@meme1"}],
                    "zoom_effects": [{"start": "01:36:00", "end": "01:36:08", "zoom_factor": 1.2}],
                    "fade_config": {"fade_in_duration": 0.5, "fade_out_duration": 0.5, "crossfade_cuts": True},
                }),
            )

    class FakeClient:
        def __init__(self, api_key=None):
            self.interactions = FakeInteractions()
            self.models = FakeModels()

    monkeypatch.setattr(ai_parser.genai, "Client", FakeClient)

    resp = client.post(
        "/api/plan",
        headers={"X-Gemini-Api-Key": "test-key"},
        json={
            "prompt": "Cut this livestream from 1:30:00 to 1:40:00. Add Gaming Pop subtitles from 1:33:40 to 1:33:50.",
            "ai_mode": "gemini",
            "gemini_model": "gemini-3.5-flash-lite",
            "available_tags": ["@meme1"],
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["edit_plan"]["trim_range"]["start"] == "01:30:00"
    assert data["edit_plan"]["subtitle_windows"][0]["style"] == "gaming_pop"
    assert len(captured_configs) == 1
    schema_dump = json.dumps(captured_configs[0].response_json_schema)
    assert "exclusiveMinimum" not in schema_dump
    assert "exclusiveMaximum" not in schema_dump
    assert "$defs" not in schema_dump
