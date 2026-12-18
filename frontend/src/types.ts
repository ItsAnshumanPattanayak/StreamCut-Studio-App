export type AIMode = "gemini" | "ollama" | "openrouter" | "openai";
export type SubtitleStyle =
  | "gaming_pop"
  | "karaoke_highlight"
  | "neon_glow"
  | "minimal_clean";
export type OverlayPosition = "top-left" | "top-right" | "center" | "bottom-right";
export type TransitionType = "none" | "fade" | "crossfade";
export type OutputQualityPreset =
  | "1080p"
  | "1080p60"
  | "1440p"
  | "1440p60"
  | "4k"
  | "4k60";
export type EnhancerTier = "fast_studio" | "neural_shader" | "deep_ai";
export type DeepAIModel = "realesr-animevideov3" | "realesrgan-x4plus";

export interface ExportConfig {
  quality_preset: OutputQualityPreset;
  enhancer_tier: EnhancerTier;
  deep_ai_model: DeepAIModel;
  enable_rife_interpolation: boolean;
}

export interface EnhancerHealth {
  nvenc: boolean;
  encoder_name: string;
  vulkan_libplacebo: boolean;
  fsrcnnx_shader: boolean;
  realesrgan_ncnn_vulkan: boolean;
  rife_ncnn_vulkan: boolean;
  bin_dir: string;
}

export interface QualityPresetInfo {
  id: OutputQualityPreset;
  label: string;
  width: number;
  height: number;
  fps: number;
  bitrate: string;
}

export interface TrimRange {
  start: string;
  end: string;
}

export interface CutSegment {
  start: string;
  end: string;
  reason?: string | null;
}

export interface SubtitleWindow {
  start: string;
  end: string;
  style: SubtitleStyle;
  words_per_line: number;
  font_size: number;
}

export interface MemeInsertion {
  timestamp: string;
  asset_tag: string;
  transition: TransitionType;
  transition_duration: number;
}

export interface OverlayAction {
  start: string;
  duration: number;
  asset_tag: string;
  position: OverlayPosition;
  scale: number;
  chromakey: boolean;
  chromakey_color: string;
  chromakey_similarity: number;
  chromakey_blend: number;
}

export interface ZoomEffect {
  start: string;
  end: string;
  zoom_factor: number;
  center_x: number;
  center_y: number;
  ease_in: boolean;
}

export interface SpeedSegment {
  start: string;
  end: string;
  speed: number;
}

export interface FadeConfig {
  fade_in_duration: number;
  fade_out_duration: number;
  crossfade_cuts: boolean;
  crossfade_duration: number;
}

export interface AudioConfig {
  normalize_loudnorm: boolean;
  volume_boost_db: number;
  target_lufs: number;
}

export interface EditPlan {
  title: string;
  trim_range: TrimRange;
  cut_segments: CutSegment[];
  subtitle_windows: SubtitleWindow[];
  meme_insertions: MemeInsertion[];
  overlays: OverlayAction[];
  zoom_effects: ZoomEffect[];
  speed_segments: SpeedSegment[];
  fade_config: FadeConfig;
  audio_config: AudioConfig;
  notes?: string | null;
}

export interface VideoMetadata {
  url: string;
  id: string;
  title: string;
  thumbnail?: string | null;
  duration: number;
  duration_formatted: string;
  uploader?: string | null;
  is_live?: boolean | null;
  was_live?: boolean | null;
}

export interface MediaAsset {
  id: string;
  tag: string;
  filename: string;
  original_name: string;
  media_type: "video" | "image" | "audio";
  file_path: string;
  url: string;
  size_bytes: number;
  duration?: number | null;
  has_audio?: boolean | null;
  width?: number | null;
  height?: number | null;
}

export interface HealthInfo {
  status: string;
  encoder: string;
  enhancer_health: EnhancerHealth;
  quality_presets: QualityPresetInfo[];
  default_ai_mode: AIMode;
  gemini_configured: boolean;
  gemini_models: string[];
  gemini_transcribe_model: string;
  ollama: {
    reachable: boolean;
    models: string[];
    error?: string;
  };
  default_ollama_model: string;
  whisper_model: string;
}

export interface ParsePromptResponse {
  edit_plan: EditPlan;
  mode_used: string;
  model_used: string;
  warnings: string[];
}

export interface JobStatus {
  job_id: string;
  stage: "queued" | "parsing" | "downloading" | "transcribing" | "rendering" | "ready" | "error";
  progress: number;
  message: string;
  output_url?: string | null;
  output_filename?: string | null;
  encoder_used?: string | null;
  enhancer_used?: string | null;
  quality_preset?: string | null;
  error?: string | null;
  full_download_available?: boolean;
  logs: string[];
}

export type StudioTab = "horizontal" | "vertical" | "highlights" | "batch" | "settings";
export interface VerticalBatchStatus {
  batch_id: string;
  stage: "running" | "ready" | "error";
  clips: JobStatus[];
  download_url?: string | null;
  error?: string | null;
}
export type VerticalStyle = "blur_center_zoom" | "full_vertical_crop";
export type VerticalSubtitleBackground =
  | "none"
  | "dark_translucent"
  | "solid_black"
  | "solid_white";
export type VerticalSubtitlePopStyle =
  | "word_highlight_pop"
  | "single_word_pop";
export type VerticalSubtitlePosition =
  | "below_gameplay"
  | "center"
  | "lower_third";

export interface VerticalSubtitleConfig {
  highlight_color: string;
  base_color: string;
  background: VerticalSubtitleBackground;
  pop_style: VerticalSubtitlePopStyle;
  position: VerticalSubtitlePosition;
  words_per_phrase: number;
}

export interface VerticalRenderPayload {
  allow_full_download?: boolean;
  url: string;
  start_time: string;
  end_mode: "timestamp" | "duration";
  end_time?: string;
  duration_value?: number;
  duration_unit: "sec" | "min";
  vertical_style: VerticalStyle;
  vertical_zoom: number;
  top_banner_enabled: boolean;
  top_banner_text: string;
  subtitles_enabled: boolean;
  subtitle_config: VerticalSubtitleConfig;
  quality_preset: OutputQualityPreset;
  enhancer_mode: EnhancerTier;
  deep_ai_model: DeepAIModel;
  enable_rife_interpolation: boolean;
  transcribe_mode: "auto" | "gemini" | "faster_whisper";
  ai_mode: AIMode;
  video_duration?: number;
}

export function parseTimestampToSeconds(ts: string): number {
  const clean = ts.trim();
  if (!clean) return 0;
  if (/^\d+(\.\d+)?$/.test(clean)) return parseFloat(clean);
  const parts = clean.split(":").map(Number);
  if (parts.some((n) => Number.isNaN(n))) return 0;
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
  if (parts.length === 2) return parts[0] * 60 + parts[1];
  return 0;
}

export function formatSeconds(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  return [h, m, sec].map((v) => String(v).padStart(2, "0")).join(":");
}
