import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.models import EditPlan, ExportConfig, SubtitleWindow, TrimRange
from app.services.ass_generator import WordTimestamp, generate_ass_content
from app.services.enhancer import (
    QUALITY_PRESETS,
    build_enhancement_filter,
    detect_vulkan_libplacebo,
    get_preset_spec,
    resolve_effective_tier,
)
from app.services.ffmpeg_engine import (
    MediaInfo,
    build_ffmpeg_command,
    build_timeline_pieces,
    prepare_and_render_sync,
    probe_media,
)
from app.services.youtube import build_ytdlp_download_command


client = TestClient(app)


def test_quality_presets_and_bitrates():
    assert QUALITY_PRESETS["1080p"].bitrate == "10M"
    assert QUALITY_PRESETS["1080p60"].bitrate == "15M"
    assert QUALITY_PRESETS["1440p"].bitrate == "20M"
    assert QUALITY_PRESETS["1440p60"].bitrate == "28M"
    assert QUALITY_PRESETS["4k"].bitrate == "40M"
    assert QUALITY_PRESETS["4k60"].bitrate == "50M"
    assert QUALITY_PRESETS["4k"].width == 3840 and QUALITY_PRESETS["4k"].height == 2160


def test_ytdlp_smart_60fps_selection():
    cmd_30 = build_ytdlp_download_command("https://youtu.be/abc", 10.0, 20.0, Path("out.mp4"), prefer_60fps=False)
    cmd_60 = build_ytdlp_download_command("https://youtu.be/abc", 10.0, 20.0, Path("out.mp4"), prefer_60fps=True)
    assert "-S" not in cmd_30
    assert "-S" in cmd_60
    idx = cmd_60.index("-S")
    assert cmd_60[idx + 1] == "res:1080,fps:60,vext:mp4,aext:m4a"


def test_enhancement_filters_and_render_order():
    flt_4k, g_4k = build_enhancement_filter(get_preset_spec("4k"), "fast_studio")
    assert "flags=spline" in flt_4k
    assert "unsharp=5:5:0.6:5:5:0.0" in flt_4k
    assert g_4k == []

    flt_1440, _ = build_enhancement_filter(get_preset_spec("1440p"), "fast_studio")
    assert "flags=lanczos" in flt_1440
    assert "unsharp=5:5:0.6:5:5:0.0" in flt_1440

    # Verify upscaling filter runs BEFORE .ass subtitle burn-in and target bitrate is applied
    plan = EditPlan(trim_range=TrimRange(start="00:00:00", end="00:00:05"))
    pieces, dur = build_timeline_pieces(plan, {}, {})
    cfg = ExportConfig(quality_preset="4k60", enhancer_tier="fast_studio")
    cmd, _ = build_ffmpeg_command(
        source_video=Path("src.mp4"),
        source_info=MediaInfo(duration=5.0, width=1920, height=1080, has_video=True, has_audio=True),
        relative_plan=plan,
        pieces=pieces,
        total_duration=dur,
        asset_map={},
        asset_infos={},
        ass_path=Path("subs.ass"),
        output_path=Path("out.mp4"),
        encoder="h264_nvenc",
        use_relative_ass_name=True,
        export_config=cfg,
        resolved_tier="fast_studio",
    )
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert fc.index("unsharp=5:5:0.6:5:5:0.0") < fc.index("ass='subs.ass'")
    assert cmd[cmd.index("-b:v") + 1] == "50M"
    assert cmd[cmd.index("-pix_fmt") + 1] == "yuv420p"
    assert "-movflags" in cmd and "+faststart" in cmd


def test_ass_scales_natively_for_4k():
    win = SubtitleWindow(start="00:00:00", end="00:00:02", style="gaming_pop", font_size=64)
    ass_4k = generate_ass_content([(win, [WordTimestamp("Crisp", 0.2, 0.8)])], play_res_x=3840, play_res_y=2160)
    assert "PlayResX: 3840" in ass_4k
    assert "PlayResY: 2160" in ass_4k
    assert "\\fs128" in ass_4k


def test_neural_shader_or_fast_studio_1440p_real_render(tmp_path: Path):
    src = tmp_path / "src_720p.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=2",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=2",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            str(src),
        ],
        check=True,
        capture_output=True,
    )
    plan = EditPlan(
        trim_range=TrimRange(start="00:00:00", end="00:00:02"),
        subtitle_windows=[SubtitleWindow(start="00:00:00", end="00:00:02", style="neon_glow")],
    )
    words = [(plan.subtitle_windows[0], [WordTimestamp("HD", 0.2, 1.5)])]
    out_path = tmp_path / "out_1440p.mp4"

    tier_req = "neural_shader" if detect_vulkan_libplacebo() else "fast_studio"
    res_path, _, enh_used = prepare_and_render_sync(
        source_video=src,
        relative_plan=plan,
        asset_map={},
        word_segments=words,
        work_dir=tmp_path / "work",
        output_path=out_path,
        export_config=ExportConfig(quality_preset="1440p", enhancer_tier=tier_req),
    )
    assert res_path.exists()
    assert enh_used in ("neural_shader", "fast_studio")
    info = probe_media(res_path)
    assert info.width == 2560
    assert info.height == 1440


def test_enhancer_health_api():
    resp = client.get("/api/enhancer/health")
    assert resp.status_code == 200
    data = resp.json()
    assert "vulkan_libplacebo" in data
    assert "realesrgan_ncnn_vulkan" in data
    assert "rife_ncnn_vulkan" in data

    h = client.get("/api/health").json()
    assert len(h["quality_presets"]) == 6
    assert resolve_effective_tier("fast_studio") == "fast_studio"
