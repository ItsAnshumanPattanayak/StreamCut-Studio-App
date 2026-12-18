import { useEffect, useState, type ReactNode } from "react";
import { loadSources, uploadSource } from "../studioApi";
import type { SourceInfo } from "../studioTypes";
import { formatSeconds } from "../types";

export function ManualSourcePanel({ mode, onMode, source, onSource, disabled, children }: {
  mode: "youtube" | "local"; onMode: (mode: "youtube" | "local") => void;
  source: SourceInfo | null; onSource: (source: SourceInfo | null) => void; disabled: boolean; children: ReactNode;
}) {
  const [sources, setSources] = useState<SourceInfo[]>([]);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");
  useEffect(() => { void loadSources().then(data => setSources(data.filter(s => s.kind === "local" && s.ready))).catch(() => {}); }, []);
  const upload = async (file: File) => {
    setBusy(true); onSource(null); setProgress(0); setError("");
    try {
      const loaded = await uploadSource(file, setProgress);
      onSource(loaded); setSources(prev => [loaded, ...prev.filter(s => s.id !== loaded.id)]);
    } catch (e) { setError(e instanceof Error ? e.message : "Could not load this local video."); }
    finally { setBusy(false); }
  };
  return <div className="space-y-3"><div className="studio-segment" aria-label="Manual video source">{(["youtube", "local"] as const).map(kind => <button type="button" key={kind} disabled={disabled || busy} aria-pressed={mode === kind} className={mode === kind ? "active" : ""} onClick={() => onMode(kind)}>{kind === "youtube" ? "YouTube link" : "Local / OBS recording"}</button>)}</div>
    {mode === "youtube" ? children : <section className="studio-card space-y-4"><h2 className="font-semibold">1. Load your original recording</h2><p className="studio-help">Edit an OBS recording or another local video. It is copied to this app's local storage and uses the same editing, subtitles and GPU export tools. No YouTube download is needed.</p>
      <label className="studio-label">Choose a local recording<input aria-label="Choose local recording for Manual Editor" type="file" accept=".mp4,.mkv,.mov,.webm,.m4v" disabled={disabled || busy} onChange={e => { const file = e.target.files?.[0]; if (file) void upload(file); e.target.value = ""; }} className="max-w-full text-xs" /></label>
      {sources.length > 0 && <label className="studio-label">Reuse a local recording<select className="studio-input" value={source?.id ?? ""} disabled={busy || disabled} onChange={e => { const selected = sources.find(s => s.id === e.target.value); if (selected) onSource(selected); }}><option value="">Choose a recording</option>{sources.map(s => <option value={s.id} key={s.id}>{s.title}</option>)}</select></label>}
      {busy && <p role="status" className="text-sm text-violet-200">{progress < 100 ? `Copying recording: ${progress}%` : "Checking video and audio…"}</p>}{error && <p role="alert" className="studio-error">{error}</p>}
      {source && <p className="text-sm text-violet-200 break-words">{source.title} · {formatSeconds(source.duration)} · Ready locally</p>}
    </section>}
  </div>;
}
