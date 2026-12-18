import { Loader2, SlidersHorizontal, Sparkles, Wand2 } from "lucide-react";
import type { MediaAsset } from "../types";

interface Props {
  prompt: string;
  onChangePrompt: (p: string) => void;
  assets: MediaAsset[];
  onGeneratePlan: () => Promise<void>;
  onCreateBlankPlan: () => void;
  parsing: boolean;
  error: string | null;
  lastModelInfo: string | null;
}

const EXAMPLE_PROMPTS = [
  {
    label: "Highlight with a funny clip",
    text: "Cut this livestream from 1:30:00 to 1:40:00 into a horizontal video. Add popping-up subtitles in 'Gaming Pop' style from 1:33:40 to 1:33:50. Split at 1:35:20 and insert @meme1. Zoom in 1.2x from 1:36:00 to 1:36:08 and add a fade transition.",
  },
  {
    label: "Subtitles and remove pauses",
    text: "Trim from 0:45:00 to 0:58:00. Cut out dead air from 0:48:10 to 0:49:00. Add Karaoke Highlight subtitles from 0:50:15 to 0:50:35. Overlay @laugh at top-right at 0:50:36 for 3 seconds. Normalize audio.",
  },
  {
    label: "Glowing subtitles and faster video",
    text: "Keep 00:12:00 to 00:24:00. Speed up 00:14:00 to 00:15:30 at 1.5x. Add Neon Glow subtitles from 00:16:00 to 00:16:20 and punch-in zoom 1.25x from 00:16:05 to 00:16:15 with crossfade cuts.",
  },
];

export function PromptEditor({
  prompt,
  onChangePrompt,
  assets,
  onGeneratePlan,
  onCreateBlankPlan,
  parsing,
  error,
  lastModelInfo,
}: Props) {
  return (
    <section className="rounded-xl border border-slate-800/90 bg-[#0e121b] p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Wand2 className="h-4 w-4 text-violet-400" />
          <h2 className="text-sm font-semibold text-white">
            Describe what you want to change
          </h2>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {EXAMPLE_PROMPTS.map((ex) => (
            <button
              key={ex.label}
              type="button"
              onClick={() => onChangePrompt(ex.text)}
              className="rounded-md border border-slate-800 bg-[#121622] px-2 py-1 text-[11px] text-slate-300 transition hover:border-violet-500/40 hover:text-white"
            >
              {ex.label}
            </button>
          ))}
        </div>
      </div>

      <p className="mb-3 text-sm leading-relaxed text-slate-400">Describe your edit in plain words. Plan my edits sends these instructions to the editing model saved in Settings and may use provider credits.</p>
      <textarea
        rows={4}
        value={prompt}
        onChange={(e) => onChangePrompt(e.target.value)}
        placeholder="Describe your edit: trim range, dead air cuts, subtitle style & timestamps, @meme splits/overlays, punch-in zooms, speedups, and fade transitions..."
        className="w-full resize-y rounded-lg border border-slate-800 bg-[#121622] p-3 text-sm leading-relaxed text-slate-100 placeholder-slate-500 outline-none focus:border-violet-500"
      />

      {/* Uploaded tag pills + Actions */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] text-slate-500">Quick tags:</span>
          {assets.length === 0 ? (
            <span className="text-[11px] text-slate-600">
              Upload a picture, sound, or clip to use it here
            </span>
          ) : (
            assets.map((a) => (
              <button
                key={a.id}
                type="button"
                onClick={() =>
                  onChangePrompt(
                    prompt.trimEnd() ? `${prompt.trimEnd()} ${a.tag}` : a.tag
                  )
                }
                className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-mono text-[11px] font-medium text-emerald-300 transition hover:bg-emerald-500/25"
              >
                {a.tag}
              </button>
            ))
          )}
        </div>

        <div className="flex items-center gap-2">
          {lastModelInfo ? (
            <span className="text-[11px] text-slate-400">{lastModelInfo}</span>
          ) : null}
          <button
            type="button"
            onClick={onCreateBlankPlan}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/70 px-3 py-2 text-xs font-medium text-slate-200 transition hover:bg-slate-800"
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Start with a blank edit
          </button>
          <button
            type="button"
            disabled={parsing || prompt.trim().length < 3}
            onClick={() => void onGeneratePlan()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-violet-600 to-fuchsia-600 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-violet-600/25 transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {parsing ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" />
            )}
            {parsing ? "Planning your edits…" : "Plan my edits"}
          </button>
        </div>
      </div>

      {error ? (
        <p className="mt-2.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
          {error}
        </p>
      ) : null}
    </section>
  );
}
