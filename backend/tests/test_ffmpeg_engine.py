from pathlib import Path
import subprocess

from app.models import (
    AudioConfig,
    CutSegment,
    EditPlan,
    FadeConfig,
    MediaAsset,
    MemeInsertion,
    OverlayAction,
    SpeedSegment,
    SubtitleWindow,
    TrimRange,
    ZoomEffect,
)
from app.services.ass_generator import WordTimestamp
from app.services.ffmpeg_engine import (
    MediaInfo,
    build_atempo_chain,
    build_ffmpeg_command,
    build_timeline_pieces,
    detect_video_encoder,
    prepare_and_render_sync,
    probe_media,
    remap_word_timestamps_to_output,
)


def test_build_atempo_chain():
    assert build_atempo_chain(1.0) == "anull"
    assert build_atempo_chain(1.5) == "atempo=1.5000"
    assert build_atempo_chain(3.0) == "atempo=2.0,atempo=1.5000"
    assert build_atempo_chain(0.25) == "atempo=0.5,atempo=0.5000"


def test_timeline_pieces_and_word_remapping():
    plan = EditPlan(
        trim_range=TrimRange(start="00:00:00", end="00:00:20"),
        cut_segments=[CutSegment(start="00:00:05", end="00:00:08")],
        meme_insertions=[MemeInsertion(timestamp="00:00:12", asset_tag="@meme1")],
        speed_segments=[SpeedSegment(start="00:00:12", end="00:00:16", speed=2.0)],
        zoom_effects=[ZoomEffect(start="00:00:16", end="00:00:19", zoom_factor=1.25)],
    )
    asset = MediaAsset(
        id="a1",
        tag="@meme1",
        filename="meme1.mp4",
        original_name="meme1.mp4",
        media_type="video",
        file_path="/tmp/meme1.mp4",
        url="/api/media/files/meme1.mp4",
        size_bytes=1024,
        duration=2.0,
        has_audio=False,
    )
    asset_map = {"meme1": asset}
    asset_infos = {"meme1": MediaInfo(duration=2.0, width=640, height=480, has_video=True, has_audio=False)}

    pieces, total_dur = build_timeline_pieces(plan, asset_map, asset_infos)
    # 0-5 (5s) + 8-12 (4s) + meme (2s) + 12-16 @2x (2s) + 16-20 (4s) = 17s
    assert abs(total_dur - 17.0) < 0.05
    assert len(pieces) == 5

    win = SubtitleWindow(start="00:00:12", end="00:00:16", style="gaming_pop")
    mapped = remap_word_timestamps_to_output(
        pieces,
        [(win, [WordTimestamp("fast", 12.0, 14.0), WordTimestamp("cut_drop", 6.0, 7.0)])],
    )
    assert len(mapped) == 1
    assert len(mapped[0][1]) == 1
    # 0-5 (5) + 8-12 (4) + meme (2) = 11.0s output start; 2.0s @ 2x -> 1.0s duration
    assert abs(mapped[0][1][0].start - 11.0) < 0.05
    assert abs(mapped[0][1][0].end - 12.0) < 0.05


def test_build_ffmpeg_command_includes_silent_audio_and_chromakey():
    plan = EditPlan(
        trim_range=TrimRange(start="00:00:00", end="00:00:10"),
        meme_insertions=[MemeInsertion(timestamp="00:00:04", asset_tag="@meme1")],
        overlays=[OverlayAction(start="00:00:06", duration=2.0, asset_tag="@green", position="bottom-right", chromakey=True)],
        audio_config=AudioConfig(normalize_loudnorm=True, volume_boost_db=1.5),
        fade_config=FadeConfig(fade_in_duration=0.3, fade_out_duration=0.3),
    )
    meme = MediaAsset(
        id="m1", tag="@meme1", filename="m1.mp4", original_name="m1.mp4",
        media_type="video", file_path="/tmp/m1.mp4", url="/api/media/files/m1.mp4",
        size_bytes=100, duration=1.5, has_audio=False,
    )
    green = MediaAsset(
        id="g1", tag="@green", filename="g1.mp4", original_name="g1.mp4",
        media_type="video", file_path="/tmp/g1.mp4", url="/api/media/files/g1.mp4",
        size_bytes=100, duration=2.0, has_audio=True,
    )
    asset_map = {"meme1": meme, "green": green}
    asset_infos = {
        "meme1": MediaInfo(duration=1.5, width=720, height=720, has_video=True, has_audio=False),
        "green": MediaInfo(duration=2.0, width=640, height=360, has_video=True, has_audio=True),
    }
    pieces, total_dur = build_timeline_pieces(plan, asset_map, asset_infos)
    cmd, _ = build_ffmpeg_command(
        source_video=Path("/tmp/src.mp4"),
        source_info=MediaInfo(duration=10.0, width=1920, height=1080, has_video=True, has_audio=True),
        relative_plan=plan,
        pieces=pieces,
        total_duration=total_dur,
        asset_map=asset_map,
        asset_infos=asset_infos,
        ass_path=Path("/tmp/subs.ass"),
        output_path=Path("/tmp/out.mp4"),
        encoder="libx264",
        use_relative_ass_name=True,
    )
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "anullsrc=r=48000:cl=stereo" in fc
    assert "chromakey=0x00FF00" in fc
    assert "ass='subs.ass'" in fc
    assert "loudnorm=" in fc
    assert "scale=1920:1080" in fc


def test_real_ffmpeg_render_smoke(tmp_path: Path):
    """Synthesize tiny test clips via FFmpeg lavfi and run full render pipeline."""
    src = tmp_path / "src.mp4"
    meme_silent = tmp_path / "meme_silent.mp4"
    overlay_png = tmp_path / "badge.png"

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=30:duration=6",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=6",
            "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
            str(src),
        ],
        check=True,
        capture_output=True,
    )
    # Silent meme (no audio stream) with vertical-ish aspect ratio to verify 1920x1080 normalization
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "color=c=blue:s=480x640:rate=30:duration=1.2",
            "-c:v", "libx264", "-preset", "ultrafast",
            str(meme_silent),
        ],
        check=True,
        capture_output=True,
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "color=c=0x00FF00:s=200x200:d=0.1",
            "-frames:v", "1",
            str(overlay_png),
        ],
        check=True,
        capture_output=True,
    )

    plan = EditPlan(
        trim_range=TrimRange(start="00:00:00", end="00:00:05"),
        cut_segments=[CutSegment(start="00:00:02", end="00:00:03")],
        subtitle_windows=[SubtitleWindow(start="00:00:00.5", end="00:00:01.8", style="gaming_pop")],
        meme_insertions=[MemeInsertion(timestamp="00:00:03.5", asset_tag="@meme1")],
        overlays=[OverlayAction(start="00:00:00.5", duration=1.0, asset_tag="@badge", position="top-right", chromakey=True)],
        zoom_effects=[ZoomEffect(start="00:00:03.5", end="00:00:04.8", zoom_factor=1.2)],
        fade_config=FadeConfig(fade_in_duration=0.2, fade_out_duration=0.2),
        audio_config=AudioConfig(normalize_loudnorm=True),
    )

    asset_map = {
        "meme1": MediaAsset(
            id="m1", tag="@meme1", filename="meme_silent.mp4", original_name="meme_silent.mp4",
            media_type="video", file_path=str(meme_silent), url="/api/media/files/meme_silent.mp4",
            size_bytes=meme_silent.stat().st_size, duration=1.2, has_audio=False,
        ),
        "badge": MediaAsset(
            id="b1", tag="@badge", filename="badge.png", original_name="badge.png",
            media_type="image", file_path=str(overlay_png), url="/api/media/files/badge.png",
            size_bytes=overlay_png.stat().st_size, duration=3.0, has_audio=False,
        ),
    }

    words = [(
        plan.subtitle_windows[0],
        [WordTimestamp("StreamCut", 0.6, 1.0), WordTimestamp("Live!", 1.05, 1.6)],
    )]

    out_path = tmp_path / "rendered.mp4"
    result_path, encoder, enhancer_used = prepare_and_render_sync(
        source_video=src,
        relative_plan=plan,
        asset_map=asset_map,
        word_segments=words,
        work_dir=tmp_path / "work",
        output_path=out_path,
    )

    assert result_path.exists()
    assert encoder in ("h264_nvenc", "libx264")
    assert enhancer_used == "fast_studio"
    assert detect_video_encoder() in ("h264_nvenc", "libx264")

    out_info = probe_media(result_path)
    assert out_info.width == 1920
    assert out_info.height == 1080
    assert out_info.has_video is True
    assert out_info.has_audio is True
    assert out_info.duration > 4.0
