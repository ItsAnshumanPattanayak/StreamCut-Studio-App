import { useState } from "react";
import {
  AlertCircle,
  Captions,
  Clock,
  Crop,
  Play,
  Sparkles,
  Type,
} from "lucide-react";
import {
  formatSeconds,
  parseTimestampToSeconds,
  type AIMode,
  type EnhancerHealth,
  type ExportConfig,
  type VerticalBatchStatus,
  type QualityPresetInfo,
  type VerticalRenderPayload,
  type VerticalStyle,
  type VerticalSubtitleBackground,
  type VerticalSubtitleConfig,
  type VerticalSubtitlePopStyle,
  type VerticalSubtitlePosition,
  type VideoMetadata,
} from "../types";
import { ExportQualityPanel } from "./ExportQualityPanel";
import { LivestreamPanel } from "./LivestreamPanel";
import { RenderExportPanel } from "./RenderExportPanel";

interface Props {
  url: string;
  onChangeUrl: (u: string) => void;
  metadata: VideoMetadata | null;
  onFetchMetadata: () => Promise<void>;
  metaLoading: boolean;
  metaError: string | null;
  exportConfig: ExportConfig;
  onChangeExportConfig: (cfg: ExportConfig) => void;
  enhancerHealth: EnhancerHealth | null;
  onUpdateEnhancerHealth: (h: EnhancerHealth) => void;
  presets: QualityPresetInfo[];
  aiMode: AIMode;
  transcribeBackend: "auto" | "gemini" | "faster_whisper";
  batch: VerticalBatchStatus | null;
  batchError: string | null;
  onRenderVertical: (payload: VerticalRenderPayload[]) => Promise<void>;
}

const HIGHLIGHT_COLORS = [
  { name: "Red", hex: "#FF3B30" },
  { name: "Yellow", hex: "#FFD60A" },
  { name: "Blue", hex: "#0A84FF" },
  { name: "Green", hex: "#30D158" },
  { name: "Cyan", hex: "#00E5FF" },
  { name: "Purple", hex: "#BF5AF2" },
];

const BASE_COLORS = [
  { name: "White", hex: "#FFFFFF" },
  { name: "Light Gray", hex: "#E5E7EB" },
  { name: "Black", hex: "#000000" },
];

function isValidTimestampString(val: string): boolean {
  const s = val.trim();
  if (!s) return false;
  if (/^\d+(\.\d+)?$/.test(s)) return parseFloat(s) >= 0;
  const match = s.match(/^(?:(\d+):)?(\d{1,2}):(\d{1,2}(?:\.\d+)?)$/);
  if (!match) return false;
  const mins = Number(match[2]);
  const secs = Number(match[3]);
  return mins < 60 && secs < 60;
}

type ClipDraft = {
  startTime: string; endMode: "timestamp" | "duration"; endTime: string;
  durationValue: number; durationUnit: "sec" | "min";
  verticalStyle: VerticalStyle; verticalZoom: number;
  topBannerEnabled: boolean; topBannerText: string;
  subtitlesEnabled: boolean; subCfg: VerticalSubtitleConfig;
};
const newClip = (): ClipDraft => ({
  startTime: "00:00:00", endMode: "duration", endTime: "00:00:40",
  durationValue: 40, durationUnit: "sec", verticalStyle: "blur_center_zoom", verticalZoom: 1,
  topBannerEnabled: false, topBannerText: "", subtitlesEnabled: false,
  subCfg: { highlight_color: "#FF3B30", base_color: "#FFFFFF", background: "none",
    pop_style: "word_highlight_pop", position: "below_gameplay", words_per_phrase: 3 },
});

function validateClip(clip: ClipDraft, metadata: VideoMetadata | null) {
  const { startTime, endMode, endTime, durationValue, durationUnit } = clip;
    if (!isValidTimestampString(startTime)) {
      return { valid: false, error: "Enter a start time like 01:32:16 (1 hour, 32 minutes, 16 seconds).", startSec: 0, endSec: 0, durSec: 0 };
    }
    const startSec = parseTimestampToSeconds(startTime);
    let endSec = startSec;

    if (endMode === "timestamp") {
      if (!isValidTimestampString(endTime)) {
        return { valid: false, error: "Enter an end time like 01:32:56.", startSec, endSec: 0, durSec: 0 };
      }
      endSec = parseTimestampToSeconds(endTime);
      if (endSec <= startSec) {
        return { valid: false, error: "End time must be later than start time.", startSec, endSec, durSec: 0 };
      }
    } else {
      if (!Number.isFinite(durationValue) || durationValue < 1 || durationValue > 3600) {
        return { valid: false, error: "Choose a length between 1 and 3600 seconds or minutes.", startSec, endSec: 0, durSec: 0 };
      }
      endSec = startSec + durationValue * (durationUnit === "min" ? 60 : 1);
    }

    const durSec = Math.round((endSec - startSec) * 10) / 10;
    if (metadata && metadata.duration > 0) {
      if (startSec >= metadata.duration) {
        return {
          valid: false,
          error: `Start (${formatSeconds(startSec)}) exceeds video duration (${metadata.duration_formatted}).`,
          startSec,
          endSec,
          durSec,
        };
      }
      if (endSec > metadata.duration + 0.5) {
        return {
          valid: false,
          error: `Clip end (${formatSeconds(endSec)}) exceeds video duration (${metadata.duration_formatted}).`,
          startSec,
          endSec,
          durSec,
        };
      }
    }
    return { valid: true, error: null, startSec, endSec, durSec };
}

export function VerticalShortsPanel({
  url,
  onChangeUrl,
  metadata,
  onFetchMetadata,
  metaLoading,
  metaError,
  exportConfig,
  onChangeExportConfig,
  enhancerHealth,
  onUpdateEnhancerHealth,
  presets,
  aiMode,
  transcribeBackend,
  batch,
  batchError,
  onRenderVertical,
}: Props) {
  const [drafts, setDrafts] = useState<ClipDraft[]>(() => Array.from({ length: 10 }, newClip));
  const [clipCount, setClipCount] = useState(1);
  const [fullDownloadApproved, setFullDownloadApproved] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [selectedClip, setSelectedClip] = useState(0);
  const draft = drafts[selectedClip];
  function field<K extends keyof ClipDraft>(key: K): [ClipDraft[K], (value: ClipDraft[K]) => void] {
    return [draft[key], value => setDrafts(prev => prev.map((clip, index) => index === selectedClip ? { ...clip, [key]: value } : clip))];
  }
  const [startTime, setStartTime] = field("startTime");
  const [endMode, setEndMode] = field("endMode");
  const [endTime, setEndTime] = field("endTime");
  const [durationValue, setDurationValue] = field("durationValue");
  const [durationUnit, setDurationUnit] = field("durationUnit");
  const [verticalStyle, setVerticalStyle] = field("verticalStyle");
  const [verticalZoom, setVerticalZoom] = field("verticalZoom");
  const [topBannerEnabled, setTopBannerEnabled] = field("topBannerEnabled");
  const [topBannerText, setTopBannerText] = field("topBannerText");
  const [subtitlesEnabled, setSubtitlesEnabled] = field("subtitlesEnabled");
  const [subCfg, setSubCfg] = field("subCfg");

  // Live timing computation & validation
  const timingInfo = validateClip(draft, metadata);
  const clipChecks = drafts.slice(0, clipCount).map(clip => validateClip(clip, metadata));
  const allValid = clipChecks.every(check => check.valid);

  const isRendering = submitting || batch?.stage === "running";
  const handleRenderClick = async () => {
    if (!allValid || !url.trim() || isRendering) return;
    setSubmitting(true);
    try { await onRenderVertical(drafts.slice(0, clipCount).map(clip => ({
      url: url.trim(), allow_full_download: fullDownloadApproved === url.trim(), start_time: clip.startTime.trim(), end_mode: clip.endMode,
      end_time: clip.endMode === "timestamp" ? clip.endTime.trim() : undefined,
      duration_value: clip.endMode === "duration" ? clip.durationValue : undefined,
      duration_unit: clip.durationUnit, vertical_style: clip.verticalStyle, vertical_zoom: clip.verticalZoom,
      top_banner_enabled: clip.topBannerEnabled, top_banner_text: clip.topBannerText,
      subtitles_enabled: clip.subtitlesEnabled, subtitle_config: clip.subCfg,
      quality_preset: exportConfig.quality_preset, enhancer_mode: exportConfig.enhancer_tier,
      deep_ai_model: exportConfig.deep_ai_model, enable_rife_interpolation: exportConfig.enable_rife_interpolation,
      transcribe_mode: transcribeBackend, ai_mode: aiMode, video_duration: metadata?.duration,
    }))); } finally { setSubmitting(false); }
  };

  // Preview styling helpers
  const previewBgStyle = (() => {
    if (subCfg.background === "dark_translucent") {
      return { backgroundColor: "rgba(0,0,0,0.65)", padding: "6px 14px", borderRadius: "10px" };
    }
    if (subCfg.background === "solid_black") {
      return { backgroundColor: "#000000", padding: "6px 14px", borderRadius: "10px" };
    }
    if (subCfg.background === "solid_white") {
      return { backgroundColor: "#FFFFFF", padding: "6px 14px", borderRadius: "10px" };
    }
    return {
      textShadow: "0 2px 6px rgba(0,0,0,0.95), -2px -2px 0 #000, 2px -2px 0 #000, -2px 2px 0 #000, 2px 2px 0 #000",
    };
  })();

  const previewPositionClass =
    subCfg.position === "center"
      ? "top-1/2 -translate-y-1/2"
      : subCfg.position === "lower_third"
        ? "bottom-4"
        : "bottom-10";

  return (
    <div className="space-y-5">
      <details className="studio-card"><summary className="text-sm font-medium">YouTube download options</summary><div className="mt-3 space-y-3"><p className="studio-help">If a section download fails, a normally available full source can be downloaded once and reused for local trimming. This may use substantial data, time and disk space. Restricted content will not be bypassed.</p><label className="studio-check"><input type="checkbox" checked={fullDownloadApproved === url.trim() && !!url.trim()} disabled={!url.trim() || isRendering} onChange={e => setFullDownloadApproved(e.target.checked ? url.trim() : null)} />I own this video or have permission, and approve full-video fallback for clips from this link if section downloading fails.</label>{batch?.clips.some(c => c.full_download_available) && <p className="text-sm text-amber-200">A section failed. You can approve this fallback and create the clips again, or edit your original file in Manual Editor.</p>}</div></details>
      <div className="rounded-xl border border-rose-500/25 bg-rose-500/5 p-5">
        <h2 className="text-xl font-bold">Turn your video into shorts</h2>
        <p className="mt-1 text-sm text-slate-400">Add a link, choose up to 10 clips, and set the times for each. Download them separately or together in one ZIP.</p>
      </div>
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
      {/* Left Column: Source, Timing & Framing */}
      <div className="space-y-5 xl:col-span-5">
        <LivestreamPanel
          url={url}
          onChangeUrl={onChangeUrl}
          metadata={metadata}
          onFetchMetadata={onFetchMetadata}
          loading={metaLoading}
          error={metaError}
        />

        <section className="rounded-xl border border-slate-800 bg-[#0e121b] p-4 space-y-3">
          <label className="flex items-center justify-between gap-3 text-sm font-semibold">
            2. How many clips would you like?
            <select aria-label="Number of clips" disabled={isRendering} value={clipCount} onChange={e => {
              const count = Number(e.target.value); setClipCount(count); setSelectedClip(i => Math.min(i, count - 1));
            }} className="rounded-lg bg-slate-800 p-2">
              {Array.from({ length: 10 }, (_, i) => <option key={i} value={i + 1}>{i + 1} {i === 0 ? "clip" : "clips"}</option>)}
            </select>
          </label>
          <p className="text-xs text-slate-400">Select a clip below to change its times, layout, and subtitles. Changes apply only to that clip.</p>
          <div className="flex flex-wrap gap-2" role="group" aria-label="Choose a clip to edit">
            {drafts.slice(0, clipCount).map((clip, i) => <button type="button" key={i} aria-pressed={i === selectedClip}
              onClick={() => setSelectedClip(i)} className={`rounded-lg border px-3 py-2 text-left text-sm ${i === selectedClip ? "border-rose-400 bg-rose-500/20" : "border-slate-700 bg-slate-900"}`}>
              <span className="block font-semibold">Clip {i + 1}{!clipChecks[i].valid ? " - Check time" : ""}</span>
              <span className="mt-1 block text-xs text-slate-400">{clip.startTime} to {clipChecks[i].valid ? formatSeconds(clipChecks[i].endSec) : "?"}</span>
              <span className="mt-1 block text-xs text-slate-400">{clip.subtitlesEnabled ? "Subtitles on" : "No subtitles"}</span>
            </button>)}
          </div>
          <p className="text-sm text-rose-200">Editing Clip {selectedClip + 1}</p>
        </section>
        <fieldset disabled={isRendering} className="space-y-5 disabled:opacity-60">
        {/* Card 2: Clip Timing (No Prompt Needed) */}
        <section className="rounded-xl border border-slate-800/90 bg-[#0e121b] p-4 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Clock className="h-4 w-4 text-amber-400" />
              <h2 className="text-sm font-semibold text-white">
                Clip times
              </h2>
            </div>
            <span className="rounded-full bg-amber-500/10 px-2 py-0.5 text-[10px] font-semibold text-amber-300">
              Times from the original video
            </span>
          </div>

          <div className="space-y-3">
            <div>
              <label className="mb-1 block text-[11px] font-medium text-slate-400">
                Start time (hours:minutes:seconds)
              </label>
              <input
                type="text"
                value={startTime}
                onChange={(e) => setStartTime(e.target.value)}
                placeholder="01:32:16"
                className="w-full rounded-lg border border-slate-800 bg-[#121622] px-3 py-2 font-mono text-sm text-white outline-none focus:border-amber-500"
              />
            </div>

            {/* End Mode Toggle */}
            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label className="text-[11px] font-medium text-slate-400">
                  How should this clip end?
                </label>
                <div className="flex rounded-lg border border-slate-800 bg-[#121622] p-0.5">
                  <button
                    type="button"
                    onClick={() => setEndMode("timestamp")}
                    className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition ${
                      endMode === "timestamp"
                        ? "bg-amber-500 text-slate-950"
                        : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    Choose end time
                  </button>
                  <button
                    type="button"
                    onClick={() => setEndMode("duration")}
                    className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition ${
                      endMode === "duration"
                        ? "bg-amber-500 text-slate-950"
                        : "text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    Choose a length
                  </button>
                </div>
              </div>

              {endMode === "timestamp" ? (
                <input
                  type="text"
                  value={endTime}
                  onChange={(e) => setEndTime(e.target.value)}
                  placeholder="01:32:56"
                  className="w-full rounded-lg border border-slate-800 bg-[#121622] px-3 py-2 font-mono text-sm text-white outline-none focus:border-amber-500"
                />
              ) : (
                <div className="flex gap-2">
                  <input
                    type="number"
                    min={1}
                    max={3600}
                    step={1}
                    value={durationValue}
                    onChange={(e) => setDurationValue(Number(e.target.value) || 0)}
                    className="flex-1 rounded-lg border border-slate-800 bg-[#121622] px-3 py-2 font-mono text-sm text-white outline-none focus:border-amber-500"
                  />
                  <div className="flex rounded-lg border border-slate-800 bg-[#121622] p-0.5">
                    <button
                      type="button"
                      onClick={() => setDurationUnit("sec")}
                      className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                        durationUnit === "sec"
                          ? "bg-slate-700 text-white"
                          : "text-slate-400 hover:text-slate-200"
                      }`}
                    >
                      seconds
                    </button>
                    <button
                      type="button"
                      onClick={() => setDurationUnit("min")}
                      className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                        durationUnit === "min"
                          ? "bg-slate-700 text-white"
                          : "text-slate-400 hover:text-slate-200"
                      }`}
                    >
                      minutes
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Live Summary / Validation Badge */}
            {timingInfo.valid ? (
              <div className="flex items-center justify-between rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-200">
                <span className="font-mono font-semibold">
                  Clip: {formatSeconds(timingInfo.startSec)} → {formatSeconds(timingInfo.endSec)}
                </span>
                <span className="rounded bg-emerald-500/20 px-2 py-0.5 font-mono text-[11px] font-bold text-emerald-300">
                  {timingInfo.durSec}s
                </span>
              </div>
            ) : (
              <div className="flex items-center gap-2 rounded-lg border border-rose-500/35 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
                <span>{timingInfo.error}</span>
              </div>
            )}
          </div>
        </section>

        {/* Card 3: Vertical Framing & Optional Top Banner */}
        <section className="rounded-xl border border-slate-800/90 bg-[#0e121b] p-4 shadow-sm">
          <div className="mb-3 flex items-center gap-2">
            <Crop className="h-4 w-4 text-rose-400" />
            <h2 className="text-sm font-semibold text-white">
              Video layout & title
            </h2>
          </div>

          <div className="space-y-3.5">
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => setVerticalStyle("blur_center_zoom")}
                className={`rounded-lg border p-2.5 text-left transition ${
                  verticalStyle === "blur_center_zoom"
                    ? "border-rose-400 bg-rose-500/15 text-white"
                    : "border-slate-800 bg-[#121622] text-slate-300 hover:border-slate-700"
                }`}
              >
                <div className="text-xs font-semibold">Blurred background</div>
                <div className="mt-0.5 text-[10px] text-slate-400">
                  Show the video over a soft blurred background
                </div>
              </button>
              <button
                type="button"
                onClick={() => setVerticalStyle("full_vertical_crop")}
                className={`rounded-lg border p-2.5 text-left transition ${
                  verticalStyle === "full_vertical_crop"
                    ? "border-rose-400 bg-rose-500/15 text-white"
                    : "border-slate-800 bg-[#121622] text-slate-300 hover:border-slate-700"
                }`}
              >
                <div className="text-xs font-semibold">Fill the screen</div>
                <div className="mt-0.5 text-[10px] text-slate-400">
                  Crop the sides to fill a phone screen
                </div>
              </button>
            </div>

            {/* Center Zoom Slider */}
            <div>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="text-slate-400">Center Zoom</span>
                <span className="font-mono font-bold text-rose-300">
                  {verticalZoom.toFixed(2)}x
                </span>
              </div>
              <input
                type="range"
                min="1.0"
                max="2.0"
                step="0.05"
                value={verticalZoom}
                onChange={(e) => setVerticalZoom(Number(e.target.value))}
                className="w-full accent-rose-500"
              />
              <div className="mt-0.5 flex justify-between text-[10px] text-slate-500">
                <span>1.0x Wide</span>
                <span>1.5x Gameplay</span>
                <span>2.0x Tight</span>
              </div>
            </div>

            {/* Top Header Banner Toggle */}
            <div className="rounded-lg border border-slate-800 bg-[#121622] p-3">
              <label className="flex cursor-pointer items-center justify-between">
                <span className="flex items-center gap-2 text-xs font-semibold text-white">
                  <Type className="h-3.5 w-3.5 text-slate-300" />
                  Add a title at the top
                </span>
                <input
                  type="checkbox"
                  checked={topBannerEnabled}
                  onChange={(e) => setTopBannerEnabled(e.target.checked)}
                  className="h-4 w-4 accent-rose-500"
                />
              </label>

              {topBannerEnabled ? (
                <div className="mt-2.5 space-y-2">
                  <input
                    type="text"
                    value={topBannerText}
                    onChange={(e) => setTopBannerText(e.target.value)}
                    placeholder="Add a short title"
                    maxLength={48}
                    className="w-full rounded-md border border-slate-700 bg-[#0b0e15] px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-white outline-none focus:border-rose-400"
                  />
                  {topBannerText.trim() ? (
                    <div className="flex justify-center rounded-md bg-slate-950/70 py-2">
                      <span className="rounded-lg bg-white px-3.5 py-1 text-xs font-black uppercase tracking-tight text-black shadow">
                        {topBannerText.trim()}
                      </span>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>
          </div>
        </section>
        </fieldset>
      </div>

      {/* Right Column: Pop-Up Subtitles, Quality, Render CTA & Vertical Player */}
      <div className="space-y-5 xl:col-span-7">
        <fieldset disabled={isRendering} className="disabled:opacity-60">
        {/* Card 4: Pop-Up Subtitles Section */}
        <section className="rounded-xl border border-slate-800/90 bg-[#0e121b] p-4 shadow-sm">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Captions className="h-4 w-4 text-violet-400" />
              <div>
                <h2 className="text-sm font-semibold text-white">
                  Subtitles for this clip
                </h2>
                <p className="text-[11px] text-slate-400">
                  Off by default — toggle ON to transcribe clip and burn animated captions
                </p>
              </div>
            </div>

            <button
              type="button"
              aria-label={`Add subtitles to Clip ${selectedClip + 1}`}
              role="switch"
              aria-checked={subtitlesEnabled}
              onClick={() => setSubtitlesEnabled(!subtitlesEnabled)}
              className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full transition ${
                subtitlesEnabled ? "bg-violet-600" : "bg-slate-700"
              }`}
            >
              <span
                className={`inline-block h-4 w-4 transform rounded-full bg-white transition ${
                  subtitlesEnabled ? "translate-x-6" : "translate-x-1"
                }`}
              />
            </button>
          </div>

          {subtitlesEnabled ? (
            <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-12 border-t border-slate-800/80 pt-4">
              {/* Controls */}
              <div className="space-y-3.5 lg:col-span-7">
                {/* Active Word Highlight Color */}
                <div>
                  <label className="mb-1.5 block text-[11px] font-medium text-slate-400">
                    Active Word Highlight Color
                  </label>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {HIGHLIGHT_COLORS.map((c) => (
                      <button
                        key={c.hex}
                        type="button"
                        onClick={() =>
                          setSubCfg({ ...subCfg, highlight_color: c.hex })
                        }
                        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                          subCfg.highlight_color.toUpperCase() === c.hex
                            ? "border-white bg-slate-800 text-white"
                            : "border-slate-800 bg-[#121622] text-slate-300 hover:border-slate-600"
                        }`}
                      >
                        <span
                          className="h-3 w-3 rounded-full"
                          style={{ backgroundColor: c.hex }}
                        />
                        {c.name}
                      </button>
                    ))}
                    <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-slate-700 bg-[#121622] px-2.5 py-1 text-[11px] text-slate-300">
                      <input
                        type="color"
                        value={subCfg.highlight_color}
                        onChange={(e) =>
                          setSubCfg({
                            ...subCfg,
                            highlight_color: e.target.value.toUpperCase(),
                          })
                        }
                        className="h-4 w-4 cursor-pointer rounded border-0 bg-transparent p-0"
                      />
                      Custom
                    </label>
                  </div>
                </div>

                {/* Base Text Color */}
                <div>
                  <label className="mb-1.5 block text-[11px] font-medium text-slate-400">
                    Base Text Color
                  </label>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {BASE_COLORS.map((c) => (
                      <button
                        key={c.hex}
                        type="button"
                        onClick={() =>
                          setSubCfg({ ...subCfg, base_color: c.hex })
                        }
                        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                          subCfg.base_color.toUpperCase() === c.hex
                            ? "border-white bg-slate-800 text-white"
                            : "border-slate-800 bg-[#121622] text-slate-300 hover:border-slate-600"
                        }`}
                      >
                        <span
                          className="h-3 w-3 rounded-full border border-slate-600"
                          style={{ backgroundColor: c.hex }}
                        />
                        {c.name}
                      </button>
                    ))}
                    <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-full border border-slate-700 bg-[#121622] px-2.5 py-1 text-[11px] text-slate-300">
                      <input
                        type="color"
                        value={subCfg.base_color}
                        onChange={(e) =>
                          setSubCfg({
                            ...subCfg,
                            base_color: e.target.value.toUpperCase(),
                          })
                        }
                        className="h-4 w-4 cursor-pointer rounded border-0 bg-transparent p-0"
                      />
                      Custom
                    </label>
                  </div>
                </div>

                {/* Subtitle Background & Pop-Up Style */}
                <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-[11px] font-medium text-slate-400">
                      Subtitle Background
                    </label>
                    <select
                      value={subCfg.background}
                      onChange={(e) =>
                        setSubCfg({
                          ...subCfg,
                          background: e.target.value as VerticalSubtitleBackground,
                        })
                      }
                      className="w-full rounded-lg border border-slate-700 bg-[#121622] px-2.5 py-1.5 text-xs text-slate-100 outline-none focus:border-violet-500"
                    >
                      <option value="none">None (Outline + Shadow)</option>
                      <option value="dark_translucent">Dark Translucent Box</option>
                      <option value="solid_black">Solid Black Box</option>
                      <option value="solid_white">Solid White Box</option>
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block text-[11px] font-medium text-slate-400">
                      Pop-Up Style
                    </label>
                    <select
                      value={subCfg.pop_style}
                      onChange={(e) =>
                        setSubCfg({
                          ...subCfg,
                          pop_style: e.target.value as VerticalSubtitlePopStyle,
                        })
                      }
                      className="w-full rounded-lg border border-slate-700 bg-[#121622] px-2.5 py-1.5 text-xs text-slate-100 outline-none focus:border-violet-500"
                    >
                      <option value="word_highlight_pop">
                        Word Highlight Pop (2–4 words)
                      </option>
                      <option value="single_word_pop">
                        Show one word at a time
                      </option>
                    </select>
                  </div>
                </div>

                {/* Vertical Position */}
                <div>
                  <label className="mb-1.5 block text-[11px] font-medium text-slate-400">
                    Vertical Position
                  </label>
                  <div className="grid grid-cols-3 gap-2">
                    {(
                      [
                        { id: "below_gameplay", label: "Below video" },
                        { id: "center", label: "Center" },
                        { id: "lower_third", label: "Near bottom" },
                      ] as { id: VerticalSubtitlePosition; label: string }[]
                    ).map((pos) => (
                      <button
                        key={pos.id}
                        type="button"
                        onClick={() => setSubCfg({ ...subCfg, position: pos.id })}
                        className={`rounded-lg border px-2 py-1.5 text-[11px] font-semibold transition ${
                          subCfg.position === pos.id
                            ? "border-violet-400 bg-violet-500/15 text-white"
                            : "border-slate-800 bg-[#121622] text-slate-400 hover:text-slate-200"
                        }`}
                      >
                        {pos.label}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* Subtitle style example Box */}
              <div className="flex flex-col lg:col-span-5">
                <div className="mb-1.5 flex items-center justify-between text-[11px] text-slate-400">
                  <span className="inline-flex items-center gap-1 font-medium">
                    <Sparkles className="h-3 w-3 text-violet-400" />
                    Subtitle style example
                  </span>
                  <span className="font-mono text-[10px]">Phone video</span>
                </div>
                <div className="relative flex-1 min-h-[230px] overflow-hidden rounded-xl border border-slate-800 bg-gradient-to-b from-slate-900 via-indigo-950/60 to-slate-950">
                  {/* Mock top banner if enabled */}
                  {topBannerEnabled && topBannerText.trim() ? (
                    <div className="absolute top-4 left-1/2 -translate-x-1/2 whitespace-nowrap rounded bg-white px-2.5 py-0.5 text-[9px] font-black uppercase text-black shadow">
                      {topBannerText.trim()}
                    </div>
                  ) : null}

                  {/* Mock centered 16:9 gameplay region */}
                  <div className="absolute top-1/2 left-0 right-0 h-24 -translate-y-1/2 border-y border-white/10 bg-slate-800/40 flex items-center justify-center text-[10px] tracking-widest text-slate-500 uppercase">
                    16:9 Gameplay ({verticalZoom.toFixed(1)}x)
                  </div>

                  {/* Live Subtitle Sample */}
                  <div
                    className={`absolute left-2 right-2 flex justify-center text-center ${previewPositionClass}`}
                  >
                    <div
                      style={previewBgStyle}
                      className="inline-flex items-baseline gap-1.5 font-black uppercase tracking-tight text-lg leading-none select-none"
                    >
                      {subCfg.pop_style === "word_highlight_pop" ? (
                        <>
                          <span style={{ color: subCfg.base_color }}>WHAT&apos;S</span>
                          <span
                            style={{ color: subCfg.highlight_color }}
                            className="inline-block scale-110 transition-transform"
                          >
                            WRONG?
                          </span>
                        </>
                      ) : (
                        <span
                          style={{ color: subCfg.highlight_color }}
                          className="inline-block scale-110"
                        >
                          WRONG?
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          ) : null}
        </section>

        </fieldset>
        <details className="rounded-xl border border-slate-800 p-3">
          <summary className="cursor-pointer text-sm font-semibold">Video quality for all clips (optional)</summary>
        {/* Card 5: Shared Export Quality & AI Enhancement */}
        <ExportQualityPanel
          exportConfig={exportConfig}
          onChangeExportConfig={onChangeExportConfig}
          enhancerHealth={enhancerHealth}
          onUpdateEnhancerHealth={onUpdateEnhancerHealth}
          presets={presets}
          editPlan={null}
          orientation="vertical"
          clipDurationOverride={clipChecks.reduce((total, check) => total + (check.valid ? check.durSec : 0), 0)}
        />

        </details>
        {!allValid && <p role="alert" className="text-sm text-rose-300">Check the times for {clipChecks.flatMap((check, i) => check.valid ? [] : [`Clip ${i + 1}`]).join(", ")} before creating your shorts.</p>}
        {/* Primary CTA Button */}
        <div className="flex items-center justify-between gap-3 rounded-xl border border-slate-800/90 bg-[#0e121b] px-4 py-3">
          <div className="text-xs text-slate-400">
            Skips AI prompt parsing — goes straight to{" "}
            <span className="font-semibold text-slate-200">
              9:16 Vertical Render
            </span>
          </div>
          <button
            type="button"
            disabled={!url.trim() || !allValid || isRendering}
            onClick={() => void handleRenderClick()}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-rose-500 via-fuchsia-500 to-amber-500 px-5 py-2.5 text-xs font-extrabold text-white shadow-lg shadow-rose-500/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Play className="h-4 w-4 fill-current" />
            {isRendering ? "Creating your clips…" : `Create ${clipCount === 1 ? "short" : `${clipCount} shorts`}`}
          </button>
        </div>

        {/* Real-Time Progress & Vertical 9:16 Output Player */}
        {batchError && <p role="alert" className="rounded-lg bg-rose-500/10 p-3 text-sm text-rose-300">{batchError}</p>}
        {batch && <section className="space-y-4" aria-label="Your finished clips">
          <div className="rounded-xl border border-slate-800 bg-[#0e121b] p-4 space-y-3">
            <h2 className="font-semibold">Your clips • {batch.clips.filter(clip => clip.stage === "ready").length} of {batch.clips.length} ready</h2>
            {batch.stage === "running" && <p className="text-sm text-slate-400">Creating clips one at a time. Each video can be downloaded as soon as it is ready.</p>}
            {batch.error && <p role="alert" className="text-sm text-rose-300">{batch.error}</p>}
            {batch.download_url && <a href={batch.download_url} download className="inline-block rounded-lg bg-emerald-500 px-4 py-2 text-sm font-bold text-slate-950">Download {batch.stage === "ready" ? "all clips" : "finished clips"} (ZIP)</a>}
          </div>
          {batch.clips.map((clip, i) => <div key={clip.job_id}>
            <h3 className="mb-2 text-sm font-semibold">Clip {i + 1}</h3>
            {clip.stage === "queued" ? <p className="rounded-lg border border-slate-800 p-4 text-sm text-slate-400">Waiting — this clip will start automatically.</p> : <RenderExportPanel job={clip} orientation="vertical" />}
          </div>)}
        </section>}
      </div>
      </div>
    </div>
  );
}
