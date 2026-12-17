from pathlib import Path
import subprocess

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import VerticalRenderRequest, VerticalSubtitleConfig
from app.services.ass_generator import (
    WordTimestamp,
    generate_vertical_ass_content,
    hex_to_ass_color,
)
from app.services.ffmpeg_engine import probe_media
from app.services.vertical_engine import (
    build_vertical_ffmpeg_command,
    generate_top_banner_png,
    get_vertical_dimensions,
    prepare_and_render_vertical_sync,
)


client = TestClient(app)


def test_vertical_time_bounds_timestamp_and_duration():
    req_dur = VerticalRenderRequest(
        url="https://youtu.be/abc",
        start_time="1:27:53",
        end_mode="duration",
        duration_value=40,
        duration_unit="sec",
        video_duration=7200.0,
    )
    s, e = req_dur.resolve_time_bounds()
    assert s == 5273.0
    assert e == 5313.0

    req_min = VerticalRenderRequest(
        url="https://youtu.be/abc",
        start_time="10:00",
        end_mode="duration",
        duration_value=2,
        duration_unit="min",
    )
    assert req_min.resolve_time_bounds() == (600.0, 720.0)

    req_ts = VerticalRenderRequest(
        url="https://youtu.be/abc",
        start_time="1:27:53",
        end_mode="timestamp",
        end_time="1:28:33",
    )
    assert req_ts.resolve_time_bounds() == (5273.0, 5313.0)

    with pytest.raises(ValueError):
        VerticalRenderRequest(
            url="https://youtu.be/abc",
            start_time="00:05:00",
            end_mode="timestamp",
            end_time="00:04:00",
        ).resolve_time_bounds()


def test_hex_to_ass_bgr_conversion_and_vertical_ass_styles():
    # Red #FF3B30 -> &H00303BFF&
    assert hex_to_ass_color("#FF3B30") == "&H00303BFF&"
    # Blue #0A84FF -> &H00FF840A&
    assert hex_to_ass_color("#0A84FF") == "&H00FF840A&"

    words = [
        WordTimestamp("what's", 0.2, 0.5),
        WordTimestamp("wrong?", 0.52, 0.95),
    ]
    cfg = VerticalSubtitleConfig(
        highlight_color="#FF3B30",
        base_color="#FFFFFF",
        background="dark_translucent",
        pop_style="word_highlight_pop",
        position="below_gameplay",
    )
    ass = generate_vertical_ass_content(words, cfg, play_res_x=1440, play_res_y=2560)
    assert "PlayResX: 1440" in ass
    assert "PlayResY: 2560" in ass
    assert "BorderStyle" in ass
    assert "&H59000000&" in ass
    assert "{\\1c&H00303BFF&\\t(0,90,\\fscx112\\fscy112)\\t(90,180,\\fscx100\\fscy100)}WHAT'S{\\r}" in ass
    assert "{\\1c&H00303BFF&\\t(0,90,\\fscx112\\fscy112)\\t(90,180,\\fscx100\\fscy100)}WRONG?{\\r}" in ass

    cfg_single = VerticalSubtitleConfig(pop_style="single_word_pop", background="solid_white", base_color="#000000")
    ass_single = generate_vertical_ass_content(words, cfg_single, play_res_x=1080, play_res_y=1920)
    dialogues = [l for l in ass_single.splitlines() if l.startswith("Dialogue:")]
    assert len(dialogues) == 2
    assert "&H00FFFFFF&" in ass_single


def test_top_banner_png_and_vertical_filtergraph(tmp_path: Path):
    w, h, spec = get_vertical_dimensions("1440p60")
    assert (w, h, spec.fps, spec.bitrate) == (1440, 2560, 60, "28M")

    banner = generate_top_banner_png("peter & miles", w, tmp_path / "banner.png")
    assert banner.exists() and banner.stat().st_size > 200

    req = VerticalRenderRequest(
        url="https://youtu.be/abc",
        start_time="00:00:00",
        end_mode="duration",
        duration_value=4,
        vertical_style="blur_center_zoom",
        vertical_zoom=1.5,
        top_banner_enabled=True,
        top_banner_text="PETER & MILES",
        subtitles_enabled=True,
        quality_preset="1440p60",
    )
    cmd, _ = build_vertical_ffmpeg_command(
        source_video=Path("src.mp4"),
        has_audio=True,
        trim_start_rel=0.0,
        trim_end_rel=4.0,
        req=req,
        banner_png=banner,
        ass_path=Path("vsubs.ass"),
        output_path=Path("out.mp4"),
        encoder="libx264",
        resolved_tier="fast_studio",
    )
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "boxblur=" in fc
    assert "overlay=x=(W-w)/2:y=H*0.13" in fc
    assert fc.index("scale=1440:2560") < fc.index("ass='vsubs.ass'")


def test_real_vertical_ffmpeg_render_smoke(tmp_path: Path):
    src = tmp_path / "landscape.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=3",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            str(src),
        ],
        check=True,
        capture_output=True,
    )
    req = VerticalRenderRequest(
        url="https://youtu.be/abc",
        start_time="00:00:00",
        end_mode="duration",
        duration_value=2.5,
        vertical_style="blur_center_zoom",
        vertical_zoom=1.5,
        top_banner_enabled=True,
        top_banner_text="PETER & MILES",
        subtitles_enabled=True,
        subtitle_config=VerticalSubtitleConfig(
            highlight_color="#FF3B30",
            base_color="#FFFFFF",
            background="none",
            pop_style="word_highlight_pop",
            position="below_gameplay",
        ),
        quality_preset="1080p",
        enhancer_mode="fast_studio",
    )
    words = [WordTimestamp("what's", 0.2, 0.7), WordTimestamp("wrong?", 0.8, 1.8)]
    out_path = tmp_path / "vertical_short.mp4"
    res, enc, tier = prepare_and_render_vertical_sync(
        source_video=src,
        trim_start_rel=0.0,
        trim_end_rel=2.5,
        req=req,
        words=words,
        work_dir=tmp_path / "vwork",
        output_path=out_path,
    )
    assert res.exists()
    assert enc in ("h264_nvenc", "libx264")
    assert tier == "fast_studio"
    info = probe_media(res)
    assert info.width == 1080
    assert info.height == 1920
    assert info.has_audio is True


def test_render_vertical_validation_error():
    resp = client.post(
        "/api/render-vertical",
        json={
            "url": "https://youtu.be/abc",
            "start_time": "00:05:00",
            "end_mode": "timestamp",
            "end_time": "00:03:00",
        },
    )
    assert resp.status_code == 400
    assert "after start_time" in resp.json()["detail"]
