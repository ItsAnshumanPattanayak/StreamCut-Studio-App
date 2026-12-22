from __future__ import annotations

import asyncio
import json
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional

from ..config import settings
from ..models import (
    EditPlan,
    EnhancerTier,
    ExportConfig,
    MediaAsset,
    OverlayAction,
    OverlayPosition,
    SubtitleWindow,
    ZoomEffect,
)
from .ass_generator import WordTimestamp, write_ass_file
from .enhancer import (
    QUALITY_PRESETS,
    QualityPresetSpec,
    build_enhancement_filter,
    get_preset_spec,
    resolve_effective_tier,
    run_deep_ai_piped_upscale_sync,
)
from .processes import windows_subprocess_kwargs


TARGET_WIDTH = 1920
TARGET_HEIGHT = 1080
TARGET_FPS = 30
TARGET_AUDIO_RATE = 48000

_ENCODER_CACHE: Optional[str] = None
_OUT_TIME_US_RE = re.compile(r"^out_time_us=(\d+)$")


@dataclass
class MediaInfo:
    duration: float
    width: int = 0
    height: int = 0
    fps: float = 30.0
    has_video: bool = False
    has_audio: bool = False


@dataclass
class SourceSlicePiece:
    """Contiguous source interval with constant speed, mapped to output time."""

    src_start: float
    src_end: float
    speed: float = 1.0
    out_start: float = 0.0
    out_end: float = 0.0
    zooms: list[ZoomEffect] = field(default_factory=list)


@dataclass
class MemeInsertPiece:
    """Normalized meme clip inserted at a split point."""

    asset: MediaAsset
    media_info: MediaInfo
    duration: float
    out_start: float = 0.0
    out_end: float = 0.0
    transition: str = "none"
    transition_duration: float = 0.4


TimelinePiece = SourceSlicePiece | MemeInsertPiece


def detect_video_encoder(prefer_nvenc: Optional[bool] = None, force_refresh: bool = False) -> str:
    """Auto-detect working h264_nvenc encoder with automatic libx264 fallback."""
    global _ENCODER_CACHE
    if _ENCODER_CACHE is not None and not force_refresh and prefer_nvenc is None:
        return _ENCODER_CACHE

    use_nvenc = settings.prefer_nvenc if prefer_nvenc is None else prefer_nvenc
    chosen = "libx264"

    if use_nvenc:
        try:
            enc_list = subprocess.run(
                ["ffmpeg", "-hide_banner", "-encoders"],
                capture_output=True,
                text=True,
                timeout=10,
                **windows_subprocess_kwargs(),
            )
            if enc_list.returncode == 0 and "h264_nvenc" in enc_list.stdout:
                probe_enc = subprocess.run(
                    [
                        "ffmpeg",
                        "-y",
                        "-f",
                        "lavfi",
                        "-i",
                        "color=c=black:s=256x256:d=0.2",
                        "-c:v",
                        "h264_nvenc",
                        "-f",
                        "null",
                        "-",
                    ],
                    capture_output=True,
                    text=True,
                    timeout=15,
                    **windows_subprocess_kwargs(),
                )
                if probe_enc.returncode == 0:
                    chosen = "h264_nvenc"
        except Exception:
            chosen = "libx264"

    if prefer_nvenc is None:
        _ENCODER_CACHE = chosen
    return chosen


def probe_media(path: Path) -> MediaInfo:
    """Inspect video/audio streams and duration via ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30, **windows_subprocess_kwargs())
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path.name}: {proc.stderr.strip()}")

    data = json.loads(proc.stdout or "{}")
    fmt = data.get("format", {})
    streams = data.get("streams", [])

    duration = float(fmt.get("duration") or 0.0)
    width = 0
    height = 0
    fps = 30.0
    has_video = False
    has_audio = False

    for st in streams:
        codec_type = st.get("codec_type")
        if codec_type == "video" and not has_video:
            # Ignore attached cover art unless it's the only video stream
            disp = st.get("disposition", {})
            if disp.get("attached_pic"):
                continue
            has_video = True
            width = int(st.get("width") or 0)
            height = int(st.get("height") or 0)
            rate_str = st.get("r_frame_rate") or st.get("avg_frame_rate") or "30/1"
            if "/" in rate_str:
                num, den = rate_str.split("/", 1)
                if float(den) > 0:
                    fps = float(num) / float(den)
            else:
                fps = float(rate_str)
            if duration <= 0 and st.get("duration"):
                duration = float(st["duration"])
        elif codec_type == "audio":
            has_audio = True
            if duration <= 0 and st.get("duration"):
                duration = float(st["duration"])

    # For static images ffprobe reports duration ~0 or 0.04; normalize images to 0 if needed
    return MediaInfo(
        duration=max(0.0, duration),
        width=width,
        height=height,
        fps=max(1.0, min(120.0, fps)),
        has_video=has_video,
        has_audio=has_audio,
    )


def build_atempo_chain(speed: float) -> str:
    """Build chained FFmpeg atempo filters for arbitrary speed in [0.25, 4.0]."""
    if abs(speed - 1.0) < 1e-4:
        return "anull"
    filters: list[str] = []
    remaining = float(speed)
    while remaining > 2.0 + 1e-6:
        filters.append("atempo=2.0")
        remaining /= 2.0
    while remaining < 0.5 - 1e-6:
        filters.append("atempo=0.5")
        remaining /= 0.5
    filters.append(f"atempo={remaining:.4f}")
    return ",".join(filters)


def _subtract_cuts(
    start: float,
    end: float,
    cuts: list[tuple[float, float]],
) -> list[tuple[float, float]]:
    intervals = [(start, end)]
    for c_start, c_end in sorted(cuts):
        next_intervals: list[tuple[float, float]] = []
        for s, e in intervals:
            if c_end <= s or c_start >= e:
                next_intervals.append((s, e))
            else:
                if c_start > s + 0.02:
                    next_intervals.append((s, c_start))
                if c_end < e - 0.02:
                    next_intervals.append((c_end, e))
        intervals = next_intervals
    return [(s, e) for s, e in intervals if (e - s) > 0.04]


def build_timeline_pieces(
    relative_plan: EditPlan,
    asset_map: dict[str, MediaAsset],
    asset_infos: dict[str, MediaInfo],
) -> tuple[list[TimelinePiece], float]:
    """Decompose an EditPlan (already mapped to relative clip coordinates) into ordered timeline pieces."""
    trim_start = relative_plan.trim_range.start_seconds
    trim_end = relative_plan.trim_range.end_seconds

    cuts = [(c.start_seconds, c.end_seconds) for c in relative_plan.cut_segments]
    kept = _subtract_cuts(trim_start, trim_end, cuts)
    if not kept:
        raise ValueError("All video content was removed by cut_segments.")

    # Sort meme insertions by timestamp
    insertions_by_ts = sorted(relative_plan.meme_insertions, key=lambda m: m.timestamp_seconds)

    # Split kept intervals at meme insertion split points
    split_blocks: list[tuple[str, object]] = []
    used_insertions: set[int] = set()

    for iv_start, iv_end in kept:
        cursor = iv_start
        for idx, ins in enumerate(insertions_by_ts):
            if idx in used_insertions:
                continue
            ts = ins.timestamp_seconds
            if iv_start <= ts <= iv_end:
                if ts > cursor + 0.04:
                    split_blocks.append(("src", (cursor, ts)))
                split_blocks.append(("meme", ins))
                used_insertions.add(idx)
                cursor = ts
        if iv_end > cursor + 0.04:
            split_blocks.append(("src", (cursor, iv_end)))

    # Append any insertion that fell outside kept intervals if inside trim range (safety)
    for idx, ins in enumerate(insertions_by_ts):
        if idx not in used_insertions:
            split_blocks.append(("meme", ins))

    # Sub-split source blocks by speed_segments so each SourceSlicePiece has uniform speed
    pieces: list[TimelinePiece] = []
    out_cursor = 0.0
    sorted_speeds = sorted(relative_plan.speed_segments, key=lambda s: s.start_seconds)

    for kind, payload in split_blocks:
        if kind == "meme":
            ins = payload  # type: ignore[assignment]
            tag_key = ins.asset_tag.lstrip("@").lower()
            if tag_key not in asset_map:
                raise KeyError(f"Asset {ins.asset_tag} not found in uploaded media tray.")
            asset = asset_map[tag_key]
            info = asset_infos[tag_key]
            dur = info.duration if (asset.media_type != "image" and info.duration > 0.1) else 3.0
            piece = MemeInsertPiece(
                asset=asset,
                media_info=info,
                duration=dur,
                out_start=out_cursor,
                out_end=out_cursor + dur,
                transition=ins.transition,
                transition_duration=ins.transition_duration,
            )
            pieces.append(piece)
            out_cursor += dur
            continue

        s_start, s_end = payload  # type: ignore[misc]
        # Find split points from speed segments overlapping [s_start, s_end]
        boundaries = {s_start, s_end}
        for sp in sorted_speeds:
            if sp.end_seconds > s_start and sp.start_seconds < s_end:
                boundaries.add(max(s_start, sp.start_seconds))
                boundaries.add(min(s_end, sp.end_seconds))
        ordered_b = sorted(boundaries)

        for i in range(len(ordered_b) - 1):
            sub_s, sub_e = ordered_b[i], ordered_b[i + 1]
            if sub_e - sub_s <= 0.04:
                continue
            mid = (sub_s + sub_e) / 2.0
            speed = 1.0
            for sp in sorted_speeds:
                if sp.start_seconds <= mid <= sp.end_seconds:
                    speed = sp.speed
                    break
            overlapping_zooms = [
                z
                for z in relative_plan.zoom_effects
                if z.end_seconds > sub_s and z.start_seconds < sub_e
            ]
            out_dur = (sub_e - sub_s) / speed
            pieces.append(
                SourceSlicePiece(
                    src_start=sub_s,
                    src_end=sub_e,
                    speed=speed,
                    out_start=out_cursor,
                    out_end=out_cursor + out_dur,
                    zooms=overlapping_zooms,
                )
            )
            out_cursor += out_dur

    return pieces, out_cursor


def map_source_time_to_output(
    pieces: list[TimelinePiece],
    src_time: float,
    prefer_right: bool = True,
) -> Optional[float]:
    """Map a relative source clip timestamp onto the composed final output timeline."""
    matches: list[SourceSlicePiece] = []
    for p in pieces:
        if isinstance(p, SourceSlicePiece):
            if p.src_start - 1e-4 <= src_time <= p.src_end + 1e-4:
                matches.append(p)
    if not matches:
        return None
    chosen = matches[-1] if prefer_right else matches[0]
    clamped = max(chosen.src_start, min(chosen.src_end, src_time))
    return chosen.out_start + (clamped - chosen.src_start) / chosen.speed


def remap_word_timestamps_to_output(
    pieces: list[TimelinePiece],
    word_segments: list[tuple[SubtitleWindow, list[WordTimestamp]]],
) -> list[tuple[SubtitleWindow, list[WordTimestamp]]]:
    """Project transcribed word timestamps from relative source timeline onto the edited timeline."""
    mapped: list[tuple[SubtitleWindow, list[WordTimestamp]]] = []
    for win, words in word_segments:
        out_words: list[WordTimestamp] = []
        for w in words:
            # Find the SourceSlicePiece with largest overlap with [w.start, w.end]
            best_piece: Optional[SourceSlicePiece] = None
            best_overlap = 0.0
            for p in pieces:
                if isinstance(p, SourceSlicePiece):
                    overlap = min(w.end, p.src_end) - max(w.start, p.src_start)
                    if overlap > best_overlap:
                        best_overlap = overlap
                        best_piece = p

            if best_piece is not None:
                s_clamped = max(best_piece.src_start, min(best_piece.src_end, w.start))
                e_clamped = max(best_piece.src_start, min(best_piece.src_end, w.end))
                mapped_s = best_piece.out_start + (s_clamped - best_piece.src_start) / best_piece.speed
                mapped_e = best_piece.out_start + (e_clamped - best_piece.src_start) / best_piece.speed
            else:
                mapped_s = map_source_time_to_output(pieces, w.start, prefer_right=True)
                mapped_e = map_source_time_to_output(pieces, w.end, prefer_right=False)
                if mapped_s is None and mapped_e is None:
                    continue
                if mapped_s is None:
                    mapped_s = max(0.0, (mapped_e or 0.0) - 0.15)
                if mapped_e is None:
                    mapped_e = mapped_s + 0.15

            if mapped_e <= mapped_s:
                mapped_e = mapped_s + 0.08
            out_words.append(WordTimestamp(word=w.word, start=mapped_s, end=mapped_e))
        if out_words:
            mapped.append((win, out_words))
    return mapped


def _zoom_expression_for_piece(piece: SourceSlicePiece) -> Optional[str]:
    if not piece.zooms:
        return None
    # Build additive zoom terms in piece-local output time `t`
    terms: list[str] = []
    for z in piece.zooms:
        local_s = max(0.0, (max(piece.src_start, z.start_seconds) - piece.src_start) / piece.speed)
        local_e = max(local_s + 0.05, (min(piece.src_end, z.end_seconds) - piece.src_start) / piece.speed)
        delta = z.zoom_factor - 1.0
        if z.ease_in:
            ramp = min(0.35, (local_e - local_s) * 0.35)
            terms.append(
                f"if(between(t,{local_s:.3f},{local_e:.3f}),"
                f"{delta:.4f}*min(1,(t-{local_s:.3f})/{ramp:.3f})*min(1,({local_e:.3f}-t)/{ramp:.3f}),0)"
            )
        else:
            terms.append(f"if(between(t,{local_s:.3f},{local_e:.3f}),{delta:.4f},0)")
    z_sum = "+".join(terms)
    cx = piece.zooms[0].center_x
    cy = piece.zooms[0].center_y
    return (
        f"scale=w='trunc({TARGET_WIDTH}*(1+({z_sum}))/2)*2':"
        f"h='trunc({TARGET_HEIGHT}*(1+({z_sum}))/2)*2':eval=frame,"
        f"crop={TARGET_WIDTH}:{TARGET_HEIGHT}:'(iw-{TARGET_WIDTH})*{cx:.3f}':'(ih-{TARGET_HEIGHT})*{cy:.3f}'"
    )


def _overlay_xy(position: OverlayPosition) -> tuple[str, str]:
    margin = 36
    if position == "top-left":
        return str(margin), str(margin)
    if position == "top-right":
        return f"W-w-{margin}", str(margin)
    if position == "center":
        return "(W-w)/2", "(H-h)/2"
    return f"W-w-{margin}", f"H-h-{margin}"


def build_ffmpeg_command(
    source_video: Path,
    source_info: MediaInfo,
    relative_plan: EditPlan,
    pieces: list[TimelinePiece],
    total_duration: float,
    asset_map: dict[str, MediaAsset],
    asset_infos: dict[str, MediaInfo],
    ass_path: Optional[Path],
    output_path: Path,
    encoder: str,
    use_relative_ass_name: bool = False,
    export_config: Optional[ExportConfig] = None,
    resolved_tier: Optional[EnhancerTier] = None,
) -> tuple[list[str], float]:
    """Construct complete FFmpeg command + filter_complex for rendering enhanced 16:9 MP4.

    Render order:
      1. Base timeline cuts, meme splits, zooms, speed, and overlays
      2. Quality scaling & AI/shader enhancement (1080p/1440p/4K)
      3. Native-resolution .ass pop-up subtitle burn-in
      4. Fades, audio loudnorm, and target preset bitrate encoding
    """
    cfg = export_config or ExportConfig()
    preset: QualityPresetSpec = get_preset_spec(cfg.quality_preset)
    tier: EnhancerTier = resolved_tier or cfg.enhancer_tier

    enh_filter, global_flags = build_enhancement_filter(preset=preset, tier=tier)

    cmd: list[str] = ["ffmpeg", "-y", *global_flags, "-i", str(source_video)]
    input_idx = 1
    filter_parts: list[str] = []

    # 1. Build video & audio chains for every TimelinePiece
    concat_inputs: list[str] = []
    meme_input_indices: dict[int, int] = {}

    for p_idx, piece in enumerate(pieces):
        if isinstance(piece, SourceSlicePiece):
            v_lbl = f"[pv{p_idx}]"
            a_lbl = f"[pa{p_idx}]"
            v_chain = [
                f"trim=start={piece.src_start:.3f}:end={piece.src_end:.3f}",
                "setpts=PTS-STARTPTS",
                f"scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=decrease",
                f"pad={TARGET_WIDTH}:{TARGET_HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=black",
                "setsar=1",
                f"fps={TARGET_FPS}",
                "format=yuv420p",
            ]
            if abs(piece.speed - 1.0) >= 1e-4:
                v_chain.append(f"setpts=PTS/{piece.speed:.4f}")
            zoom_expr = _zoom_expression_for_piece(piece)
            if zoom_expr:
                v_chain.append(zoom_expr)
                v_chain.append("setsar=1")
            filter_parts.append(f"[0:v]{','.join(v_chain)}{v_lbl}")

            if source_info.has_audio:
                a_chain = [
                    f"atrim=start={piece.src_start:.3f}:end={piece.src_end:.3f}",
                    "asetpts=PTS-STARTPTS",
                    f"aformat=sample_fmts=fltp:sample_rates={TARGET_AUDIO_RATE}:channel_layouts=stereo",
                ]
                if abs(piece.speed - 1.0) >= 1e-4:
                    a_chain.append(build_atempo_chain(piece.speed))
                filter_parts.append(f"[0:a]{','.join(a_chain)}{a_lbl}")
            else:
                dur = max(0.05, piece.out_end - piece.out_start)
                filter_parts.append(
                    f"anullsrc=r={TARGET_AUDIO_RATE}:cl=stereo:d={dur:.3f}{a_lbl}"
                )
            concat_inputs.append(f"{v_lbl}{a_lbl}")

        else:
            # MemeInsertPiece
            meme_idx = input_idx
            meme_input_indices[p_idx] = meme_idx
            if piece.asset.media_type == "image":
                cmd.extend(["-loop", "1", "-t", f"{piece.duration:.3f}", "-i", str(piece.asset.file_path)])
            else:
                cmd.extend(["-i", str(piece.asset.file_path)])
            input_idx += 1

            v_lbl = f"[mv{p_idx}]"
            a_lbl = f"[ma{p_idx}]"
            if piece.asset.media_type == "audio":
                # Pure audio insertion: generate black/branded slate of audio duration
                filter_parts.append(
                    f"color=c=black:s={TARGET_WIDTH}x{TARGET_HEIGHT}:r={TARGET_FPS}:d={piece.duration:.3f},format=yuv420p{v_lbl}"
                )
            else:
                v_chain = [
                    f"scale={TARGET_WIDTH}:{TARGET_HEIGHT}:force_original_aspect_ratio=decrease",
                    f"pad={TARGET_WIDTH}:{TARGET_HEIGHT}:(ow-iw)/2:(oh-ih)/2:color=black",
                    "setsar=1",
                    f"fps={TARGET_FPS}",
                    "format=yuv420p",
                    "setpts=PTS-STARTPTS",
                ]
                filter_parts.append(f"[{meme_idx}:v]{','.join(v_chain)}{v_lbl}")

            if piece.media_info.has_audio:
                filter_parts.append(
                    f"[{meme_idx}:a]asetpts=PTS-STARTPTS,"
                    f"aformat=sample_fmts=fltp:sample_rates={TARGET_AUDIO_RATE}:channel_layouts=stereo{a_lbl}"
                )
            else:
                filter_parts.append(
                    f"anullsrc=r={TARGET_AUDIO_RATE}:cl=stereo:d={piece.duration:.3f}{a_lbl}"
                )
            concat_inputs.append(f"{v_lbl}{a_lbl}")

    # 2. Concat (or crossfade if single-transition / crossfade_cuts enabled)
    use_xfade = (
        relative_plan.fade_config.crossfade_cuts
        and len(pieces) > 1
        and all((p.out_end - p.out_start) > 0.6 for p in pieces)
    )

    if len(pieces) == 1:
        # Just rename single piece streams cleanly
        first_v = concat_inputs[0].split("]")[0] + "]"
        first_a = "[" + concat_inputs[0].split("[")[2]
        base_v = "[basev]"
        base_a = "[basea]"
        filter_parts.append(f"{first_v}null{base_v}")
        filter_parts.append(f"{first_a}anull{base_a}")
        effective_duration = total_duration
    elif use_xfade:
        xf_dur = relative_plan.fade_config.crossfade_duration
        cur_v = concat_inputs[0].split("]")[0] + "]"
        cur_a = "[" + concat_inputs[0].split("[")[2]
        running_dur = pieces[0].out_end - pieces[0].out_start
        for i in range(1, len(pieces)):
            nxt_v = concat_inputs[i].split("]")[0] + "]"
            nxt_a = "[" + concat_inputs[i].split("[")[2]
            seg_dur = pieces[i].out_end - pieces[i].out_start
            offset = max(0.05, running_dur - xf_dur)
            out_v = "[basev]" if i == len(pieces) - 1 else f"[xfv{i}]"
            out_a = "[basea]" if i == len(pieces) - 1 else f"[xfa{i}]"
            filter_parts.append(
                f"{cur_v}{nxt_v}xfade=transition=fade:duration={xf_dur:.3f}:offset={offset:.3f}{out_v}"
            )
            filter_parts.append(
                f"{cur_a}{nxt_a}acrossfade=d={xf_dur:.3f}{out_a}"
            )
            cur_v, cur_a = out_v, out_a
            running_dur = offset + seg_dur
        base_v = "[basev]"
        base_a = "[basea]"
        effective_duration = running_dur
    else:
        filter_parts.append(
            f"{''.join(concat_inputs)}concat=n={len(pieces)}:v=1:a=1[basev][basea]"
        )
        base_v = "[basev]"
        base_a = "[basea]"
        effective_duration = total_duration

    # 3. Overlays (images, GIFs, videos with optional chromakey, and audio SFX)
    cur_v = base_v
    audio_mix_labels: list[str] = [base_a]

    for ov_idx, ov in enumerate(relative_plan.overlays):
        tag_key = ov.asset_tag.lstrip("@").lower()
        if tag_key not in asset_map:
            raise KeyError(f"Overlay asset {ov.asset_tag} not found in uploaded media tray.")
        asset = asset_map[tag_key]
        info = asset_infos[tag_key]

        mapped_start = map_source_time_to_output(pieces, ov.start_seconds)
        if mapped_start is None:
            mapped_start = max(0.0, min(effective_duration - 0.1, ov.start_seconds))
        ov_end = min(effective_duration, mapped_start + ov.duration)
        if ov_end <= mapped_start:
            continue

        ov_in_idx = input_idx
        if asset.media_type == "image":
            cmd.extend(["-loop", "1", "-t", f"{ov.duration:.3f}", "-i", str(asset.file_path)])
        elif asset.media_type == "video" and asset.filename.lower().endswith(".gif"):
            cmd.extend(["-stream_loop", "-1", "-t", f"{ov.duration:.3f}", "-i", str(asset.file_path)])
        else:
            cmd.extend(["-i", str(asset.file_path)])
        input_idx += 1

        if asset.media_type in ("image", "video"):
            target_ov_w = max(64, int(round(TARGET_WIDTH * ov.scale / 2.0) * 2))
            ov_v_chain = [
                f"setpts=PTS-STARTPTS+{mapped_start:.3f}/TB",
                f"scale={target_ov_w}:-2",
                "format=yuva420p",
            ]
            if ov.chromakey:
                ov_v_chain.append(
                    f"chromakey={ov.chromakey_color}:{ov.chromakey_similarity:.2f}:{ov.chromakey_blend:.2f}"
                )
            ov_lbl = f"[ov_prep_{ov_idx}]"
            next_v = f"[v_after_ov_{ov_idx}]"
            filter_parts.append(f"[{ov_in_idx}:v]{','.join(ov_v_chain)}{ov_lbl}")
            x_expr, y_expr = _overlay_xy(ov.position)
            filter_parts.append(
                f"{cur_v}{ov_lbl}overlay=x={x_expr}:y={y_expr}:"
                f"enable='between(t,{mapped_start:.3f},{ov_end:.3f})':eof_action=pass{next_v}"
            )
            cur_v = next_v

        if info.has_audio:
            delay_ms = max(0, int(round(mapped_start * 1000)))
            ov_a_lbl = f"[ov_a_{ov_idx}]"
            filter_parts.append(
                f"[{ov_in_idx}:a]atrim=0:{ov.duration:.3f},asetpts=PTS-STARTPTS,"
                f"aformat=sample_fmts=fltp:sample_rates={TARGET_AUDIO_RATE}:channel_layouts=stereo,"
                f"adelay={delay_ms}|{delay_ms}{ov_a_lbl}"
            )
            audio_mix_labels.append(ov_a_lbl)

    if len(audio_mix_labels) > 1:
        mixed_a = "[mixed_a]"
        filter_parts.append(
            f"{''.join(audio_mix_labels)}amix=inputs={len(audio_mix_labels)}:duration=first:normalize=0{mixed_a}"
        )
        cur_a = mixed_a
    else:
        cur_a = base_a

    # 4. Upscale & Enhance base video BEFORE burning .ass subtitles so text renders natively crisp
    if enh_filter:
        v_enh = "[v_enhanced]"
        filter_parts.append(f"{cur_v}{enh_filter}{v_enh}")
        cur_v = v_enh

    # 5. Burn-in ASS Subtitles at full target preset resolution
    if ass_path is not None:
        sub_target = ass_path.name if use_relative_ass_name else str(ass_path).replace("\\", "/").replace(":", "\\:")
        sub_out = "[v_sub]"
        filter_parts.append(f"{cur_v}ass='{sub_target}'{sub_out}")
        cur_v = sub_out

    # 6. Global Fade-In / Fade-Out & Audio Normalization / Boost
    v_post: list[str] = []
    a_post: list[str] = []

    fi = relative_plan.fade_config.fade_in_duration
    fo = relative_plan.fade_config.fade_out_duration
    if fi > 0:
        v_post.append(f"fade=t=in:st=0:d={fi:.3f}")
        a_post.append(f"afade=t=in:st=0:d={fi:.3f}")
    if fo > 0 and effective_duration > fo + 0.1:
        fo_st = max(0.0, effective_duration - fo)
        v_post.append(f"fade=t=out:st={fo_st:.3f}:d={fo:.3f}")
        a_post.append(f"afade=t=out:st={fo_st:.3f}:d={fo:.3f}")

    if abs(relative_plan.audio_config.volume_boost_db) >= 0.1:
        a_post.append(f"volume={relative_plan.audio_config.volume_boost_db:.2f}dB")
    if relative_plan.audio_config.normalize_loudnorm:
        a_post.append(f"loudnorm=I={relative_plan.audio_config.target_lufs:.1f}:TP=-1.5:LRA=11")

    if v_post:
        filter_parts.append(f"{cur_v}{','.join(v_post)}[vfinal]")
        cur_v = "[vfinal]"
    if a_post:
        filter_parts.append(f"{cur_a}{','.join(a_post)}[afinal]")
        cur_a = "[afinal]"

    filter_complex = ";\n".join(filter_parts)
    cmd.extend(["-filter_complex", filter_complex, "-map", cur_v, "-map", cur_a])

    # Encoder & preset bitrate settings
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
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            str(TARGET_AUDIO_RATE),
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    )
    return cmd, effective_duration


def run_ffmpeg_with_progress_sync(
    cmd: list[str],
    expected_duration: float,
    cwd: Optional[Path] = None,
    progress_callback: Optional[Callable[[float, str], None]] = None,
) -> None:
    """Execute FFmpeg with -progress pipe:1 and emit percentage progress."""
    full_cmd = [cmd[0], "-progress", "pipe:1", "-nostats", *cmd[1:]]
    proc = subprocess.Popen(
        full_cmd,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        **windows_subprocess_kwargs(),
    )

    tail_logs: list[str] = []
    assert proc.stdout is not None
    for raw_line in proc.stdout:
        line = raw_line.strip()
        if not line:
            continue
        match = _OUT_TIME_US_RE.match(line)
        if match and expected_duration > 0:
            us = int(match.group(1))
            pct = min(99.5, max(0.0, (us / 1_000_000.0) / expected_duration * 100.0))
            if progress_callback:
                progress_callback(pct, f"Rendering {pct:.1f}%")
        elif not line.startswith(("frame=", "fps=", "stream_", "bitrate=", "total_size=", "out_time=", "dup_frames=", "drop_frames=", "speed=", "progress=")):
            tail_logs.append(line)
            if len(tail_logs) > 30:
                tail_logs.pop(0)

    ret = proc.wait()
    if ret != 0:
        raise RuntimeError(f"FFmpeg render failed (exit {ret}):\n" + "\n".join(tail_logs[-12:]))
    if progress_callback:
        progress_callback(100.0, "Render complete")


def prepare_and_render_sync(
    source_video: Path,
    relative_plan: EditPlan,
    asset_map: dict[str, MediaAsset],
    word_segments: list[tuple[SubtitleWindow, list[WordTimestamp]]],
    work_dir: Path,
    output_path: Path,
    progress_callback: Optional[Callable[[float, str], None]] = None,
    export_config: Optional[ExportConfig] = None,
    log_callback: Optional[Callable[[str], None]] = None,
) -> tuple[Path, str, str]:
    """High-level synchronous render pipeline: probe -> timeline -> enhance -> .ass -> FFmpeg."""
    work_dir.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cfg = export_config or ExportConfig()
    preset = get_preset_spec(cfg.quality_preset)
    effective_tier = resolve_effective_tier(cfg.enhancer_tier, log_callback=log_callback)

    source_info = probe_media(source_video)
    asset_infos: dict[str, MediaInfo] = {}
    for k, asset in asset_map.items():
        asset_infos[k] = probe_media(Path(asset.file_path))

    pieces, total_dur = build_timeline_pieces(relative_plan, asset_map, asset_infos)

    ass_path: Optional[Path] = None
    if word_segments:
        mapped_words = remap_word_timestamps_to_output(pieces, word_segments)
        if mapped_words:
            ass_path = work_dir / "subtitles.ass"
            write_ass_file(ass_path, mapped_words, preset.width, preset.height)

    encoder = detect_video_encoder()

    if effective_tier == "deep_ai":
        # Render edited 1080p intermediate (no subtitles yet), pipe through Deep AI, then burn native .ass subtitles
        base_composed = work_dir / "base_composed.mp4"
        upscaled_base = work_dir / "deep_ai_upscaled.mp4"
        base_cfg = ExportConfig(quality_preset="1080p", enhancer_tier="fast_studio")
        cmd_base, eff_dur = build_ffmpeg_command(
            source_video=source_video,
            source_info=source_info,
            relative_plan=relative_plan,
            pieces=pieces,
            total_duration=total_dur,
            asset_map=asset_map,
            asset_infos=asset_infos,
            ass_path=None,
            output_path=base_composed,
            encoder=encoder,
            use_relative_ass_name=False,
            export_config=base_cfg,
            resolved_tier="fast_studio",
        )
        run_ffmpeg_with_progress_sync(cmd=cmd_base, expected_duration=eff_dur, cwd=work_dir)

        run_deep_ai_piped_upscale_sync(
            input_video=base_composed,
            output_video=upscaled_base,
            preset=preset,
            source_fps=source_info.fps,
            model_name=cfg.deep_ai_model,
            enable_rife=cfg.enable_rife_interpolation,
            encoder=encoder,
            progress_callback=progress_callback,
        )

        # Final pass: burn native-res .ass subtitles on top of AI-upscaled video
        final_cmd = ["ffmpeg", "-y", "-i", str(upscaled_base)]
        if ass_path is not None:
            final_cmd.extend(["-vf", f"ass='{ass_path.name}'"])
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
            expected_duration=eff_dur,
            cwd=work_dir,
            progress_callback=progress_callback,
        )
        return output_path, encoder, effective_tier

    cmd, eff_dur = build_ffmpeg_command(
        source_video=source_video,
        source_info=source_info,
        relative_plan=relative_plan,
        pieces=pieces,
        total_duration=total_dur,
        asset_map=asset_map,
        asset_infos=asset_infos,
        ass_path=ass_path,
        output_path=output_path,
        encoder=encoder,
        use_relative_ass_name=(ass_path is not None),
        export_config=cfg,
        resolved_tier=effective_tier,
    )

    run_ffmpeg_with_progress_sync(
        cmd=cmd,
        expected_duration=eff_dur,
        cwd=work_dir,
        progress_callback=progress_callback,
    )
    return output_path, encoder, effective_tier


async def render_video(
    source_video: Path,
    relative_plan: EditPlan,
    asset_map: dict[str, MediaAsset],
    word_segments: list[tuple[SubtitleWindow, list[WordTimestamp]]],
    work_dir: Path,
    output_path: Path,
    progress_callback: Optional[Callable[[float, str], None]] = None,
    export_config: Optional[ExportConfig] = None,
    log_callback: Optional[Callable[[str], None]] = None,
) -> tuple[Path, str, str]:
    return await asyncio.to_thread(
        prepare_and_render_sync,
        source_video,
        relative_plan,
        asset_map,
        word_segments,
        work_dir,
        output_path,
        progress_callback,
        export_config,
        log_callback,
    )
