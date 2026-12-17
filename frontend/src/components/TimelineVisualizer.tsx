import { parseTimestampToSeconds, type EditPlan } from "../types";

interface Props {
  plan: EditPlan;
}

export function TimelineVisualizer({ plan }: Props) {
  const trimStart = parseTimestampToSeconds(plan.trim_range.start);
  const trimEnd = parseTimestampToSeconds(plan.trim_range.end);
  const total = Math.max(1, trimEnd - trimStart);

  const pct = (sec: number) =>
    Math.max(0, Math.min(100, ((sec - trimStart) / total) * 100));

  const widthPct = (s: number, e: number) =>
    Math.max(1.2, Math.min(100 - pct(s), ((e - s) / total) * 100));

  return (
    <div className="rounded-xl border border-slate-800/80 bg-[#0b0e15] p-3">
      <div className="mb-2 flex items-center justify-between text-[11px] text-slate-400">
        <span className="font-mono text-slate-300">{plan.trim_range.start}</span>
        <span className="font-medium text-slate-400">
          Timeline Map ({Math.round(total)}s source window)
        </span>
        <span className="font-mono text-slate-300">{plan.trim_range.end}</span>
      </div>

      {/* Multi-track visual timeline */}
      <div className="space-y-1.5">
        {/* Track 1: Video Base + Cuts + Meme Splits */}
        <div className="relative h-5 w-full overflow-hidden rounded bg-slate-800/80">
          <div className="absolute inset-0 bg-gradient-to-r from-violet-900/40 via-indigo-900/40 to-violet-900/40" />
          {plan.cut_segments.map((c, idx) => {
            const s = parseTimestampToSeconds(c.start);
            const e = parseTimestampToSeconds(c.end);
            return (
              <div
                key={`cut-${idx}`}
                title={`Cut ${c.start} - ${c.end}`}
                style={{ left: `${pct(s)}%`, width: `${widthPct(s, e)}%` }}
                className="absolute top-0 bottom-0 bg-rose-500/75"
              />
            );
          })}
          {plan.meme_insertions.map((m, idx) => {
            const ts = parseTimestampToSeconds(m.timestamp);
            return (
              <div
                key={`ins-${idx}`}
                title={`Split Insert ${m.asset_tag} @ ${m.timestamp}`}
                style={{ left: `${pct(ts)}%` }}
                className="absolute top-0 bottom-0 w-1.5 -translate-x-1/2 bg-emerald-400 shadow-[0_0_8px_#34d399]"
              />
            );
          })}
        </div>

        {/* Track 2: Subtitles, Zooms, Speed & Overlays */}
        <div className="relative h-3.5 w-full overflow-hidden rounded bg-slate-900/90">
          {plan.subtitle_windows.map((sub, idx) => {
            const s = parseTimestampToSeconds(sub.start);
            const e = parseTimestampToSeconds(sub.end);
            return (
              <div
                key={`sub-${idx}`}
                title={`Subtitles (${sub.style}) ${sub.start} - ${sub.end}`}
                style={{ left: `${pct(s)}%`, width: `${widthPct(s, e)}%` }}
                className="absolute top-0 bottom-0 rounded-sm bg-amber-400/85"
              />
            );
          })}
          {plan.zoom_effects.map((z, idx) => {
            const s = parseTimestampToSeconds(z.start);
            const e = parseTimestampToSeconds(z.end);
            return (
              <div
                key={`zm-${idx}`}
                title={`Zoom ${z.zoom_factor}x (${z.start} - ${z.end})`}
                style={{ left: `${pct(s)}%`, width: `${widthPct(s, e)}%` }}
                className="absolute top-0 bottom-0 rounded-sm bg-fuchsia-400/80"
              />
            );
          })}
          {plan.speed_segments.map((sp, idx) => {
            const s = parseTimestampToSeconds(sp.start);
            const e = parseTimestampToSeconds(sp.end);
            return (
              <div
                key={`sp-${idx}`}
                title={`Speed ${sp.speed}x (${sp.start} - ${sp.end})`}
                style={{ left: `${pct(s)}%`, width: `${widthPct(s, e)}%` }}
                className="absolute top-0 bottom-0 rounded-sm bg-sky-400/80"
              />
            );
          })}
          {plan.overlays.map((ov, idx) => {
            const s = parseTimestampToSeconds(ov.start);
            const e = s + ov.duration;
            return (
              <div
                key={`ov-${idx}`}
                title={`Overlay ${ov.asset_tag} (${ov.position})`}
                style={{ left: `${pct(s)}%`, width: `${widthPct(s, e)}%` }}
                className="absolute top-0 bottom-0 rounded-sm bg-teal-400/85"
              />
            );
          })}
        </div>
      </div>

      {/* Legend */}
      <div className="mt-2 flex flex-wrap items-center gap-3 text-[10px] text-slate-400">
        <span className="inline-flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-rose-500" /> Cut Gap
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-emerald-400" /> Meme Split
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-amber-400" /> Subtitles
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-fuchsia-400" /> Zoom
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-sky-400" /> Speed
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-teal-400" /> Overlay
        </span>
      </div>
    </div>
  );
}
