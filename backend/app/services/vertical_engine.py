from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Callable, Optional

from PIL import Image, ImageDraw, ImageFont

from ..models import (
    OutputQualityPreset,
    SubtitleWindow,
    VerticalRenderRequest,
    format_timestamp,
)
from .ass_generator import WordTimestamp, write_vertical_ass_file
from .enhancer import (
    QualityPresetSpec,
    build_enhancement_filter,
    get_preset_spec,
    resolve_effective_tier,
    run_deep_ai_piped_upscale_sync,
)
from .ffmpeg_engine import (
    TARGET_AUDIO_RATE,
    detect_video_encoder,
    probe_media,
    run_ffmpeg_with_progress_sync,
)


def get_vertical_dimensions(preset_id: OutputQualityPreset) -> tuple[int, int, QualityPresetSpec]:
    """Flip quality preset dimensions to true 9:16 portrait (1080x1920, 1440x2560, 2160x3840)."""
    spec = get_preset_spec(preset_id)
    # Swap width & height so 1920x1080 -> 1080x1920, 2560x1440 -> 1440x2560, 3840x2160 -> 2160x3840
    portrait_w = spec.height
    portrait_h = spec.width
    portrait_spec = QualityPresetSpec(
        id=spec.id,
        label=f"{portrait_w}x{portrait_h} ({spec.fps}fps)",
        width=portrait_w,
        height=portrait_h,
        fps=spec.fps,
        bitrate=spec.bitrate,
        maxrate=spec.maxrate,
        bufsize=spec.bufsize,
    )
    return portrait_w, portrait_h, portrait_spec


def _load_bold_font(font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/impact.ttf",
        "C:/Windows/Fonts/ariblk.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for fp in candidates:
        if Path(fp).is_file():
            try:
                return ImageFont.truetype(fp, font_size)
            except Exception:
                continue
    return ImageFont.load_default()


def generate_top_banner_png(
    text: str,
    canvas_width: int,
    output_path: Path,
) -> Path:
    """Create a crisp transparent PNG with a solid white rounded pill & bold black uppercase text."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    label = text.strip().upper()
    scale = canvas_width / 1080.0
    font_size = max(24, int(round(52 * scale)))
    pad_x = int(round(44 * scale))
    pad_y = int(round(20 * scale))
    radius = int(round(20 * scale))
    max_pill_w = int(round(canvas_width * 0.88))

    font = _load_bold_font(font_size)
    dummy = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    draw = ImageDraw.Draw(dummy)
    bbox = draw.textbbox((0, 0), label, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    # Shrink font if text is very long so it always fits inside 88% canvas width
    while text_w + pad_x * 2 > max_pill_w and font_size > 20:
        font_size = int(round(font_size * 0.9))
        font = _load_bold_font(font_size)
        bbox = draw.textbbox((0, 0), label, font=font)
        text_w = bbox[2] - bbox[0]
        text_h = bbox[3] - bbox[1]

    pill_w = text_w + pad_x * 2
    pill_h = text_h + pad_y * 2

    img = Image.new("RGBA", (pill_w, pill_h), (0, 0, 0, 0))
    p_draw = ImageDraw.Draw(img)
    p_draw.rounded_rectangle(
        [(0, 0), (pill_w - 1, pill_h - 1)],
        radius=radius,
        fill=(255, 255, 255, 255),
    )
    tx = (pill_w - text_w) // 2 - bbox[0]
    ty = (pill_h - text_h) // 2 - bbox[1]
    p_draw.text((tx, ty), label, font=font, fill=(10, 10, 12, 255))

    img.save(str(output_path), format="PNG")
    return output_path


def build_vertical_ffmpeg_command(
    source_video: Path,
    has_audio: bool,
    trim_start_rel: float,
    trim_end_rel: float,
    req: VerticalRenderRequest,
    banner_png: Optional[Path],
    ass_path: Optional[Path],
    output_path: Path,
    encoder: str,
    resolved_tier: str,
    use_relative_ass_name: bool = True,
) -> tuple[list[str], float]:
    """Build 9:16 FFmpeg filtergraph: trim -> vertical composite -> enhance -> banner -> .ass subtitles."""
    w, h, preset = get_vertical_dimensions(req.quality_preset)
    clip_dur = max(0.2, trim_end_rel - trim_start_rel)

    enh_filter, global_flags = build_enhancement_filter(preset=preset, tier=resolved_tier)  # type: ignore[arg-type]

    cmd: list[str] = ["ffmpeg", "-y", *global_flags, "-i", str(source_video)]
    banner_input_idx: Optional[int] = None
    if banner_png is not None and banner_png.exists():
        banner_input_idx = 1
        cmd.extend(["-loop", "1", "-t", f"{clip_dur:.3f}", "-i", str(banner_png)])

    filter_parts: list[str] = []

    # 1. Trim source to exact relative start/end
    filter_parts.append(
        f"[0:v]trim=start={trim_start_rel:.3f}:end={trim_end_rel:.3f},setpts=PTS-STARTPTS,setsar=1[v_trim]"
    )

    # 2. Vertical 9:16 composition at base portrait canvas (or target WxH)
    if req.vertical_style == "full_vertical_crop":
        # Center crop zoomed region & fill 9:16 frame cleanly
        zoom = max(1.0, min(2.0, req.vertical_zoom))
        filter_parts.append(
            f"[v_trim]crop=iw/{zoom:.3f}:ih:(iw-iw/{zoom:.3f})/2:0,"
            f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,format=yuv420p[v_comp]"
        )
    else:
        # blur_center_zoom: blurred darkened 9:16 background + zoomed center foreground overlay
        zoom = max(1.0, min(2.0, req.vertical_zoom))
        filter_parts.append(
            "[v_trim]split=2[v_bg_src][v_fg_src]"
        )
        filter_parts.append(
            f"[v_bg_src]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
            f"boxblur=luma_radius='min(h,w)/20':luma_power=2:chroma_radius='min(cw,ch)/20':chroma_power=1,"
            f"eq=brightness=-0.18,format=yuv420p[v_bg]"
        )
        filter_parts.append(
            f"[v_fg_src]crop=iw/{zoom:.3f}:ih:(iw-iw/{zoom:.3f})/2:0,"
            f"scale={w}:-2,format=yuv420p[v_fg]"
        )
        filter_parts.append(
            "[v_bg][v_fg]overlay=x=(W-w)/2:y=(H-h)/2,setsar=1[v_comp]"
        )

    cur_v = "[v_comp]"

    # 3. Quality scaling / enhancement tier BEFORE banner/subtitles
    if enh_filter:
        filter_parts.append(f"{cur_v}{enh_filter}[v_enh]")
        cur_v = "[v_enh]"

    # 4. Optional top header banner pill at y = H*0.13
    if banner_input_idx is not None:
        filter_parts.append(
            f"{cur_v}[{banner_input_idx}:v]overlay=x=(W-w)/2:y=H*0.13:shortest=1[v_banner]"
        )
        cur_v = "[v_banner]"

    # 5. Native resolution .ass pop-up subtitles (burned AFTER upscaling/compositing)
    if ass_path is not None:
        sub_target = ass_path.name if use_relative_ass_name else str(ass_path).replace("\\", "/").replace(":", "\\:")
        filter_parts.append(f"{cur_v}ass='{sub_target}'[v_sub]")
        cur_v = "[v_sub]"

    # 6. Audio trim + loudness normalization
    if has_audio:
        audio_filters = ""
        if req.audio_config.volume_boost_db:
            audio_filters += f",volume={req.audio_config.volume_boost_db}dB"
        if req.audio_config.normalize_loudnorm:
            audio_filters += f",loudnorm=I={req.audio_config.target_lufs}:TP=-1.5:LRA=11"
        filter_parts.append(
            f"[0:a]atrim=start={trim_start_rel:.3f}:end={trim_end_rel:.3f},asetpts=PTS-STARTPTS,"
            f"aformat=sample_fmts=fltp:sample_rates={TARGET_AUDIO_RATE}:channel_layouts=stereo"
            f"{audio_filters}[a_final]"
        )
    else:
        filter_parts.append(
            f"anullsrc=r={TARGET_AUDIO_RATE}:cl=stereo:d={clip_dur:.3f}[a_final]"
        )

    filter_complex = ";\n".join(filter_parts)
    cmd.extend(["-filter_complex", filter_complex, "-map", cur_v, "-map", "[a_final]"])

    if encoder == "h264_nvenc":
        cmd.extend(
            [
                "-c:v", "h264_nvenc",
                "-preset", "p4",
                "-rc", "vbr",
                "-b:v", preset.bitrate,
                "-maxrate", preset.maxrate,
                "-bufsize", preset.bufsize,
                "-pix_fmt", "yuv420p",
            ]
        )
    else:
        cmd.extend(
            [
                "-c:v", "libx264",
                "-preset", "medium",
                "-b:v", preset.bitrate,
                "-maxrate", preset.maxrate,
                "-bufsize", preset.bufsize,
                "-pix_fmt", "yuv420p",
            ]
        )

    cmd.extend(
        [
            "-c:a", "aac",
            "-b:a", "192k",
            "-ar", str(TARGET_AUDIO_RATE),
            "-movflags", "+faststart",
            str(output_path),
        ]
    )
    return cmd, clip_dur


def prepare_and_render_vertical_sync(
    source_video: Path,
    trim_start_rel: float,
    trim_end_rel: float,
    req: VerticalRenderRequest,
    words: list[WordTimestamp],
    work_dir: Path,
    output_path: Path,
    progress_callback: Optional[Callable[[float, str], None]] = None,
    log_callback: Optional[Callable[[str], None]] = None,
) -> tuple[Path, str, str]:
    """Synchronous vertical 9:16 render pipeline."""
    work_dir.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    w, h, preset = get_vertical_dimensions(req.quality_preset)
    effective_tier = resolve_effective_tier(req.enhancer_mode, log_callback=log_callback)
    source_info = probe_media(source_video)
    encoder = detect_video_encoder()

    banner_png: Optional[Path] = None
    if req.top_banner_enabled and req.top_banner_text.strip():
        banner_png = generate_top_banner_png(
            text=req.top_banner_text.strip(),
            canvas_width=w,
            output_path=work_dir / "top_banner.png",
        )

    ass_path: Optional[Path] = None
    if req.subtitles_enabled and words:
        # Shift word timestamps from downloaded clip relative time -> output clip [0, clip_dur]
        shifted_words = [
            WordTimestamp(
                word=wd.word,
                start=max(0.0, wd.start - trim_start_rel),
                end=max(0.05, wd.end - trim_start_rel),
            )
            for wd in words
            if wd.end > trim_start_rel and wd.start < trim_end_rel
        ]
        if shifted_words:
            ass_path = write_vertical_ass_file(
                output_path=work_dir / "vertical_subs.ass",
                words=shifted_words,
                config=req.subtitle_config,
                play_res_x=w,
                play_res_y=h,
            )

    if effective_tier == "deep_ai":
        base_1080 = work_dir / "v_base_1080.mp4"
        upscaled = work_dir / "v_deep_upscaled.mp4"
        base_req = req.model_copy(update={"quality_preset": "1080p", "top_banner_enabled": False})
        cmd_base, clip_dur = build_vertical_ffmpeg_command(
            source_video=source_video,
            has_audio=source_info.has_audio,
            trim_start_rel=trim_start_rel,
            trim_end_rel=trim_end_rel,
            req=base_req,
            banner_png=None,
            ass_path=None,
            output_path=base_1080,
            encoder=encoder,
            resolved_tier="fast_studio",
            use_relative_ass_name=False,
        )
        run_ffmpeg_with_progress_sync(cmd=cmd_base, expected_duration=clip_dur, cwd=work_dir)

        run_deep_ai_piped_upscale_sync(
            input_video=base_1080,
            output_video=upscaled,
            preset=preset,
            source_fps=source_info.fps,
            model_name=req.deep_ai_model,
            enable_rife=req.enable_rife_interpolation,
            encoder=encoder,
            progress_callback=progress_callback,
        )

        # Final pass: composite optional top banner + native .ass subtitles
        final_cmd = ["ffmpeg", "-y", "-i", str(upscaled)]
        filters: list[str] = []
        cur = "[0:v]"
        if banner_png is not None:
            final_cmd.extend(["-loop", "1", "-t", f"{clip_dur:.3f}", "-i", str(banner_png)])
            filters.append(f"{cur}[1:v]overlay=x=(W-w)/2:y=H*0.13:shortest=1[vb]")
            cur = "[vb]"
        if ass_path is not None:
            filters.append(f"{cur}ass='{ass_path.name}'[vs]")
            cur = "[vs]"
        if filters:
            final_cmd.extend(["-filter_complex", ";".join(filters), "-map", cur, "-map", "0:a?"])
        final_cmd.extend(
            [
                "-c:v", encoder,
                "-b:v", preset.bitrate,
                "-maxrate", preset.maxrate,
                "-bufsize", preset.bufsize,
                "-pix_fmt", "yuv420p",
                "-c:a", "copy",
                "-movflags", "+faststart",
                str(output_path),
            ]
        )
        run_ffmpeg_with_progress_sync(
            cmd=final_cmd,
            expected_duration=clip_dur,
            cwd=work_dir,
            progress_callback=progress_callback,
        )
        return output_path, encoder, effective_tier

    cmd, clip_dur = build_vertical_ffmpeg_command(
        source_video=source_video,
        has_audio=source_info.has_audio,
        trim_start_rel=trim_start_rel,
        trim_end_rel=trim_end_rel,
        req=req,
        banner_png=banner_png,
        ass_path=ass_path,
        output_path=output_path,
        encoder=encoder,
        resolved_tier=effective_tier,
        use_relative_ass_name=True,
    )
    run_ffmpeg_with_progress_sync(
        cmd=cmd,
        expected_duration=clip_dur,
        cwd=work_dir,
        progress_callback=progress_callback,
    )
    return output_path, encoder, effective_tier


async def render_vertical_video(
    source_video: Path,
    trim_start_rel: float,
    trim_end_rel: float,
    req: VerticalRenderRequest,
    words: list[WordTimestamp],
    work_dir: Path,
    output_path: Path,
    progress_callback: Optional[Callable[[float, str], None]] = None,
    log_callback: Optional[Callable[[str], None]] = None,
) -> tuple[Path, str, str]:
    return await asyncio.to_thread(
        prepare_and_render_vertical_sync,
        source_video,
        trim_start_rel,
        trim_end_rel,
        req,
        words,
        work_dir,
        output_path,
        progress_callback,
        log_callback,
    )
