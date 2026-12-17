import type { AudioConfig, ExportConfig, FadeConfig, SubtitleStyle, VerticalSubtitleConfig } from "./types";

export interface SourceInfo { id: string; title: string; kind: "youtube" | "local"; duration: number; width: number; height: number; fps: number; has_audio: boolean; ready: boolean; url?: string | null }
export interface ProviderChoice { provider: "gemini" | "ollama"; model: string }
export type AnalysisMode = "cinematic" | "action" | "shorts" | "custom";
export interface AnalysisRequest extends ProviderChoice {
  source_id: string; mode: AnalysisMode; prompt: string; range_start: number; range_end?: number;
  min_duration: number; max_duration: number; clip_count: number; include_audio: boolean;
  propose_removals: boolean; cloud_consent: boolean; refresh: boolean;
}
export interface ClipMetadata { titles: string[]; description: string; tags: string[]; thumbnail_text: string; thumbnail_concept: string; game_category: string; selection_reason: string }
export interface RecommendedClip { id: string; start: number; end: number; duration: number; description: string; confidence: number; evidence_times: number[]; metadata: ClipMetadata }
export interface Removal { id: string; start: number; end: number; kind: "loading" | "pause_menu" | "repeated_attempt" | "travel" | "idle" | "inactive"; reason: string; evidence_times: number[]; status: "pending" | "approved" | "rejected" }
export interface AnalysisStatus {
  id: string; source_id: string; stage: "queued" | "downloading" | "analyzing" | "ready" | "error" | "cancelled";
  progress: number; completed_chunks: number; total_chunks: number; message: string;
  clips: RecommendedClip[]; removals: Removal[]; warnings: string[]; error?: string | null; cache_hit: boolean; requests_completed: number;
}
export interface AnalysisEstimate { chunks: number; frames: number; audio_seconds: number; provider_requests: number; duration_seconds: number; cached_source: boolean; warning: string; data_sent: string }
export interface ProviderInfo { gemini_configured: boolean; gemini_model: string; ollama_model: string; ollama: { reachable: boolean; models: string[] }; chunk_seconds: number; frames_per_chunk: number; max_hours: number; max_source_upload_mb: number }
export interface ExportClip {
  id: string; source_id: string; name: string; start: number; end: number; aspect_ratio: "16:9" | "9:16";
  export_config: ExportConfig; subtitles_enabled: boolean; subtitle_style: SubtitleStyle; vertical_subtitles: VerticalSubtitleConfig;
  vertical_style: "blur_center_zoom" | "full_vertical_crop"; vertical_zoom: number;
  fades: FadeConfig; audio: AudioConfig; cuts: { start: string; end: string; reason?: string }[]; metadata?: ClipMetadata | null;
}
export interface ExportItem { id: string; clip: ExportClip; stage: "queued" | "downloading" | "transcribing" | "rendering" | "ready" | "error"; progress: number; message: string; error?: string | null; output_url?: string | null; encoder?: string | null; enhancer?: string | null; elapsed_seconds: number; remaining_seconds?: number | null }
export interface ExportBatch { id: string; stage: "running" | "ready" | "error"; items: ExportItem[]; download_url?: string | null; error?: string | null }

export function cinematicClip(source: SourceInfo, clip?: RecommendedClip, shorts = false): ExportClip {
  return { id: clip?.id ?? crypto.randomUUID(), source_id: source.id, name: clip?.metadata.titles[0] || "My cinematic clip",
    start: clip?.start ?? 0, end: clip?.end ?? Math.min(40, source.duration), aspect_ratio: shorts ? "9:16" : "16:9",
    export_config: { quality_preset: "1080p", enhancer_tier: "fast_studio", deep_ai_model: "realesr-animevideov3", enable_rife_interpolation: true },
    subtitles_enabled: false, subtitle_style: "gaming_pop", vertical_subtitles: { highlight_color: "#FF3B30", base_color: "#FFFFFF", background: "none", pop_style: "word_highlight_pop", position: "below_gameplay", words_per_phrase: 3 },
    vertical_style: "blur_center_zoom", vertical_zoom: 1,
    fades: { fade_in_duration: 0, fade_out_duration: 0, crossfade_cuts: false, crossfade_duration: 0.4 },
    audio: { normalize_loudnorm: false, volume_boost_db: 0, target_lufs: -14 }, cuts: [], metadata: clip?.metadata };
}
