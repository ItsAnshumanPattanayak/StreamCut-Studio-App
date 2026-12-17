import { useState } from "react";
import {
  AlertTriangle,
  Captions,
  Code2,
  Gauge,
  Layers,
  Play,
  Plus,
  Scissors,
  Sparkles,
  Trash2,
  Volume2,
  ZoomIn,
} from "lucide-react";
import type {
  EditPlan,
  MediaAsset,
  OverlayPosition,
  SubtitleStyle,
  TransitionType,
} from "../types";
import { TimelineVisualizer } from "./TimelineVisualizer";

interface Props {
  plan: EditPlan;
  onChangePlan: (plan: EditPlan) => void;
  assets: MediaAsset[];
  warnings: string[];
  onRender: () => Promise<void>;
  renderingDisabled: boolean;
}

const SUBTITLE_STYLES: { id: SubtitleStyle; label: string; badge: string }[] = [
  { id: "gaming_pop", label: "Gaming Pop", badge: "Bold pop-in + yellow" },
  {
    id: "karaoke_highlight",
    label: "Karaoke Highlight",
    badge: "Active word green/yellow",
  },
  { id: "neon_glow", label: "Neon Glow", badge: "Cyan/magenta centered" },
  { id: "minimal_clean", label: "Minimal Clean", badge: "Dark pill sans-serif" },
];

export function EditPlanPreview({
  plan,
  onChangePlan,
  assets,
  warnings,
  onRender,
  renderingDisabled,
}: Props) {
  const [showJson, setShowJson] = useState(false);
  const [jsonDraft, setJsonDraft] = useState("");
  const [jsonError, setJsonError] = useState<string | null>(null);

  const toggleJson = () => {
    if (!showJson) {
      setJsonDraft(JSON.stringify(plan, null, 2));
      setJsonError(null);
    }
    setShowJson(!showJson);
  };

  const applyJsonDraft = () => {
    try {
      const parsed = JSON.parse(jsonDraft) as EditPlan;
      if (!parsed.trim_range?.start || !parsed.trim_range?.end) {
        throw new Error("trim_range.start and trim_range.end are required");
      }
      onChangePlan(parsed);
      setJsonError(null);
      setShowJson(false);
    } catch (e) {
      setJsonError(e instanceof Error ? e.message : "Invalid JSON");
    }
  };

  const tagOptions = assets.map((a) => a.tag);

  return (
    <section className="rounded-xl border border-slate-800/90 bg-[#0e121b] p-4 shadow-sm">
      {/* Header + Render CTA */}
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-amber-400" />
            <h2 className="text-sm font-semibold text-white">
              3. Review & create your video
            </h2>
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            Check your selection, then click Create video. Extra editing tools are optional.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={toggleJson}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-[#121622] px-3 py-2 text-xs font-medium text-slate-300 hover:text-white"
          >
            <Code2 className="h-3.5 w-3.5" />
            {showJson ? "Card View" : "Advanced: JSON"}
          </button>
          <button
            type="button"
            disabled={renderingDisabled}
            onClick={() => void onRender()}
            className="inline-flex items-center gap-2 rounded-lg bg-gradient-to-r from-emerald-500 to-teal-500 px-4 py-2 text-xs font-bold text-slate-950 shadow-lg shadow-emerald-500/20 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5 fill-current" />
            Create video
          </button>
        </div>
      </div>

      {warnings.length > 0 ? (
        <div className="mb-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-2.5 text-xs text-amber-200">
          <div className="flex items-center gap-1.5 font-semibold">
            <AlertTriangle className="h-3.5 w-3.5 text-amber-400" />
            Heads-up
          </div>
          <ul className="mt-1 list-disc pl-5 space-y-0.5">
            {warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </div>
      ) : null}

      <div className="mb-4 rounded-lg bg-violet-500/10 p-3 text-sm text-violet-200">
        <strong>{plan.title}</strong><p className="mt-1">{plan.trim_range.start} to {plan.trim_range.end} • {plan.subtitle_windows.length ? "Subtitles included" : "No subtitles"}</p>
      </div>
      <div className="mb-4">
        <TimelineVisualizer plan={plan} />
      </div>

      {showJson ? (
        <div className="space-y-2">
          <textarea
            rows={18}
            value={jsonDraft}
            onChange={(e) => setJsonDraft(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-[#090b10] p-3 font-mono text-xs text-emerald-300 outline-none focus:border-violet-500"
          />
          {jsonError ? (
            <p className="text-xs text-rose-400">{jsonError}</p>
          ) : null}
          <div className="flex justify-end">
            <button
              type="button"
              onClick={applyJsonDraft}
              className="rounded-lg bg-violet-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-violet-500"
            >
              Apply JSON Changes
            </button>
          </div>
        </div>
      ) : (
        <details>
          <summary className="mb-3 cursor-pointer text-sm text-slate-300">Adjust times, subtitles, pictures, and effects (optional)</summary>
        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
          {/* Card 1: Start, end & fades */}
          <div className="rounded-xl border border-slate-800 bg-[#121622] p-3.5">
            <div className="mb-2.5 flex items-center gap-2 text-xs font-semibold text-white">
              <Scissors className="h-3.5 w-3.5 text-violet-400" />
              Start, end & fades
            </div>
            <div className="space-y-2.5">
              <div>
                <label className="mb-1 block text-[11px] text-slate-400">
                  Video name
                </label>
                <input
                  type="text"
                  value={plan.title}
                  onChange={(e) =>
                    onChangePlan({ ...plan, title: e.target.value })
                  }
                  className="w-full rounded-md border border-slate-700/80 bg-[#0b0e15] px-2.5 py-1.5 text-xs text-slate-100 outline-none focus:border-violet-500"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-[11px] text-slate-400">
                    Start (HH:MM:SS)
                  </label>
                  <input
                    type="text"
                    value={plan.trim_range.start}
                    onChange={(e) =>
                      onChangePlan({
                        ...plan,
                        trim_range: { ...plan.trim_range, start: e.target.value },
                      })
                    }
                    className="w-full rounded-md border border-slate-700/80 bg-[#0b0e15] px-2.5 py-1.5 font-mono text-xs text-slate-100 outline-none focus:border-violet-500"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-slate-400">
                    End (HH:MM:SS)
                  </label>
                  <input
                    type="text"
                    value={plan.trim_range.end}
                    onChange={(e) =>
                      onChangePlan({
                        ...plan,
                        trim_range: { ...plan.trim_range, end: e.target.value },
                      })
                    }
                    className="w-full rounded-md border border-slate-700/80 bg-[#0b0e15] px-2.5 py-1.5 font-mono text-xs text-slate-100 outline-none focus:border-violet-500"
                  />
                </div>
              </div>
              <div className="grid grid-cols-3 gap-2 pt-1">
                <div>
                  <label className="mb-1 block text-[10px] text-slate-400">
                    Fade In (s)
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="5"
                    value={plan.fade_config.fade_in_duration}
                    onChange={(e) =>
                      onChangePlan({
                        ...plan,
                        fade_config: {
                          ...plan.fade_config,
                          fade_in_duration: Number(e.target.value) || 0,
                        },
                      })
                    }
                    className="w-full rounded-md border border-slate-700/80 bg-[#0b0e15] px-2 py-1 text-xs text-slate-100"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[10px] text-slate-400">
                    Fade Out (s)
                  </label>
                  <input
                    type="number"
                    step="0.1"
                    min="0"
                    max="5"
                    value={plan.fade_config.fade_out_duration}
                    onChange={(e) =>
                      onChangePlan({
                        ...plan,
                        fade_config: {
                          ...plan.fade_config,
                          fade_out_duration: Number(e.target.value) || 0,
                        },
                      })
                    }
                    className="w-full rounded-md border border-slate-700/80 bg-[#0b0e15] px-2 py-1 text-xs text-slate-100"
                  />
                </div>
                <label className="flex cursor-pointer items-end gap-1.5 pb-1 text-[11px] text-slate-300">
                  <input
                    type="checkbox"
                    checked={plan.fade_config.crossfade_cuts}
                    onChange={(e) =>
                      onChangePlan({
                        ...plan,
                        fade_config: {
                          ...plan.fade_config,
                          crossfade_cuts: e.target.checked,
                        },
                      })
                    }
                    className="accent-violet-500"
                  />
                  Blend between clips
                </label>
              </div>
            </div>
          </div>

          {/* Card 2: Cut / Remove Dead Air Gaps */}
          <div className="rounded-xl border border-slate-800 bg-[#121622] p-3.5">
            <div className="mb-2.5 flex items-center justify-between">
              <span className="flex items-center gap-2 text-xs font-semibold text-white">
                <Scissors className="h-3.5 w-3.5 text-rose-400" />
                Cut / Remove Gaps ({plan.cut_segments.length})
              </span>
              <button
                type="button"
                onClick={() =>
                  onChangePlan({
                    ...plan,
                    cut_segments: [
                      ...plan.cut_segments,
                      { start: plan.trim_range.start, end: plan.trim_range.start, reason: "Dead air" },
                    ],
                  })
                }
                className="inline-flex items-center gap-1 rounded bg-slate-800 px-2 py-1 text-[11px] text-slate-200 hover:bg-slate-700"
              >
                <Plus className="h-3 w-3" /> Add Cut
              </button>
            </div>
            {plan.cut_segments.length === 0 ? (
              <p className="py-4 text-center text-xs text-slate-500">
                No middle cut gaps. Entire trim range will be kept.
              </p>
            ) : (
              <div className="space-y-2 max-h-40 overflow-y-auto pr-1">
                {plan.cut_segments.map((cut, idx) => (
                  <div
                    key={idx}
                    className="flex items-center gap-2 rounded-lg border border-slate-800 bg-[#0b0e15] p-2"
                  >
                    <input
                      type="text"
                      value={cut.start}
                      onChange={(e) => {
                        const next = [...plan.cut_segments];
                        next[idx] = { ...cut, start: e.target.value };
                        onChangePlan({ ...plan, cut_segments: next });
                      }}
                      className="w-24 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-xs text-slate-100"
                    />
                    <span className="text-xs text-slate-500">→</span>
                    <input
                      type="text"
                      value={cut.end}
                      onChange={(e) => {
                        const next = [...plan.cut_segments];
                        next[idx] = { ...cut, end: e.target.value };
                        onChangePlan({ ...plan, cut_segments: next });
                      }}
                      className="w-24 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-xs text-slate-100"
                    />
                    <input
                      type="text"
                      value={cut.reason ?? ""}
                      placeholder="Reason"
                      onChange={(e) => {
                        const next = [...plan.cut_segments];
                        next[idx] = { ...cut, reason: e.target.value };
                        onChangePlan({ ...plan, cut_segments: next });
                      }}
                      className="min-w-0 flex-1 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-slate-300"
                    />
                    <button
                      type="button"
                      onClick={() =>
                        onChangePlan({
                          ...plan,
                          cut_segments: plan.cut_segments.filter((_, i) => i !== idx),
                        })
                      }
                      className="text-slate-500 hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Card 3: Subtitle Windows & Style Selector */}
          <div className="rounded-xl border border-slate-800 bg-[#121622] p-3.5 lg:col-span-2">
            <div className="mb-2.5 flex items-center justify-between">
              <span className="flex items-center gap-2 text-xs font-semibold text-white">
                <Captions className="h-3.5 w-3.5 text-amber-400" />
                Subtitles ({plan.subtitle_windows.length})
              </span>
              <button
                type="button"
                onClick={() =>
                  onChangePlan({
                    ...plan,
                    subtitle_windows: [
                      ...plan.subtitle_windows,
                      {
                        start: plan.trim_range.start,
                        end: plan.trim_range.end,
                        style: "gaming_pop",
                        words_per_line: 3,
                        font_size: 64,
                      },
                    ],
                  })
                }
                className="inline-flex items-center gap-1 rounded bg-amber-500/15 px-2.5 py-1 text-[11px] font-medium text-amber-300 hover:bg-amber-500/25"
              >
                <Plus className="h-3 w-3" /> Add subtitle section
              </button>
            </div>

            {plan.subtitle_windows.length === 0 ? (
              <p className="py-3 text-center text-xs text-slate-500">
                No subtitle windows scheduled. Only requested windows are transcribed.
              </p>
            ) : (
              <div className="space-y-2">
                {plan.subtitle_windows.map((sub, idx) => (
                  <div
                    key={idx}
                    className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-800 bg-[#0b0e15] p-2.5"
                  >
                    <input
                      type="text"
                      value={sub.start}
                      onChange={(e) => {
                        const next = [...plan.subtitle_windows];
                        next[idx] = { ...sub, start: e.target.value };
                        onChangePlan({ ...plan, subtitle_windows: next });
                      }}
                      className="w-24 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-xs text-slate-100"
                    />
                    <span className="text-xs text-slate-500">→</span>
                    <input
                      type="text"
                      value={sub.end}
                      onChange={(e) => {
                        const next = [...plan.subtitle_windows];
                        next[idx] = { ...sub, end: e.target.value };
                        onChangePlan({ ...plan, subtitle_windows: next });
                      }}
                      className="w-24 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-xs text-slate-100"
                    />
                    <select
                      value={sub.style}
                      onChange={(e) => {
                        const next = [...plan.subtitle_windows];
                        next[idx] = {
                          ...sub,
                          style: e.target.value as SubtitleStyle,
                        };
                        onChangePlan({ ...plan, subtitle_windows: next });
                      }}
                      className="rounded border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs text-amber-300"
                    >
                      {SUBTITLE_STYLES.map((st) => (
                        <option key={st.id} value={st.id}>
                          {st.label} — {st.badge}
                        </option>
                      ))}
                    </select>
                    <label className="flex items-center gap-1 text-[11px] text-slate-400">
                      Words/line:
                      <input
                        type="number"
                        min={1}
                        max={8}
                        value={sub.words_per_line}
                        onChange={(e) => {
                          const next = [...plan.subtitle_windows];
                          next[idx] = {
                            ...sub,
                            words_per_line: Number(e.target.value) || 3,
                          };
                          onChangePlan({ ...plan, subtitle_windows: next });
                        }}
                        className="w-12 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 text-xs text-slate-100"
                      />
                    </label>
                    <button
                      type="button"
                      onClick={() =>
                        onChangePlan({
                          ...plan,
                          subtitle_windows: plan.subtitle_windows.filter(
                            (_, i) => i !== idx
                          ),
                        })
                      }
                      className="ml-auto text-slate-500 hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Card 4: Meme Split Inserts & Pictures & sounds */}
          <div className="rounded-xl border border-slate-800 bg-[#121622] p-3.5 lg:col-span-2">
            <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
              <span className="flex items-center gap-2 text-xs font-semibold text-white">
                <Layers className="h-3.5 w-3.5 text-emerald-400" />
                Inserted clips ({plan.meme_insertions.length}) & Pictures & sounds ({plan.overlays.length})
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() =>
                    onChangePlan({
                      ...plan,
                      meme_insertions: [
                        ...plan.meme_insertions,
                        {
                          timestamp: plan.trim_range.start,
                          asset_tag: tagOptions[0] ?? "@meme1",
                          transition: "none",
                          transition_duration: 0.4,
                        },
                      ],
                    })
                  }
                  className="inline-flex items-center gap-1 rounded bg-emerald-500/15 px-2.5 py-1 text-[11px] font-medium text-emerald-300 hover:bg-emerald-500/25"
                >
                  <Plus className="h-3 w-3" /> Insert a clip
                </button>
                <button
                  type="button"
                  onClick={() =>
                    onChangePlan({
                      ...plan,
                      overlays: [
                        ...plan.overlays,
                        {
                          start: plan.trim_range.start,
                          duration: 3.0,
                          asset_tag: tagOptions[0] ?? "@meme1",
                          position: "top-right",
                          scale: 0.28,
                          chromakey: false,
                          chromakey_color: "0x00FF00",
                          chromakey_similarity: 0.25,
                          chromakey_blend: 0.08,
                        },
                      ],
                    })
                  }
                  className="inline-flex items-center gap-1 rounded bg-teal-500/15 px-2.5 py-1 text-[11px] font-medium text-teal-300 hover:bg-teal-500/25"
                >
                  <Plus className="h-3 w-3" /> Add picture or sound
                </button>
              </div>
            </div>

            <div className="space-y-2">
              {plan.meme_insertions.map((ins, idx) => (
                <div
                  key={`ins-${idx}`}
                  className="flex flex-wrap items-center gap-2 rounded-lg border border-emerald-500/20 bg-[#0b0e15] p-2"
                >
                  <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-300">
                    SPLIT INSERT
                  </span>
                  <input
                    type="text"
                    value={ins.timestamp}
                    onChange={(e) => {
                      const next = [...plan.meme_insertions];
                      next[idx] = { ...ins, timestamp: e.target.value };
                      onChangePlan({ ...plan, meme_insertions: next });
                    }}
                    className="w-24 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-xs text-slate-100"
                  />
                  <input
                    list="media-tag-options"
                    value={ins.asset_tag}
                    onChange={(e) => {
                      const next = [...plan.meme_insertions];
                      next[idx] = { ...ins, asset_tag: e.target.value };
                      onChangePlan({ ...plan, meme_insertions: next });
                    }}
                    className="w-28 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-xs text-emerald-300"
                  />
                  <select
                    value={ins.transition}
                    onChange={(e) => {
                      const next = [...plan.meme_insertions];
                      next[idx] = {
                        ...ins,
                        transition: e.target.value as TransitionType,
                      };
                      onChangePlan({ ...plan, meme_insertions: next });
                    }}
                    className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-slate-200"
                  >
                    <option value="none">Instant cut</option>
                    <option value="fade">Fade</option>
                    <option value="crossfade">Blend between clips</option>
                  </select>
                  <button
                    type="button"
                    onClick={() =>
                      onChangePlan({
                        ...plan,
                        meme_insertions: plan.meme_insertions.filter(
                          (_, i) => i !== idx
                        ),
                      })
                    }
                    className="ml-auto text-slate-500 hover:text-rose-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}

              {plan.overlays.map((ov, idx) => (
                <div
                  key={`ov-${idx}`}
                  className="flex flex-wrap items-center gap-2 rounded-lg border border-teal-500/20 bg-[#0b0e15] p-2"
                >
                  <span className="rounded bg-teal-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-teal-300">
                    OVERLAY
                  </span>
                  <input
                    type="text"
                    value={ov.start}
                    onChange={(e) => {
                      const next = [...plan.overlays];
                      next[idx] = { ...ov, start: e.target.value };
                      onChangePlan({ ...plan, overlays: next });
                    }}
                    className="w-24 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-xs text-slate-100"
                  />
                  <label className="flex items-center gap-1 text-[11px] text-slate-400">
                    Dur(s):
                    <input
                      type="number"
                      step="0.5"
                      min="0.2"
                      value={ov.duration}
                      onChange={(e) => {
                        const next = [...plan.overlays];
                        next[idx] = {
                          ...ov,
                          duration: Number(e.target.value) || 1,
                        };
                        onChangePlan({ ...plan, overlays: next });
                      }}
                      className="w-14 rounded border border-slate-700 bg-slate-900 px-1.5 py-1 text-xs text-slate-100"
                    />
                  </label>
                  <input
                    list="media-tag-options"
                    value={ov.asset_tag}
                    onChange={(e) => {
                      const next = [...plan.overlays];
                      next[idx] = { ...ov, asset_tag: e.target.value };
                      onChangePlan({ ...plan, overlays: next });
                    }}
                    className="w-28 rounded border border-slate-700 bg-slate-900 px-2 py-1 font-mono text-xs text-teal-300"
                  />
                  <select
                    value={ov.position}
                    onChange={(e) => {
                      const next = [...plan.overlays];
                      next[idx] = {
                        ...ov,
                        position: e.target.value as OverlayPosition,
                      };
                      onChangePlan({ ...plan, overlays: next });
                    }}
                    className="rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-slate-200"
                  >
                    <option value="top-left">Top-Left</option>
                    <option value="top-right">Top-Right</option>
                    <option value="center">Center</option>
                    <option value="bottom-right">Bottom-Right</option>
                  </select>
                  <label className="flex cursor-pointer items-center gap-1 text-[11px] text-slate-300">
                    <input
                      type="checkbox"
                      checked={ov.chromakey}
                      onChange={(e) => {
                        const next = [...plan.overlays];
                        next[idx] = { ...ov, chromakey: e.target.checked };
                        onChangePlan({ ...plan, overlays: next });
                      }}
                      className="accent-emerald-500"
                    />
                    Green Screen
                  </label>
                  <button
                    type="button"
                    onClick={() =>
                      onChangePlan({
                        ...plan,
                        overlays: plan.overlays.filter((_, i) => i !== idx),
                      })
                    }
                    className="ml-auto text-slate-500 hover:text-rose-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}

              {plan.meme_insertions.length === 0 && plan.overlays.length === 0 ? (
                <p className="py-2 text-center text-xs text-slate-500">
                  No meme splits or overlays added.
                </p>
              ) : null}
            </div>
            <datalist id="media-tag-options">
              {tagOptions.map((t) => (
                <option key={t} value={t} />
              ))}
            </datalist>
          </div>

          {/* Card 5: Zoom & Speed Filters */}
          <div className="rounded-xl border border-slate-800 bg-[#121622] p-3.5">
            <div className="mb-2.5 flex items-center justify-between">
              <span className="flex items-center gap-2 text-xs font-semibold text-white">
                <ZoomIn className="h-3.5 w-3.5 text-fuchsia-400" />
                Zoom ({plan.zoom_effects.length}) & Speed ({plan.speed_segments.length})
              </span>
              <div className="flex gap-1.5">
                <button
                  type="button"
                  onClick={() =>
                    onChangePlan({
                      ...plan,
                      zoom_effects: [
                        ...plan.zoom_effects,
                        {
                          start: plan.trim_range.start,
                          end: plan.trim_range.start,
                          zoom_factor: 1.2,
                          center_x: 0.5,
                          center_y: 0.5,
                          ease_in: true,
                        },
                      ],
                    })
                  }
                  className="rounded bg-fuchsia-500/15 px-2 py-0.5 text-[10px] font-medium text-fuchsia-300"
                >
                  + Zoom
                </button>
                <button
                  type="button"
                  onClick={() =>
                    onChangePlan({
                      ...plan,
                      speed_segments: [
                        ...plan.speed_segments,
                        {
                          start: plan.trim_range.start,
                          end: plan.trim_range.start,
                          speed: 1.5,
                        },
                      ],
                    })
                  }
                  className="rounded bg-sky-500/15 px-2 py-0.5 text-[10px] font-medium text-sky-300"
                >
                  + Speed
                </button>
              </div>
            </div>

            <div className="space-y-2">
              {plan.zoom_effects.map((z, idx) => (
                <div
                  key={`zm-${idx}`}
                  className="flex flex-wrap items-center gap-1.5 rounded border border-slate-800 bg-[#0b0e15] p-2 text-xs"
                >
                  <span className="text-[10px] font-semibold text-fuchsia-300">ZOOM</span>
                  <input
                    type="text"
                    value={z.start}
                    onChange={(e) => {
                      const next = [...plan.zoom_effects];
                      next[idx] = { ...z, start: e.target.value };
                      onChangePlan({ ...plan, zoom_effects: next });
                    }}
                    className="w-20 rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 font-mono text-xs"
                  />
                  <span className="text-slate-500">→</span>
                  <input
                    type="text"
                    value={z.end}
                    onChange={(e) => {
                      const next = [...plan.zoom_effects];
                      next[idx] = { ...z, end: e.target.value };
                      onChangePlan({ ...plan, zoom_effects: next });
                    }}
                    className="w-20 rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 font-mono text-xs"
                  />
                  <input
                    type="number"
                    step="0.05"
                    min="1.05"
                    max="3"
                    value={z.zoom_factor}
                    onChange={(e) => {
                      const next = [...plan.zoom_effects];
                      next[idx] = {
                        ...z,
                        zoom_factor: Number(e.target.value) || 1.2,
                      };
                      onChangePlan({ ...plan, zoom_effects: next });
                    }}
                    className="w-14 rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-xs text-fuchsia-300"
                  />
                  <span className="text-[10px] text-slate-400">x</span>
                  <button
                    type="button"
                    onClick={() =>
                      onChangePlan({
                        ...plan,
                        zoom_effects: plan.zoom_effects.filter((_, i) => i !== idx),
                      })
                    }
                    className="ml-auto text-slate-500 hover:text-rose-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}

              {plan.speed_segments.map((sp, idx) => (
                <div
                  key={`sp-${idx}`}
                  className="flex flex-wrap items-center gap-1.5 rounded border border-slate-800 bg-[#0b0e15] p-2 text-xs"
                >
                  <Gauge className="h-3 w-3 text-sky-400" />
                  <input
                    type="text"
                    value={sp.start}
                    onChange={(e) => {
                      const next = [...plan.speed_segments];
                      next[idx] = { ...sp, start: e.target.value };
                      onChangePlan({ ...plan, speed_segments: next });
                    }}
                    className="w-20 rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 font-mono text-xs"
                  />
                  <span className="text-slate-500">→</span>
                  <input
                    type="text"
                    value={sp.end}
                    onChange={(e) => {
                      const next = [...plan.speed_segments];
                      next[idx] = { ...sp, end: e.target.value };
                      onChangePlan({ ...plan, speed_segments: next });
                    }}
                    className="w-20 rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 font-mono text-xs"
                  />
                  <input
                    type="number"
                    step="0.1"
                    min="0.25"
                    max="4"
                    value={sp.speed}
                    onChange={(e) => {
                      const next = [...plan.speed_segments];
                      next[idx] = {
                        ...sp,
                        speed: Number(e.target.value) || 1.25,
                      };
                      onChangePlan({ ...plan, speed_segments: next });
                    }}
                    className="w-14 rounded border border-slate-700 bg-slate-900 px-1.5 py-0.5 text-xs text-sky-300"
                  />
                  <span className="text-[10px] text-slate-400">x</span>
                  <button
                    type="button"
                    onClick={() =>
                      onChangePlan({
                        ...plan,
                        speed_segments: plan.speed_segments.filter(
                          (_, i) => i !== idx
                        ),
                      })
                    }
                    className="ml-auto text-slate-500 hover:text-rose-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}

              {plan.zoom_effects.length === 0 && plan.speed_segments.length === 0 ? (
                <p className="py-3 text-center text-xs text-slate-500">
                  No zoom punches or speed segments.
                </p>
              ) : null}
            </div>
          </div>

          {/* Card 6: Audio Mastering */}
          <div className="rounded-xl border border-slate-800 bg-[#121622] p-3.5">
            <div className="mb-2.5 flex items-center gap-2 text-xs font-semibold text-white">
              <Volume2 className="h-3.5 w-3.5 text-cyan-400" />
              Volume settings
            </div>
            <div className="space-y-3">
              <label className="flex cursor-pointer items-center justify-between rounded-lg border border-slate-800 bg-[#0b0e15] px-3 py-2 text-xs text-slate-200">
                <span>Keep volume consistent</span>
                <input
                  type="checkbox"
                  checked={plan.audio_config.normalize_loudnorm}
                  onChange={(e) =>
                    onChangePlan({
                      ...plan,
                      audio_config: {
                        ...plan.audio_config,
                        normalize_loudnorm: e.target.checked,
                      },
                    })
                  }
                  className="accent-cyan-500"
                />
              </label>

              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-[11px] text-slate-400">
                    Volume Boost ({plan.audio_config.volume_boost_db > 0 ? "+" : ""}
                    {plan.audio_config.volume_boost_db} dB)
                  </label>
                  <input
                    type="range"
                    min="-12"
                    max="12"
                    step="0.5"
                    value={plan.audio_config.volume_boost_db}
                    onChange={(e) =>
                      onChangePlan({
                        ...plan,
                        audio_config: {
                          ...plan.audio_config,
                          volume_boost_db: Number(e.target.value),
                        },
                      })
                    }
                    className="w-full accent-cyan-500"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-[11px] text-slate-400">
                    Target volume (advanced)
                  </label>
                  <input
                    type="number"
                    min="-24"
                    max="-6"
                    step="0.5"
                    value={plan.audio_config.target_lufs}
                    onChange={(e) =>
                      onChangePlan({
                        ...plan,
                        audio_config: {
                          ...plan.audio_config,
                          target_lufs: Number(e.target.value) || -14,
                        },
                      })
                    }
                    className="w-full rounded border border-slate-700 bg-[#0b0e15] px-2.5 py-1 text-xs text-slate-100"
                  />
                </div>
              </div>
            </div>
          </div>
        </div>
        </details>
      )}
    </section>
  );
}
