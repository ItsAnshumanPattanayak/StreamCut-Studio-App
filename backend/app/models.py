from __future__ import annotations

import re
import math
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator


SubtitleStyle = Literal["gaming_pop", "karaoke_highlight", "neon_glow", "minimal_clean"]
OverlayPosition = Literal["top-left", "top-right", "center", "bottom-right"]
TransitionType = Literal["none", "fade", "crossfade"]
AIMode = Literal["gemini", "ollama", "openai", "openrouter"]
OutputQualityPreset = Literal["1080p", "1080p60", "1440p", "1440p60", "4k", "4k60"]
EnhancerTier = Literal["fast_studio", "neural_shader", "deep_ai"]
DeepAIModel = Literal["realesr-animevideov3", "realesrgan-x4plus"]
VerticalStyle = Literal["blur_center_zoom", "full_vertical_crop"]
VerticalSubtitleBackground = Literal["none", "dark_translucent", "solid_black", "solid_white"]
VerticalSubtitlePopStyle = Literal["word_highlight_pop", "single_word_pop"]
VerticalSubtitlePosition = Literal["below_gameplay", "center", "lower_third"]


_TS_RE = re.compile(r"^\s*(?:(\d+):)?(\d{1,2}):(\d{1,2}(?:\.\d+)?)\s*$")


def parse_timestamp(value: str | int | float) -> float:
    """Parse HH:MM:SS(.ms), MM:SS(.ms), or raw seconds into float seconds."""
    if isinstance(value, (int, float)):
        if not math.isfinite(value) or value < 0:
            raise ValueError(f"Timestamp cannot be negative: {value}")
        return float(value)

    raw = str(value).strip()
    if not raw:
        raise ValueError("Timestamp cannot be empty")

    # Plain numeric seconds
    if re.fullmatch(r"\d+(?:\.\d+)?", raw):
        return float(raw)

    match = _TS_RE.match(raw)
    if not match:
        raise ValueError(
            f"Invalid timestamp '{value}'. Expected HH:MM:SS, MM:SS, or seconds."
        )

    hours_str, mins_str, secs_str = match.groups()
    hours = int(hours_str) if hours_str is not None else 0
    mins = int(mins_str)
    secs = float(secs_str)
    if mins >= 60 or secs >= 60:
        raise ValueError(f"Minutes and seconds must be < 60 in '{value}'")
    return hours * 3600.0 + mins * 60.0 + secs


def format_timestamp(seconds: float, include_ms: bool = False) -> str:
    """Format float seconds as HH:MM:SS or HH:MM:SS.mmm."""
    seconds = max(0.0, float(seconds))
    total_ms = round(seconds * 1000)
    ms = total_ms % 1000
    total_s = total_ms // 1000
    hrs = total_s // 3600
    mins = (total_s % 3600) // 60
    secs = total_s % 60
    if include_ms or ms > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}.{ms:03d}"
    return f"{hrs:02d}:{mins:02d}:{secs:02d}"


def format_ass_timestamp(seconds: float) -> str:
    """Format float seconds as ASS timestamp H:MM:SS.cc."""
    seconds = max(0.0, float(seconds))
    total_cs = round(seconds * 100)
    cs = total_cs % 100
    total_s = total_cs // 100
    hrs = total_s // 3600
    mins = (total_s % 3600) // 60
    secs = total_s % 60
    return f"{hrs:d}:{mins:02d}:{secs:02d}.{cs:02d}"


def normalize_tag(tag: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_-]", "", tag.lstrip("@"))
    if not cleaned:
        raise ValueError("Asset tag must contain alphanumeric characters")
    return f"@{cleaned}"


class TrimRange(BaseModel):
    start: str = Field(description="Start timestamp in HH:MM:SS or MM:SS format.")
    end: str = Field(description="End timestamp in HH:MM:SS or MM:SS format.")

    @field_validator("start", "end", mode="before")
    @classmethod
    def _validate_ts(cls, v: str | int | float) -> str:
        secs = parse_timestamp(v)
        return format_timestamp(secs, include_ms=(secs % 1 != 0))

    @model_validator(mode="after")
    def _validate_order(self) -> "TrimRange":
        if self.end_seconds <= self.start_seconds:
            raise ValueError(f"trim_range end ({self.end}) must be after start ({self.start})")
        return self

    @property
    def start_seconds(self) -> float:
        return parse_timestamp(self.start)

    @property
    def end_seconds(self) -> float:
        return parse_timestamp(self.end)

    @property
    def duration_seconds(self) -> float:
        return self.end_seconds - self.start_seconds


class CutSegment(BaseModel):
    start: str = Field(description="Start timestamp of dead air or segment to remove.")
    end: str = Field(description="End timestamp of dead air or segment to remove.")
    reason: Optional[str] = Field(default=None, description="Optional note why segment is cut.")

    @field_validator("start", "end", mode="before")
    @classmethod
    def _validate_ts(cls, v: str | int | float) -> str:
        secs = parse_timestamp(v)
        return format_timestamp(secs, include_ms=(secs % 1 != 0))

    @model_validator(mode="after")
    def _validate_order(self) -> "CutSegment":
        if self.end_seconds <= self.start_seconds:
            raise ValueError(f"cut_segment end ({self.end}) must be after start ({self.start})")
        return self

    @property
    def start_seconds(self) -> float:
        return parse_timestamp(self.start)

    @property
    def end_seconds(self) -> float:
        return parse_timestamp(self.end)


class SubtitleWindow(BaseModel):
    start: str = Field(description="Start timestamp for animated subtitles.")
    end: str = Field(description="End timestamp for animated subtitles.")
    style: SubtitleStyle = Field(
        default="gaming_pop",
        description="Subtitle preset: gaming_pop, karaoke_highlight, neon_glow, or minimal_clean.",
    )
    words_per_line: int = Field(default=3, ge=1, le=8)
    font_size: int = Field(default=64, ge=28, le=120)

    @field_validator("start", "end", mode="before")
    @classmethod
    def _validate_ts(cls, v: str | int | float) -> str:
        secs = parse_timestamp(v)
        return format_timestamp(secs, include_ms=(secs % 1 != 0))

    @model_validator(mode="after")
    def _validate_order(self) -> "SubtitleWindow":
        if self.end_seconds <= self.start_seconds:
            raise ValueError(f"subtitle_window end ({self.end}) must be after start ({self.start})")
        return self

    @property
    def start_seconds(self) -> float:
        return parse_timestamp(self.start)

    @property
    def end_seconds(self) -> float:
        return parse_timestamp(self.end)


class MemeInsertion(BaseModel):
    timestamp: str = Field(description="Livestream timestamp where clip is split to insert meme.")
    asset_tag: str = Field(description="Tag name of the uploaded media asset, e.g. @meme1.")
    transition: TransitionType = Field(default="none")
    transition_duration: float = Field(default=0.4, ge=0.1, le=2.0)

    @field_validator("timestamp", mode="before")
    @classmethod
    def _validate_ts(cls, v: str | int | float) -> str:
        secs = parse_timestamp(v)
        return format_timestamp(secs, include_ms=(secs % 1 != 0))

    @field_validator("asset_tag", mode="before")
    @classmethod
    def _validate_tag(cls, v: str) -> str:
        return normalize_tag(v)

    @property
    def timestamp_seconds(self) -> float:
        return parse_timestamp(self.timestamp)


class OverlayAction(BaseModel):
    start: str = Field(description="Start timestamp for overlay appearance.")
    duration: float = Field(default=3.0, ge=0.1, le=120.0)
    asset_tag: str = Field(description="Tag name of uploaded image/video/GIF/audio asset.")
    position: OverlayPosition = Field(default="top-right")
    scale: float = Field(default=0.28, ge=0.05, le=1.0)
    chromakey: bool = Field(default=False, description="Remove green screen background.")
    chromakey_color: str = Field(default="0x00FF00")
    chromakey_similarity: float = Field(default=0.25, ge=0.01, le=1.0)
    chromakey_blend: float = Field(default=0.08, ge=0.0, le=1.0)

    @field_validator("start", mode="before")
    @classmethod
    def _validate_ts(cls, v: str | int | float) -> str:
        secs = parse_timestamp(v)
        return format_timestamp(secs, include_ms=(secs % 1 != 0))

    @field_validator("asset_tag", mode="before")
    @classmethod
    def _validate_tag(cls, v: str) -> str:
        return normalize_tag(v)

    @property
    def start_seconds(self) -> float:
        return parse_timestamp(self.start)

    @property
    def end_seconds(self) -> float:
        return self.start_seconds + self.duration


class ZoomEffect(BaseModel):
    start: str = Field(description="Start timestamp for punch-in zoom.")
    end: str = Field(description="End timestamp for punch-in zoom.")
    zoom_factor: float = Field(default=1.2, ge=1.05, le=3.0)
    center_x: float = Field(default=0.5, ge=0.0, le=1.0)
    center_y: float = Field(default=0.5, ge=0.0, le=1.0)
    ease_in: bool = Field(default=True)

    @field_validator("start", "end", mode="before")
    @classmethod
    def _validate_ts(cls, v: str | int | float) -> str:
        secs = parse_timestamp(v)
        return format_timestamp(secs, include_ms=(secs % 1 != 0))

    @model_validator(mode="after")
    def _validate_order(self) -> "ZoomEffect":
        if self.end_seconds <= self.start_seconds:
            raise ValueError(f"zoom_effect end ({self.end}) must be after start ({self.start})")
        return self

    @property
    def start_seconds(self) -> float:
        return parse_timestamp(self.start)

    @property
    def end_seconds(self) -> float:
        return parse_timestamp(self.end)


class SpeedSegment(BaseModel):
    start: str = Field(description="Start timestamp for speed adjustment.")
    end: str = Field(description="End timestamp for speed adjustment.")
    speed: float = Field(default=1.25, ge=0.25, le=4.0)

    @field_validator("start", "end", mode="before")
    @classmethod
    def _validate_ts(cls, v: str | int | float) -> str:
        secs = parse_timestamp(v)
        return format_timestamp(secs, include_ms=(secs % 1 != 0))

    @model_validator(mode="after")
    def _validate_order(self) -> "SpeedSegment":
        if self.end_seconds <= self.start_seconds:
            raise ValueError(f"speed_segment end ({self.end}) must be after start ({self.start})")
        return self

    @property
    def start_seconds(self) -> float:
        return parse_timestamp(self.start)

    @property
    def end_seconds(self) -> float:
        return parse_timestamp(self.end)


class FadeConfig(BaseModel):
    fade_in_duration: float = Field(default=0.0, ge=0.0, le=5.0)
    fade_out_duration: float = Field(default=0.0, ge=0.0, le=5.0)
    crossfade_cuts: bool = Field(default=False)
    crossfade_duration: float = Field(default=0.4, ge=0.1, le=2.0)


class AudioConfig(BaseModel):
    normalize_loudnorm: bool = Field(default=True)
    volume_boost_db: float = Field(default=0.0, ge=-20.0, le=20.0)
    target_lufs: float = Field(default=-14.0, ge=-30.0, le=-5.0)


class ExportConfig(BaseModel):
    quality_preset: OutputQualityPreset = Field(default="1080p")
    enhancer_tier: EnhancerTier = Field(default="fast_studio")
    deep_ai_model: DeepAIModel = Field(default="realesr-animevideov3")
    enable_rife_interpolation: bool = Field(default=True)


class EnhancerHealth(BaseModel):
    nvenc: bool = False
    encoder_name: str = "libx264"
    vulkan_libplacebo: bool = False
    fsrcnnx_shader: bool = False
    realesrgan_ncnn_vulkan: bool = False
    rife_ncnn_vulkan: bool = False
    bin_dir: str = ""


class EditPlan(BaseModel):
    title: str = Field(default="StreamCut Edit", description="Short descriptive title for the edit.")
    trim_range: TrimRange
    cut_segments: list[CutSegment] = Field(default_factory=list)
    subtitle_windows: list[SubtitleWindow] = Field(default_factory=list)
    meme_insertions: list[MemeInsertion] = Field(default_factory=list)
    overlays: list[OverlayAction] = Field(default_factory=list)
    zoom_effects: list[ZoomEffect] = Field(default_factory=list)
    speed_segments: list[SpeedSegment] = Field(default_factory=list)
    fade_config: FadeConfig = Field(default_factory=FadeConfig)
    audio_config: AudioConfig = Field(default_factory=AudioConfig)
    notes: Optional[str] = Field(default=None)


def compute_download_window(
    plan: EditPlan,
    video_duration: Optional[float] = None,
    buffer_seconds: float = 5.0,
) -> tuple[float, float]:
    """Compute min start and max end from the EditPlan with safety buffer."""
    starts: list[float] = [plan.trim_range.start_seconds]
    ends: list[float] = [plan.trim_range.end_seconds]

    for cut in plan.cut_segments:
        starts.append(cut.start_seconds)
        ends.append(cut.end_seconds)
    for sub in plan.subtitle_windows:
        starts.append(sub.start_seconds)
        ends.append(sub.end_seconds)
    for ins in plan.meme_insertions:
        starts.append(ins.timestamp_seconds)
        ends.append(ins.timestamp_seconds)
    for ov in plan.overlays:
        starts.append(ov.start_seconds)
        ends.append(ov.end_seconds)
    for zm in plan.zoom_effects:
        starts.append(zm.start_seconds)
        ends.append(zm.end_seconds)
    for sp in plan.speed_segments:
        starts.append(sp.start_seconds)
        ends.append(sp.end_seconds)

    dl_start = max(0.0, min(starts) - buffer_seconds)
    dl_end = max(ends) + buffer_seconds
    if video_duration is not None and video_duration > 0:
        dl_end = min(float(video_duration), dl_end)
    if dl_end <= dl_start:
        dl_end = dl_start + max(1.0, plan.trim_range.duration_seconds)
    return round(dl_start, 3), round(dl_end, 3)


def _shift(ts_seconds: float, offset: float) -> str:
    shifted = max(0.0, round(ts_seconds - offset, 3))
    return format_timestamp(shifted, include_ms=(shifted % 1 != 0))


def remap_plan_to_relative(plan: EditPlan, dl_start: float) -> EditPlan:
    """Map all original livestream timestamps to the downloaded clip's relative timeline."""
    return EditPlan(
        title=plan.title,
        trim_range=TrimRange(
            start=_shift(plan.trim_range.start_seconds, dl_start),
            end=_shift(plan.trim_range.end_seconds, dl_start),
        ),
        cut_segments=[
            CutSegment(
                start=_shift(c.start_seconds, dl_start),
                end=_shift(c.end_seconds, dl_start),
                reason=c.reason,
            )
            for c in plan.cut_segments
            if c.end_seconds > dl_start
        ],
        subtitle_windows=[
            SubtitleWindow(
                start=_shift(s.start_seconds, dl_start),
                end=_shift(s.end_seconds, dl_start),
                style=s.style,
                words_per_line=s.words_per_line,
                font_size=s.font_size,
            )
            for s in plan.subtitle_windows
            if s.end_seconds > dl_start
        ],
        meme_insertions=[
            MemeInsertion(
                timestamp=_shift(m.timestamp_seconds, dl_start),
                asset_tag=m.asset_tag,
                transition=m.transition,
                transition_duration=m.transition_duration,
            )
            for m in plan.meme_insertions
        ],
        overlays=[
            OverlayAction(
                start=_shift(o.start_seconds, dl_start),
                duration=o.duration,
                asset_tag=o.asset_tag,
                position=o.position,
                scale=o.scale,
                chromakey=o.chromakey,
                chromakey_color=o.chromakey_color,
                chromakey_similarity=o.chromakey_similarity,
                chromakey_blend=o.chromakey_blend,
            )
            for o in plan.overlays
        ],
        zoom_effects=[
            ZoomEffect(
                start=_shift(z.start_seconds, dl_start),
                end=_shift(z.end_seconds, dl_start),
                zoom_factor=z.zoom_factor,
                center_x=z.center_x,
                center_y=z.center_y,
                ease_in=z.ease_in,
            )
            for z in plan.zoom_effects
            if z.end_seconds > dl_start
        ],
        speed_segments=[
            SpeedSegment(
                start=_shift(sp.start_seconds, dl_start),
                end=_shift(sp.end_seconds, dl_start),
                speed=sp.speed,
            )
            for sp in plan.speed_segments
            if sp.end_seconds > dl_start
        ],
        fade_config=plan.fade_config.model_copy(),
        audio_config=plan.audio_config.model_copy(),
        notes=plan.notes,
    )


# --- API Request / Response Models ---

class VideoMetadata(BaseModel):
    url: str
    id: str
    title: str
    thumbnail: Optional[str] = None
    duration: float = 0.0
    duration_formatted: str = "00:00:00"
    uploader: Optional[str] = None
    is_live: Optional[bool] = None
    was_live: Optional[bool] = None


class MediaAsset(BaseModel):
    id: str
    tag: str
    filename: str
    original_name: str
    media_type: Literal["video", "image", "audio"]
    file_path: str
    url: str
    size_bytes: int
    duration: Optional[float] = None
    has_audio: Optional[bool] = None
    width: Optional[int] = None
    height: Optional[int] = None


class ParsePromptRequest(BaseModel):
    prompt: str = Field(min_length=3)
    ai_mode: AIMode = "gemini"
    gemini_model: Optional[str] = None
    ollama_model: Optional[str] = None
    video_duration: Optional[float] = None
    available_tags: list[str] = Field(default_factory=list)


class ParsePromptResponse(BaseModel):
    edit_plan: EditPlan
    mode_used: str
    model_used: str
    warnings: list[str] = Field(default_factory=list)


class RenderJobRequest(BaseModel):
    url: str = ""
    source_id: Optional[str] = Field(default=None, pattern=r"^[a-f0-9]{24}$")
    allow_full_download: bool = Field(default=False, strict=True)
    edit_plan: EditPlan
    ai_mode: AIMode = "gemini"
    gemini_api_key: Optional[str] = None
    transcribe_backend: Literal["auto", "gemini", "faster_whisper"] = "auto"
    ollama_model: Optional[str] = None
    video_duration: Optional[float] = None
    export_config: ExportConfig = Field(default_factory=ExportConfig)


class VerticalBatchRequest(BaseModel):
    clips: list["VerticalRenderRequest"] = Field(min_length=1, max_length=10)


class VerticalBatchStatus(BaseModel):
    batch_id: str
    stage: Literal["running", "ready", "error"]
    clips: list["JobStatusResponse"]
    download_url: Optional[str] = None
    error: Optional[str] = None


class JobStatusResponse(BaseModel):
    job_id: str
    stage: Literal["queued", "parsing", "downloading", "transcribing", "rendering", "ready", "error"]
    progress: float = 0.0
    message: str = ""
    output_url: Optional[str] = None
    output_filename: Optional[str] = None
    encoder_used: Optional[str] = None
    enhancer_used: Optional[str] = None
    quality_preset: Optional[str] = None
    error: Optional[str] = None
    full_download_available: bool = False
    logs: list[str] = Field(default_factory=list)


_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def _normalize_hex_color(value: str) -> str:
    raw = str(value).strip()
    if not _HEX_COLOR_RE.match(raw):
        raise ValueError(f"Invalid hex color '{value}'. Expected #RRGGBB.")
    return raw.upper()


class VerticalSubtitleConfig(BaseModel):
    highlight_color: str = Field(default="#FF3B30")
    base_color: str = Field(default="#FFFFFF")
    background: VerticalSubtitleBackground = Field(default="none")
    pop_style: VerticalSubtitlePopStyle = Field(default="word_highlight_pop")
    position: VerticalSubtitlePosition = Field(default="below_gameplay")
    words_per_phrase: int = Field(default=3, ge=2, le=4)

    @field_validator("highlight_color", "base_color", mode="before")
    @classmethod
    def _validate_hex(cls, v: str) -> str:
        return _normalize_hex_color(v)


class VerticalRenderRequest(BaseModel):
    url: str
    allow_full_download: bool = Field(default=False, strict=True)
    start_time: str
    end_mode: Literal["timestamp", "duration"] = "duration"
    end_time: Optional[str] = None
    duration_value: Optional[float] = Field(default=40.0, ge=1.0, le=3600.0)
    duration_unit: Literal["sec", "min"] = "sec"
    vertical_style: VerticalStyle = "blur_center_zoom"
    vertical_zoom: float = Field(default=1.5, ge=1.0, le=2.0)
    top_banner_enabled: bool = False
    top_banner_text: str = ""
    subtitles_enabled: bool = False
    subtitle_config: VerticalSubtitleConfig = Field(default_factory=VerticalSubtitleConfig)
    quality_preset: OutputQualityPreset = "1080p"
    enhancer_mode: EnhancerTier = "fast_studio"
    deep_ai_model: DeepAIModel = "realesr-animevideov3"
    enable_rife_interpolation: bool = True
    transcribe_mode: Literal["auto", "gemini", "faster_whisper"] = "auto"
    ai_mode: AIMode = "gemini"
    gemini_api_key: Optional[str] = None
    video_duration: Optional[float] = None
    audio_config: AudioConfig = Field(default_factory=AudioConfig)

    @field_validator("start_time", mode="before")
    @classmethod
    def _validate_start(cls, v: str | int | float) -> str:
        secs = parse_timestamp(v)
        return format_timestamp(secs, include_ms=(secs % 1 != 0))

    @field_validator("end_time", mode="before")
    @classmethod
    def _validate_end(cls, v: Optional[str | int | float]) -> Optional[str]:
        if v is None or str(v).strip() == "":
            return None
        secs = parse_timestamp(v)
        return format_timestamp(secs, include_ms=(secs % 1 != 0))

    def resolve_time_bounds(self) -> tuple[float, float]:
        start_sec = parse_timestamp(self.start_time)
        if self.end_mode == "timestamp":
            if not self.end_time:
                raise ValueError("end_time is required when end_mode is 'timestamp'")
            end_sec = parse_timestamp(self.end_time)
            if end_sec <= start_sec:
                raise ValueError(f"end_time ({self.end_time}) must be after start_time ({self.start_time})")
        else:
            if self.duration_value is None or self.duration_value <= 0:
                raise ValueError("duration_value must be greater than 0")
            mult = 60.0 if self.duration_unit == "min" else 1.0
            end_sec = start_sec + float(self.duration_value) * mult

        if self.video_duration is not None and self.video_duration > 0:
            if start_sec >= self.video_duration:
                raise ValueError("Start timestamp exceeds video duration")
            if end_sec > self.video_duration + 0.5:
                raise ValueError(
                    f"Clip end ({format_timestamp(end_sec)}) exceeds video duration ({format_timestamp(self.video_duration)})"
                )
        return round(start_sec, 3), round(end_sec, 3)
