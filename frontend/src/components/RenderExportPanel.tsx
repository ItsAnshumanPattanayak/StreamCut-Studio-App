import {
  CheckCircle2,
  Download,
  Loader2,
  Terminal,
  Video,
  XCircle,
} from "lucide-react";
import type { JobStatus } from "../types";

interface Props {
  job: JobStatus | null;
  orientation?: "horizontal" | "vertical";
}

const HORIZONTAL_STAGES: { key: JobStatus["stage"]; label: string }[] = [
  { key: "parsing", label: "Preparing your edit" },
  { key: "downloading", label: "Getting video" },
  { key: "transcribing", label: "Adding subtitles" },
  { key: "rendering", label: "Creating video" },
  { key: "ready", label: "Ready" },
];

const VERTICAL_STAGES: { key: JobStatus["stage"]; label: string }[] = [
  { key: "downloading", label: "Getting video" },
  { key: "transcribing", label: "Adding subtitles" },
  { key: "rendering", label: "Creating video" },
  { key: "ready", label: "Ready" },
];

export function RenderExportPanel({ job, orientation = "horizontal" }: Props) {
  if (!job) return null;

  const stages = orientation === "vertical" ? VERTICAL_STAGES : HORIZONTAL_STAGES;
  const activeIndex = stages.findIndex((s) => s.key === job.stage);

  return (
    <section className="rounded-xl border border-slate-800/90 bg-[#0e121b] p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Video className="h-4 w-4 text-emerald-400" />
          <h2 className="text-sm font-semibold text-white">
            Video progress & download
          </h2>
          {job.quality_preset ? (
            <span className="rounded bg-cyan-500/15 px-2 py-0.5 font-mono text-[10px] text-cyan-300">
              {job.quality_preset.toUpperCase()}
            </span>
          ) : null}
          {job.enhancer_used ? (
            <span className="rounded bg-violet-500/15 px-2 py-0.5 font-mono text-[10px] text-violet-300">
              {job.enhancer_used}
            </span>
          ) : null}
          {job.encoder_used ? (
            <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300">
              {job.encoder_used}
            </span>
          ) : null}
        </div>
        <span className="font-mono text-xs font-semibold text-emerald-300">
          {job.progress.toFixed(1)}%
        </span>
      </div>

      {/* Stage Stepper */}
      <div
        className={`mb-3 grid grid-cols-2 gap-2 ${
          orientation === "vertical" ? "sm:grid-cols-4" : "sm:grid-cols-5"
        }`}
      >
        {stages.map((st, idx) => {
          const isDone =
            job.stage === "ready" || (activeIndex > idx && job.stage !== "error");
          const isCurrent = st.key === job.stage && job.stage !== "ready";
          return (
            <div
              key={st.key}
              className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-2 text-[11px] font-medium transition ${
                isDone
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                  : isCurrent
                    ? "border-violet-500/40 bg-violet-500/15 text-violet-200"
                    : "border-slate-800 bg-[#121622] text-slate-500"
              }`}
            >
              {isDone ? (
                <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-400" />
              ) : isCurrent ? (
                <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-violet-400" />
              ) : (
                <span className="h-2 w-2 shrink-0 rounded-full bg-slate-700" />
              )}
              <span className="truncate">{st.label}</span>
            </div>
          );
        })}
      </div>

      {/* Progress Bar */}
      <div className="mb-2 h-2.5 w-full overflow-hidden rounded-full bg-slate-900">
        <div
          className={`h-full transition-all duration-300 ${
            job.stage === "error"
              ? "bg-rose-500"
              : job.stage === "ready"
                ? "bg-emerald-500"
                : "bg-gradient-to-r from-violet-500 via-fuchsia-500 to-emerald-400"
          }`}
          style={{ width: `${Math.max(3, Math.min(100, job.progress))}%` }}
        />
      </div>
      <p className="text-xs text-slate-300">{job.message}</p>

      {job.stage === "error" && job.error ? (
        <div className="mt-3 flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-200">
          <XCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
          <pre className="whitespace-pre-wrap font-mono text-[11px]">
            {job.error}
          </pre>
        </div>
      ) : null}

      {/* Finished Player & Download */}
      {job.stage === "ready" && job.output_url ? (
        <div className="mt-4 space-y-3">
          {orientation === "vertical" ? (
            <div className="flex justify-center rounded-xl border border-slate-800 bg-[#07090e] p-3">
              <div className="max-h-[75vh] aspect-[9/16] mx-auto overflow-hidden rounded-xl border border-slate-800 bg-black shadow-2xl">
                <video
                  key={job.output_url}
                  src={job.output_url}
                  controls
                  className="h-full w-full object-contain"
                />
              </div>
            </div>
          ) : (
            <div className="overflow-hidden rounded-xl border border-slate-800 bg-black aspect-video">
              <video
                key={job.output_url}
                src={job.output_url}
                controls
                className="h-full w-full object-contain"
              />
            </div>
          )}
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-mono text-xs text-slate-400">
              {job.output_filename} • {job.quality_preset ? job.quality_preset.toUpperCase() : "1080P"}{" "}
              {orientation === "vertical" ? "9:16" : "16:9"} MP4
            </span>
            <a
              href={`${job.output_url}?download=1`}
              download={job.output_filename ?? "streamcut_output.mp4"}
              className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-bold text-slate-950 transition hover:bg-emerald-400"
            >
              <Download className="h-4 w-4" />
              Download MP4
            </a>
          </div>
        </div>
      ) : null}

      {/* Live Pipeline Logs */}
      {job.logs.length > 0 ? (
        <details className="mt-3 rounded-lg border border-slate-800/80 bg-[#090b10]">
          <summary className="flex cursor-pointer items-center gap-1.5 px-3 py-2 text-[11px] font-medium text-slate-400 hover:text-slate-200">
            <Terminal className="h-3.5 w-3.5" />
            Technical details ({job.logs.length})
          </summary>
          <div className="max-h-36 overflow-y-auto border-t border-slate-800/80 px-3 py-2 font-mono text-[11px] text-slate-400 space-y-1">
            {job.logs.map((line, i) => (
              <div key={i}>{line}</div>
            ))}
          </div>
        </details>
      ) : null}
    </section>
  );
}
