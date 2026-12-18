"""Provider contract tests: mocked cloud responses, real local configuration boundaries."""
import asyncio
import json
import time
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.ai_contracts import ProviderChoice, SaveProviderRequest, TaskSettingsRequest
from app.config import settings
from app.gaming_models import AnalysisRequest, AnalysisStatus, SourceInfo, ClipMetadata
from app.main import app
from app.services import ai_registry, gaming_provider, transcript_preparation, gaming_analysis
from app.services.ai_catalog import model_catalog, normalize_model, ProviderError
from app.services.ai_preferences import ai_preferences
from app.services.credential_vault import credential_vault, CredentialError
from app.services.ass_generator import WordTimestamp
from test_gaming import workspace, sample_video, register_sample, finding, metadata


def local_client(**kwargs):
    return TestClient(app, base_url="http://127.0.0.1:8000", client=("127.0.0.1", 50000),
                      headers={"X-StreamCut-Client": "studio"}, **kwargs)


def mock_http(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))


def save(provider="gemini", model="vision", key="test-private-credential-value"):
    return ai_preferences.save_provider(SaveProviderRequest(provider=provider, model=model, api_key=key))


def cache_model(provider, model, **caps):
    info = normalize_model(provider, {"id": model, "capabilities": caps})
    model_catalog.cache[provider] = (time.monotonic(), [info])
    return info


def test_keys_are_separate_os_records_never_preferences_or_responses():
    with local_client() as client:
        for provider in ("gemini", "openai", "openrouter"):
            secret = "test-private-value-for-"+provider
            response = client.post("/api/ai/settings/provider", json={"provider": provider, "model": provider+"-model", "api_key": secret})
            assert response.status_code == 200
            assert secret not in response.text and secret not in ai_preferences.path.read_text()
            assert credential_vault.get(provider) == secret
            row = next(p for p in response.json()["providers"] if p["id"] == provider)
            assert row["key_mask"] == "••••••••" and row["key_source"] == "saved"
        assert client.get("/api/ai/settings").json()["default"]["provider"] == "openrouter"
        response = client.post("/api/ai/settings/provider", json={"provider": "gemini", "model": "gemini-model"})
        assert response.json()["default"] == {"provider": "gemini", "model": "gemini-model"}
        assert credential_vault.get("openai") == "test-private-value-for-openai"
        assert client.delete("/api/ai/settings/gemini/key").status_code == 200
        assert credential_vault.get("gemini") is None
        assert credential_vault.get("openai") is not None


def test_key_can_be_saved_before_model_discovery_and_environment_is_optional(monkeypatch):
    with local_client() as client:
        assert client.post("/api/ai/settings/provider", json={"provider": "openai", "api_key": "test-new-private-value"}).status_code == 200
    assert ai_preferences.snapshot()["default"]["model"] == ""
    monkeypatch.setattr(settings, "openai_api_key", "test-optional-environment-value")
    assert credential_vault.get("openai") == "test-new-private-value"
    ai_preferences.remove_key("openai")
    assert credential_vault.get("openai") == "test-optional-environment-value"
    assert credential_vault.status("openai")["key_source"] == "environment"


def test_locked_vault_never_writes_a_plaintext_fallback(monkeypatch):
    def fail(*args):
        raise RuntimeError("locked")
    monkeypatch.setattr(credential_vault.backend, "set", fail)
    with local_client() as client:
        result = client.post("/api/ai/settings/provider", json={"provider": "openai", "api_key": "test-locked-private-value"})
        assert result.status_code == 400 and "plaintext" in result.text
        assert "test-locked-private-value" not in result.text
    assert not ai_preferences.path.exists()


@pytest.mark.parametrize("headers", [{"Origin": "https://untrusted.example"}, {"Sec-Fetch-Site": "cross-site"}, {"Host": "rebound.example"}, {"X-StreamCut-Client": "wrong"}])
def test_configuration_rejects_cross_site_access(headers):
    with local_client() as client:
        assert client.get("/api/ai/settings", headers=headers).status_code == 403
        assert client.post("/api/ai/settings/provider", json={"provider": "openai", "api_key": "test-private-value"}, headers=headers).status_code == 403
    assert not ai_preferences.path.exists()


def test_remote_client_and_missing_header_are_rejected():
    with TestClient(app, base_url="http://127.0.0.1", client=("192.0.2.2", 50), headers={"X-StreamCut-Client": "studio"}) as client:
        assert client.get("/api/ai/settings").status_code == 403
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50)) as client:
        assert client.get("/api/ai/settings").status_code == 403


def test_validation_errors_do_not_echo_credentials():
    with local_client() as client:
        for secret in ("short", "invalid key with spaces"):
            response = client.post("/api/ai/settings/provider", json={"provider": "openai", "api_key": secret})
            assert response.status_code == 422 and secret not in response.text
            assert all("input" not in e for e in response.json()["detail"])
        response = client.post("/api/ai/settings/provider", json={"provider": "openai", "model": "sk-example-not-a-real-key"})
        assert response.status_code == 422 and "sk-example-not-a-real-key" not in response.text


def test_task_choices_are_optional_and_do_not_change_primary_credentials():
    save()
    choice = ProviderChoice(provider="openai", model="text-writer")
    ai_preferences.save_tasks(TaskSettingsRequest(advanced=True, tasks={"metadata": choice, "editing": choice, "transcript": choice}))
    assert ai_preferences.resolve("analysis").provider == "gemini"
    assert ai_preferences.resolve("editing") == choice
    assert ai_preferences.task_override("transcript") == choice
    ai_preferences.save_tasks(TaskSettingsRequest(advanced=False, tasks={"editing": choice}))
    assert ai_preferences.resolve("editing").provider == "gemini"
    assert ai_preferences.task_override("transcript") is None
    assert "test-private-credential-value" not in ai_preferences.path.read_text()


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["gemini", "openai", "openrouter"])
async def test_live_catalog_contract_pagination_capabilities_and_cache(provider, monkeypatch):
    save(provider)
    seen = []
    def handler(request):
        seen.append(request)
        if provider == "gemini":
            assert request.headers["x-goog-api-key"] == "test-private-credential-value"
            assert "key=" not in str(request.url)
            if request.url.params.get("pageToken") is None:
                return httpx.Response(200, json={"models": [{"name": "models/vision-new", "displayName": "Vision New", "inputTokenLimit": 8192, "supportedGenerationMethods": ["generateContent"]}], "nextPageToken": "second"})
            return httpx.Response(200, json={"models": [{"name": "models/text-new"}]})
        assert request.headers["Authorization"].startswith("Bearer ")
        if provider == "openai":
            return httpx.Response(200, json={"data": [{"id": "available-new-model", "owned_by": "openai"}]})
        return httpx.Response(200, json={"data": [{"id": "maker/vision-new", "name": "Maker Vision", "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]}, "pricing": {"prompt": "0", "completion": "0"}, "supported_parameters": ["structured_outputs"]}]})
    mock_http(monkeypatch, handler)
    catalog = await model_catalog.list(provider)
    assert catalog
    if provider == "openrouter":
        assert catalog[0].capabilities.image is True and catalog[0].capabilities.video is False
        assert catalog[0].capabilities.structured_output is True and catalog[0].is_free is True
        assert catalog[0].owner == "maker"
    else:
        assert catalog[0].capabilities.image is None and catalog[0].capabilities.video is None
        assert catalog[0].is_free is None
    count = len(seen)
    await model_catalog.list(provider)
    assert len(seen) == count
    await model_catalog.list(provider, refresh=True)
    assert len(seen) > count
    assert len(seen) == (4 if provider == "gemini" else 2)


def test_unknown_dynamic_and_paid_pricing_never_labelled_free():
    for prices in ({}, {"prompt": "-1", "completion": "0"}, {"prompt": "NaN", "completion": "0"}):
        assert normalize_model("openrouter", {"id": "maker/model", "pricing": prices}).is_free is None
    model = normalize_model("openrouter", {"id": "maker/model", "pricing": {"prompt": "0.000001", "completion": "0.000002"}})
    assert model.is_free is False
    model = normalize_model("openrouter", {"id": "maker/model", "capabilities": {"video": True}})
    assert model.capabilities.video is True and model.capabilities.image is None


class Answer(BaseModel):
    answer: str


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["openai", "openrouter"])
async def test_generation_sends_selected_model_timestamped_images_and_native_audio(provider, monkeypatch):
    save(provider)
    calls = []
    def handler(request):
        payload = json.loads(request.content)
        calls.append(payload)
        assert payload["model"] == "vision" and "fallbacks" not in payload
        assert request.headers["Authorization"] == "Bearer test-private-credential-value"
        if provider == "openai":
            assert str(request.url) == "https://api.openai.com/v1/responses"
            assert payload["store"] is False and payload["text"]["format"]["type"] == "json_schema"
            content = payload["input"][0]["content"]
            assert any(p["type"] == "input_image" for p in content)
            assert any(p.get("audio_url", "").startswith("data:audio/mpeg;base64,") for p in content)
            return httpx.Response(200, json={"output": [{"type": "message", "content": [{"type": "output_text", "text": '{"answer":"observed"}'}]}], "usage": {"input_tokens": 20, "output_tokens": 5}})
        assert str(request.url) == "https://openrouter.ai/api/v1/chat/completions"
        assert payload["provider"]["allow_fallbacks"] is False
        content = payload["messages"][0]["content"]
        assert any(p["type"] == "image_url" for p in content)
        assert any(p.get("input_audio", {}).get("format") == "mp3" for p in content)
        return httpx.Response(200, json={"choices": [{"message": {"content": '{"answer":"observed"}'}}], "usage": {"prompt_tokens": 20, "completion_tokens": 5, "cost": .0001}})
    mock_http(monkeypatch, handler)
    ledger = []
    token = ai_registry.usage_ledger.set(ledger)
    try:
        result = await ai_registry.generate_json(ProviderChoice(provider=provider, model="vision"), "Analyze actual evidence", [(12.5, b"test-jpeg")], b"test-mp3", Answer)
    finally:
        ai_registry.usage_ledger.reset(token)
    assert result.answer == "observed" and len(calls) == 1
    assert "12.500" in json.dumps(calls[0])
    assert ledger[0]["input_tokens"] == 20 and ledger[0]["output_tokens"] == 5
    assert ledger[0]["cost_usd"] == (.0001 if provider == "openrouter" else None)


@pytest.mark.asyncio
@pytest.mark.parametrize("provider", ["openai", "openrouter", "gemini"])
async def test_quota_error_never_exposes_upstream_secrets_or_switches(provider, monkeypatch):
    save(provider)
    calls = []
    if provider == "gemini":
        class FakeModels:
            async def generate_content(self, **kwargs):
                calls.append(kwargs)
                exc = RuntimeError("test-private-credential-value")
                exc.code = 429
                raise exc
        async def close():
            pass
        monkeypatch.setattr(ai_registry.genai, "Client", lambda **kwargs: SimpleNamespace(aio=SimpleNamespace(models=FakeModels(), aclose=close)))
    else:
        def handler(request):
            calls.append(request)
            return httpx.Response(429, json={"error": {"message": "test-private-credential-value"}})
        mock_http(monkeypatch, handler)
    with pytest.raises(ProviderError, match="quota") as error:
        await ai_registry.generate_json(ProviderChoice(provider=provider, model="chosen"), "test", [], None, Answer)
    assert "test-private-credential-value" not in str(error.value)
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_manual_unknown_model_can_be_explicitly_verified_and_secret_reply_redacted(monkeypatch):
    save("openai", "manual-model")
    async def fake_generate(choice, prompt, images, audio, schema):
        assert images and not audio
        return ai_registry.validate_response('{"answer":"test-private-credential-value"}', schema, "openai")
    monkeypatch.setattr(gaming_provider, "generate_json", fake_generate)
    def handler(request):
        return httpx.Response(200, json={"data": []})
    mock_http(monkeypatch, handler)
    choice = ProviderChoice(provider="openai", model="manual-model")
    with pytest.raises(ProviderError, match="not verified"):
        await ai_registry.ensure_vision(choice)
    result = await gaming_provider.test_connection(choice)
    assert result["test_result"] == "[redacted]"
    assert "test-private-credential-value" not in ai_preferences.path.read_text()
    await ai_registry.ensure_vision(choice)
    assert model_catalog.suggestions() == [choice.model_dump()]
    info = await model_catalog.get(choice)
    assert info.capabilities.image is True and info.capabilities.video is None


def test_editing_uses_saved_task_model_and_requires_cloud_approval(monkeypatch):
    save()
    ai_preferences.save_tasks(TaskSettingsRequest(advanced=True, tasks={"editing": ProviderChoice(provider="openai", model="editor-text")}))
    seen = []
    async def fake_generate(choice, prompt, images, audio, schema):
        seen.append(choice)
        return schema(trim_range={"start": "0", "end": "50"})
    monkeypatch.setattr("app.ai_api.generate_json", fake_generate)
    with local_client() as client:
        assert client.post("/api/ai/plan", json={"prompt": "keep the opening"}).status_code == 400
        response = client.post("/api/ai/plan", json={"prompt": "keep the opening", "cloud_consent": True, "video_duration": 100})
        assert response.status_code == 200, response.text
        assert response.json()["model_used"] == "editor-text"
    assert len(seen) == 1 and seen[0].provider == "openai"


@pytest.mark.asyncio
async def test_subtitle_preparation_preserves_original_timecodes_and_rejects_bad_references(monkeypatch):
    words = [WordTimestamp("helo", 1.2, 1.5), WordTimestamp("there", 1.5, 2.0)]
    async def correct(*args):
        return transcript_preparation.SubtitleCorrections(corrections=[{"index": 0, "text": "Hello"}])
    monkeypatch.setattr(transcript_preparation, "generate_json", correct)
    result = await transcript_preparation.prepare_subtitle_words(ProviderChoice(provider="openai", model="text"), words)
    assert result[0].word == "Hello"
    assert [(w.start, w.end) for w in result] == [(w.start, w.end) for w in words]
    async def invalid(*args):
        return transcript_preparation.SubtitleCorrections(corrections=[{"index": 4, "text": "bad"}])
    monkeypatch.setattr(transcript_preparation, "generate_json", invalid)
    with pytest.raises(ValueError, match="invalid word reference"):
        await transcript_preparation.prepare_subtitle_words(ProviderChoice(provider="openai", model="text"), words)


@pytest.mark.asyncio
async def test_mixed_task_analysis_uses_frames_transcript_metadata_and_signed_review(sample_video, monkeypatch):
    source = register_sample(sample_video)
    for provider, model in (("gemini", "vision"), ("openrouter", "writer"), ("openai", "transcript")):
        save(provider, model)
        cache_model(provider, model, image=provider == "gemini", text=True)
    ai_preferences.save_tasks(TaskSettingsRequest(advanced=True, tasks={"metadata": ProviderChoice(provider="openrouter", model="writer"), "transcript": ProviderChoice(provider="openai", model="transcript")}))
    req = AnalysisRequest(source_id=source.id, provider="gemini", model="vision", mode="custom", prompt="moving test pattern", min_duration=1, max_duration=2)
    review = gaming_analysis.estimate(req, source)
    assert review["provider_requests"] == 7  # 1 analysis + up to 5 metadata + 1 transcript
    assert review["local_transcription"] and review["requires_cloud_consent"]
    manager = gaming_analysis.AnalysisManager()
    with pytest.raises(ValueError, match="Review usage again"):
        manager.start(req.model_copy(update={"cloud_consent": True}))
    task_calls = []
    async def fake_transcript(*args):
        return '[{"word":"hello","start":0,"end":1}]'
    async def fake_generate(choice, prompt, images, audio, schema):
        task_calls.append((choice.provider, schema.__name__))
        if schema is transcript_preparation.TranscriptSummary:
            return schema(summary="Local ASR says hello.")
        assert schema is ClipMetadata and not images and audio is None
        return metadata()
    async def fake_analysis(choice, prompt, images, audio):
        assert images and audio is None and "local_ASR_words_unverified" in prompt
        task_calls.append((choice.provider, "frames"))
        return finding()
    monkeypatch.setattr(transcript_preparation, "local_transcript", fake_transcript)
    monkeypatch.setattr(transcript_preparation, "generate_json", fake_generate)
    monkeypatch.setattr(gaming_analysis, "generate_json", fake_generate)
    monkeypatch.setattr(gaming_provider, "analyze_chunk", fake_analysis)
    req = req.model_copy(update={"cloud_consent": True, "approval_id": review["approval_id"]})
    job = manager.start(req)
    await manager.tasks[job.id]
    assert job.stage == "ready", job.error
    assert job.clips and job.requests_completed == 3
    assert task_calls == [("openai", "TranscriptSummary"), ("gemini", "frames"), ("openrouter", "ClipMetadata")]
    again = manager.start(req)
    await manager.tasks[again.id]
    assert again.stage == "ready" and again.cache_hit and again.requests_completed == 0
    changed_capabilities = manager.start(req)
    cache_model("gemini", "vision", image=True, text=True, audio=True)
    await manager.tasks[changed_capabilities.id]
    assert changed_capabilities.stage == "error" and "capabilities changed" in changed_capabilities.error
    assert changed_capabilities.requests_completed == 0 and len(task_calls) == 3
    ai_preferences.save_tasks(TaskSettingsRequest(advanced=False))
    with pytest.raises(ValueError, match="Review usage again"):
        manager.start(req)
