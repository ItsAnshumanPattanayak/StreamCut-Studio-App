import { useState } from "react";
import type { EditPlan, SubtitleStyle, VideoMetadata } from "../types";
import { parseTimestampToSeconds } from "../types";

export function QuickEditPanel({ metadata, onCreate, disabled }: {
  metadata: VideoMetadata | null; onCreate: (plan: EditPlan) => void; disabled: boolean;
}) {
  const [start, setStart] = useState("00:00:00");
  const [end, setEnd] = useState("00:10:00");
  const [captions, setCaptions] = useState(false);
  const [style, setStyle] = useState<SubtitleStyle>("gaming_pop");
  const [error, setError] = useState("");
  const inputClass = "w-full rounded-lg border border-slate-700 bg-[#121622] p-2.5 text-sm text-white";
  const create = (event: React.FormEvent) => {
    event.preventDefault();
    const valid = (value: string) => /^\d+:\d{1,2}:\d{1,2}(?:\.\d+)?$/.test(value.trim()) && value.split(":").slice(1).every(part => Number(part) < 60);
    if (!valid(start) || !valid(end)) { setError("Use hours:minutes:seconds, for example 01:32:16."); return; }
    const first = parseTimestampToSeconds(start), last = parseTimestampToSeconds(end);
    if (last <= first) { setError("End time must be later than start time."); return; }
    if (metadata?.duration && last > metadata.duration) { setError(`This video ends at ${metadata.duration_formatted}. Choose an earlier end time.`); return; }
    setError("");
    onCreate({
      title: metadata?.title ? `${metadata.title.slice(0, 60)} Highlight` : "My highlight",
      trim_range: { start: start.trim(), end: end.trim() },
      cut_segments: [], subtitle_windows: captions ? [{ start, end, style, words_per_line: 3, font_size: 64 }] : [],
      meme_insertions: [], overlays: [], zoom_effects: [], speed_segments: [],
      fade_config: { fade_in_duration: 0.4, fade_out_duration: 0.4, crossfade_cuts: false, crossfade_duration: 0.4 },
      audio_config: { normalize_loudnorm: true, volume_boost_db: 0, target_lufs: -14 },
    });
  };
  return <section className="rounded-xl border border-violet-500/30 bg-[#0e121b] p-5">
    <h2 className="font-semibold">2. Choose the part to keep</h2>
    <p className="mt-1 text-sm text-slate-400">Enter times from the original video. For example, 01:32:16 means 1 hour, 32 minutes, 16 seconds.</p>
    <form onSubmit={create} className="mt-4 space-y-4">
      <fieldset disabled={disabled} className="space-y-4 disabled:opacity-60">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="space-y-1 block text-xs text-slate-300">Start time<input aria-label="Horizontal video start time" className={inputClass} value={start} onChange={e => setStart(e.target.value)} placeholder="00:00:00" /></label>
          <label className="space-y-1 block text-xs text-slate-300">End time<input aria-label="Horizontal video end time" className={inputClass} value={end} onChange={e => setEnd(e.target.value)} placeholder="00:10:00" /></label>
        </div>
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={captions} onChange={e => setCaptions(e.target.checked)} />Add subtitles to this part</label>
        {captions && <label className="block text-xs text-slate-300">Subtitle style<select aria-label="Subtitle style" className={`${inputClass} mt-1`} value={style} onChange={e => setStyle(e.target.value as SubtitleStyle)}>
          <option value="gaming_pop">Bold popping words</option><option value="karaoke_highlight">Highlight spoken words</option><option value="neon_glow">Glowing words</option><option value="minimal_clean">Simple clean text</option>
        </select></label>}
        {metadata && metadata.duration > 0 && metadata.duration < 600 && <button type="button" onClick={() => setEnd(metadata.duration_formatted)} className="text-xs text-violet-300 underline">Use the video’s end time ({metadata.duration_formatted})</button>}
        <p className="text-xs text-slate-500">Review this selection below before creating your video. Applying a new selection replaces your current edits.</p>
        {error && <p role="alert" className="text-sm text-rose-300">{error}</p>}
        <button type="submit" className="rounded-lg bg-violet-600 px-4 py-2 text-sm font-semibold hover:bg-violet-500">Review this selection</button>
      </fieldset>
    </form>
  </section>;
}
