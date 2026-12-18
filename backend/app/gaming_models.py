from __future__ import annotations

import math
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .models import AudioConfig, CutSegment, ExportConfig, FadeConfig, SubtitleStyle, VerticalSubtitleConfig
from .ai_contracts import ProviderChoice


class StrictModel(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")


class SourceInfo(StrictModel):
    id: str
    title: str
    kind: Literal["youtube", "local"]
    duration: float = Field(gt=0)
    width: int = 0
    height: int = 0
    fps: float = 0
    has_audio: bool = True
    ready: bool = False
    url: str | None = None


class ProviderTestRequest(ProviderChoice):
    cloud_consent: bool = False


class AnalysisRequest(ProviderChoice):
    source_id: str
    mode: Literal["cinematic", "action", "shorts", "custom"] = "cinematic"
    prompt: str = Field(default="", max_length=3000)
    range_start: float = Field(default=0, ge=0)
    range_end: float | None = Field(default=None, gt=0)
    min_duration: float = Field(default=300, ge=1, le=3600)
    max_duration: float = Field(default=600, ge=1, le=3600)
    clip_count: int = Field(default=5, ge=1, le=20)
    include_audio: bool = True
    propose_removals: bool = False
    cloud_consent: bool = False
    refresh: bool = False
    metadata_choice: ProviderChoice | None = None
    transcript_choice: ProviderChoice | None = None
    approval_id: str | None = None

    @model_validator(mode="after")
    def mode_bounds(self):
        if self.mode == "cinematic":
            self.min_duration, self.max_duration = 300, 600
        elif self.mode == "shorts":
            self.min_duration, self.max_duration = 15, 40
        if self.max_duration < self.min_duration:
            raise ValueError("Maximum clip length must be at least the minimum.")
        if self.range_end is not None and self.range_end <= self.range_start:
            raise ValueError("Analysis end must be later than start.")
        if self.mode == "custom" and not self.prompt.strip():
            raise ValueError("Describe the scenes to find in Custom mode.")
        return self


class ClipMetadata(StrictModel):
    titles: list[str] = Field(min_length=3, max_length=3)
    description: str = Field(max_length=6000)
    tags: list[str] = Field(max_length=30)
    thumbnail_text: str = Field(max_length=150)
    thumbnail_concept: str = Field(max_length=1000)
    game_category: str = Field(default="Gaming", max_length=100)
    selection_reason: str = Field(max_length=1500)


class Observation(StrictModel):
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    description: str = Field(min_length=5, max_length=1500)
    kind: Literal["cinematic", "action", "other"]
    interesting: bool
    confidence: float = Field(ge=0, le=1)
    evidence_times: list[float] = Field(min_length=1, max_length=16)
    metadata: ClipMetadata


class ProposedRemoval(StrictModel):
    id: str = ""
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    kind: Literal["loading", "pause_menu", "repeated_attempt", "travel", "idle", "inactive"]
    reason: str = Field(min_length=5, max_length=1000)
    evidence_times: list[float] = Field(min_length=1, max_length=16)
    status: Literal["pending", "approved", "rejected"] = "pending"


class ChunkFindings(StrictModel):
    observations: list[Observation] = Field(default_factory=list, max_length=8)
    removals: list[ProposedRemoval] = Field(default_factory=list, max_length=8)


class RecommendedClip(StrictModel):
    id: str
    start: float
    end: float
    duration: float
    description: str
    confidence: float
    evidence_times: list[float]
    metadata: ClipMetadata


class AnalysisStatus(StrictModel):
    id: str
    source_id: str
    stage: Literal["queued", "downloading", "analyzing", "ready", "error", "cancelled"] = "queued"
    progress: float = 0
    completed_chunks: int = 0
    total_chunks: int = 0
    message: str = "Waiting for analysis"
    clips: list[RecommendedClip] = Field(default_factory=list)
    removals: list[ProposedRemoval] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None
    cache_hit: bool = False
    requests_completed: int = 0
    usage: list[dict] = Field(default_factory=list)


class ExportClip(StrictModel):
    id: str
    source_id: str
    name: str = Field(min_length=1, max_length=120)
    start: float = Field(ge=0)
    end: float = Field(gt=0)
    aspect_ratio: Literal["16:9", "9:16"] = "16:9"
    export_config: ExportConfig = Field(default_factory=ExportConfig)
    subtitles_enabled: bool = False
    subtitle_style: SubtitleStyle = "gaming_pop"
    vertical_subtitles: VerticalSubtitleConfig = Field(default_factory=VerticalSubtitleConfig)
    vertical_style: Literal["blur_center_zoom", "full_vertical_crop"] = "blur_center_zoom"
    vertical_zoom: float = Field(default=1, ge=1, le=2)
    fades: FadeConfig = Field(default_factory=FadeConfig)
    audio: AudioConfig = Field(default_factory=lambda: AudioConfig(normalize_loudnorm=False))
    # Only explicitly approved removals are included in a render request.
    cuts: list[CutSegment] = Field(default_factory=list, max_length=200)
    metadata: ClipMetadata | None = None
    preset: Literal["cinematic", "shorts", "custom"] = "cinematic"

    @model_validator(mode="after")
    def validate_timing(self):
        if not math.isfinite(self.start) or not math.isfinite(self.end) or self.end <= self.start:
            raise ValueError("Clip end must be later than its finite start time.")
        intervals = sorted((max(self.start, c.start_seconds), min(self.end, c.end_seconds)) for c in self.cuts)
        cursor, removed = self.start, 0.0
        for start, end in intervals:
            if end > max(start, cursor):
                removed += end - max(start, cursor)
                cursor = end
        if self.end - self.start - removed < 0.2:
            raise ValueError("Approved removals must leave at least 0.2 seconds of video.")
        return self


class ExportBatchRequest(StrictModel):
    clips: list[ExportClip] = Field(min_length=1, max_length=20)


class ExportItem(StrictModel):
    id: str
    clip: ExportClip
    stage: Literal["queued", "downloading", "transcribing", "rendering", "ready", "error"] = "queued"
    progress: float = 0
    message: str = "Waiting"
    error: str | None = None
    output_url: str | None = None
    encoder: str | None = None
    enhancer: str | None = None
    elapsed_seconds: float = 0
    remaining_seconds: float | None = None


class ExportBatch(StrictModel):
    id: str
    stage: Literal["running", "ready", "error"] = "running"
    items: list[ExportItem]
    download_url: str | None = None
    error: str | None = None
