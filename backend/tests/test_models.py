import pytest

from app.models import (
    AudioConfig,
    CutSegment,
    EditPlan,
    FadeConfig,
    MemeInsertion,
    OverlayAction,
    SpeedSegment,
    SubtitleWindow,
    TrimRange,
    ZoomEffect,
    compute_download_window,
    format_ass_timestamp,
    format_timestamp,
    parse_timestamp,
    remap_plan_to_relative,
)


def test_parse_and_format_timestamps():
    assert parse_timestamp("1:30:00") == 5400.0
    assert parse_timestamp("05:20") == 320.0
    assert parse_timestamp("45.5") == 45.5
    assert parse_timestamp(120) == 120.0
    assert format_timestamp(5400.0) == "01:30:00"
    assert format_timestamp(90.5, include_ms=True) == "00:01:30.500"
    assert format_ass_timestamp(93.45) == "0:01:33.45"

    with pytest.raises(ValueError):
        parse_timestamp("1:75:00")
    with pytest.raises(ValueError):
        parse_timestamp(-5)


def test_compute_download_window_and_remap():
    plan = EditPlan(
        title="Boss Fight Highlight",
        trim_range=TrimRange(start="1:30:00", end="1:40:00"),
        cut_segments=[CutSegment(start="1:31:00", end="1:31:30")],
        subtitle_windows=[SubtitleWindow(start="1:33:40", end="1:33:50", style="gaming_pop")],
        meme_insertions=[MemeInsertion(timestamp="1:35:20", asset_tag="meme1", transition="fade")],
        overlays=[OverlayAction(start="1:34:00", duration=4.0, asset_tag="@laugh", position="top-right")],
        zoom_effects=[ZoomEffect(start="1:36:00", end="1:36:08", zoom_factor=1.2)],
        speed_segments=[SpeedSegment(start="1:37:00", end="1:37:20", speed=1.5)],
        fade_config=FadeConfig(fade_in_duration=0.5, fade_out_duration=0.5),
        audio_config=AudioConfig(normalize_loudnorm=True, volume_boost_db=2.0),
    )

    dl_start, dl_end = compute_download_window(plan, video_duration=10800.0, buffer_seconds=5.0)
    # 1:30:00 = 5400s -> -5s = 5395s; 1:40:00 = 6000s -> +5s = 6005s
    assert dl_start == 5395.0
    assert dl_end == 6005.0

    rel = remap_plan_to_relative(plan, dl_start)
    assert rel.trim_range.start_seconds == pytest.approx(5.0)
    assert rel.trim_range.end_seconds == pytest.approx(605.0)
    assert rel.cut_segments[0].start_seconds == pytest.approx(65.0)
    assert rel.subtitle_windows[0].start_seconds == pytest.approx(225.0)
    assert rel.meme_insertions[0].asset_tag == "@meme1"
    assert rel.meme_insertions[0].timestamp_seconds == pytest.approx(325.0)
    assert rel.zoom_effects[0].start_seconds == pytest.approx(365.0)
    assert rel.zoom_effects[0].end_seconds == pytest.approx(373.0)
    assert rel.overlays[0].start_seconds == pytest.approx(245.0)
    assert rel.speed_segments[0].start_seconds == pytest.approx(425.0)


def test_download_window_clamps_to_zero_and_duration():
    plan = EditPlan(trim_range=TrimRange(start="00:00:02", end="00:00:58"))
    dl_start, dl_end = compute_download_window(plan, video_duration=60.0, buffer_seconds=5.0)
    assert dl_start == 0.0
    assert dl_end == 60.0


def test_edit_plan_schema_compatible_with_google_genai():
    from google.genai import _transformers, types
    from app.services.ai_parser import sanitize_gemini_schema

    raw_schema = EditPlan.model_json_schema()
    sanitized = sanitize_gemini_schema(raw_schema)
    assert "$defs" not in sanitized

    # Verify google-genai's Schema transformer accepts EditPlan directly (no exclusiveMinimum/Maximum)
    t_schema = _transformers.t_schema(None, EditPlan)
    assert "overlays" in t_schema.properties

    # Verify sanitizer also strips unsupported keys on arbitrary schemas
    dirty = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "type": "object",
        "additionalProperties": False,
        "$defs": {"Item": {"type": "number", "exclusiveMinimum": 0.1, "exclusiveMaximum": 9.9}},
        "properties": {"item": {"$ref": "#/$defs/Item"}},
    }
    cleaned = sanitize_gemini_schema(dirty)
    assert "$schema" not in cleaned
    assert "additionalProperties" not in cleaned
    assert "$defs" not in cleaned
    assert cleaned["properties"]["item"]["minimum"] == 0.1
    assert cleaned["properties"]["item"]["maximum"] == 9.9
    assert "exclusiveMinimum" not in cleaned["properties"]["item"]
    assert "exclusiveMaximum" not in cleaned["properties"]["item"]

    cfg = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_json_schema=sanitized,
    )
    assert cfg.response_json_schema is not None
