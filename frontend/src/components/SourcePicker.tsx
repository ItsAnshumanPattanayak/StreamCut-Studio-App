import { useEffect, useState } from "react";
import { Film, Link2, Upload } from "lucide-react";
import { loadSources, loadYouTube, uploadSource } from "../studioApi";
import type { SourceInfo } from "../studioTypes";
import { formatSeconds } from "../types";

export function SourcePicker({ source, onSource, disabled = false, step }: { source: SourceInfo | null; onSource: (s: SourceInfo) => void; disabled?: boolean; step?: number }) {
  const [kind, setKind] = useState<"youtube" | "local">("youtube");
  const [url, setUrl] = useState("");
  const [sources, setSources] = useState<SourceInfo[]>([]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  useEffect(() => { void loadSources().then(setSources).catch(() => {}); }, []);
  const load = async (file?: File) => {
    setBusy(true); setError(""); setMessage(file ? "Uploading video…" : "Loading video information…");
    try {
      const result = file ? await uploadSource(file, percent => setMessage(percent < 100 ? `Uploading video: ${percent}%` : "Upload complete. Checking video…")) : await loadYouTube(url);
      onSource(result); setSources(prev => [result, ...prev.filter(s => s.id !== result.id)]); setMessage("");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not load this source"); }
    finally { setBusy(false); }
  };
  return <section className="studio-card space-y-4">
    <div className="flex flex-wrap items-center justify-between gap-3"><h2 className="font-semibold flex items-center gap-3">{step ? <span className="studio-step">{step}</span> : <Film size={18} className="text-violet-400" />}Load a gameplay video</h2>
      <div className="studio-segment">{(["youtube", "local"] as const).map(value => <button type="button" key={value} disabled={disabled || busy} aria-pressed={kind === value} onClick={() => setKind(value)} className={kind === value ? "active" : ""}>{value === "youtube" ? "YouTube link" : "Local video"}</button>)}</div>
    </div>
    {kind === "youtube" ? <form className="flex flex-wrap gap-2" onSubmit={e => { e.preventDefault(); void load(); }}>
      <label className="flex-1 min-w-52"><span className="sr-only">YouTube gameplay video link</span><input className="studio-input" type="url" value={url} disabled={busy || disabled} onChange={e => setUrl(e.target.value)} placeholder="https://www.youtube.com/watch?v=…" required /></label>
      <button className="studio-button" disabled={busy || disabled || !url.trim()}><Link2 size={15} />Load video</button>
    </form> : <label className="block rounded-xl border border-dashed border-violet-500/40 bg-violet-500/5 p-5 text-sm">
      <span className="mb-2 flex items-center gap-2"><Upload size={18} />Choose an MP4, MKV, MOV, WebM, or M4V file</span>
      <input aria-label="Choose local gameplay video" type="file" accept=".mp4,.mkv,.mov,.webm,.m4v" disabled={busy || disabled} onChange={e => { const file = e.target.files?.[0]; if (file) void load(file); e.target.value = ""; }} className="max-w-full text-xs" />
    </label>}
    {sources.length > 0 && <label className="block text-xs text-slate-400">Or reuse a loaded video<select className="studio-input mt-1" value={source?.id || ""} disabled={disabled || busy} onChange={e => { const selected = sources.find(s => s.id === e.target.value); if (selected) onSource(selected); }}><option value="" disabled>Select a source</option>{sources.map(s => <option value={s.id} key={s.id}>{s.title} ({formatSeconds(s.duration)})</option>)}</select></label>}
    {busy && <p role="status" className="text-sm text-violet-300">{message}</p>}
    {error && <p role="alert" className="studio-error">{error}</p>}
    {source && <div className="rounded-xl bg-slate-900 p-3"><p className="font-medium break-words">{source.title}</p><p className="mt-1 text-xs text-slate-400">{formatSeconds(source.duration)} · {source.kind === "local" ? "Local upload" : "YouTube"} · {source.ready ? "Cached and ready to reuse" : "Full video will download once before analysis/export"}</p></div>}
  </section>;
}
