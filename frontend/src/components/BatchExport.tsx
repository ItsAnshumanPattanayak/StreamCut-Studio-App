import { useEffect, useState } from "react";
import { Download, ListVideo, Plus, RotateCcw, Trash2 } from "lucide-react";
import { createExport, getExports, loadSources, retryExport } from "../studioApi";
import { cinematicClip, type ExportBatch, type ExportClip, type SourceInfo } from "../studioTypes";
import { ClipExportSettings, validClip } from "./ClipExportSettings";
import { SourcePicker } from "./SourcePicker";
import { MetadataEditor, SourcePreview } from "./GamingHighlights";

export function BatchExport({ clips, onChange }: { clips: ExportClip[]; onChange: (clips: ExportClip[]) => void }) {
  const [source, setSource] = useState<SourceInfo | null>(null);
  const [sources, setSources] = useState<SourceInfo[]>([]);
  const [batches, setBatches] = useState<ExportBatch[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { void loadSources().then(setSources).catch(() => {}); }, [source?.id, clips.length]);
  useEffect(() => {
    let disposed = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try { const next = await getExports(); if (disposed) return; setBatches(next); }
      catch (e) { if (disposed) return; setError(`Queue connection interrupted; retrying. ${e instanceof Error ? e.message : ""}`); }
      timer = setTimeout(poll, 2000);
    };
    void poll();
    return () => { disposed = true; clearTimeout(timer); };
  }, []);
  const start = async () => {
    if (!clips.length || busy) return;
    setBusy(true); setError("");
    try { const batch = await createExport(clips); setBatches(prev => [batch, ...prev]); onChange([]); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not start export"); }
    finally { setBusy(false); }
  };
  const retry = async (batch: string, item: string) => {
    setBusy(true); setError("");
    try { const updated = await retryExport(batch, item); setBatches(prev => prev.map(b => b.id === updated.id ? updated : b)); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not retry this clip"); }
    finally { setBusy(false); }
  };
  return <div className="space-y-5">
    <div className="studio-hero"><span className="studio-kicker"><ListVideo size={15} />BATCH EXPORT</span><h1>One queue. Every highlight.</h1><p>Fine-tune each clip, keep the game audio, and export in order. Cached source videos are reused.</p></div>
    <details className="studio-card"><summary className="cursor-pointer font-medium">Add a clip manually from YouTube or a local video</summary><div className="mt-4 space-y-4"><SourcePicker source={source} onSource={setSource} disabled={busy} /><button type="button" className="studio-button secondary" disabled={!source || clips.length >= 20 || busy} onClick={() => { if (source) onChange([...clips, cinematicClip(source)]); }}><Plus size={15} />Add manual clip</button></div></details>
    {error && <p role="alert" className="studio-error">{error}</p>}
    <section className="studio-card space-y-4"><div className="flex flex-wrap gap-3 items-center justify-between"><div><h2 className="font-semibold">Ready to export · {clips.length}/20 clips</h2><p className="mt-1 text-xs text-slate-400">Subtitles use local Whisper. An optional advanced transcript model can add cloud requests and charges; check Settings before exporting.</p></div><button type="button" className="studio-button" disabled={busy || !clips.length || clips.some(c => !validClip(c, sources.find(s => s.id === c.source_id)))} onClick={() => void start()}>{busy ? "Starting…" : `Export ${clips.length} selected clips`}</button></div>
      {!clips.length && <p className="py-5 text-sm text-slate-500">Select recommendations in AI Gaming Highlights or add a manual clip above.</p>}
      <div className="grid gap-4 lg:grid-cols-2">{clips.map((clip, i) => <article className="rounded-xl border border-slate-800 bg-slate-950/40 p-4 space-y-3" key={clip.id}><div className="flex justify-between gap-3"><h3 className="text-sm font-semibold">Clip {i+1}</h3><button type="button" disabled={busy} aria-label={`Remove ${clip.name} from pending queue`} className="text-slate-500 hover:text-rose-300" onClick={() => onChange(clips.filter(c => c.id !== clip.id))}><Trash2 size={15} /></button></div>
        <fieldset disabled={busy} className="space-y-3"><ClipExportSettings clip={clip} source={sources.find(s => s.id === clip.source_id)} onChange={updated => onChange(clips.map(c => c.id === updated.id ? updated : c))} />
          <p className="text-xs text-slate-400">{clip.cuts.length} approved removal(s) included</p>
          {clip.cuts.length > 0 && <details className="text-xs text-slate-400"><summary className="cursor-pointer">Review approved removals</summary>{clip.cuts.map((cut, j) => <p className="mt-1" key={j}>{cut.start} → {cut.end}: {cut.reason}</p>)}<button type="button" className="mt-2 text-amber-200 underline" onClick={() => onChange(clips.map(c => c.id === clip.id ? { ...c, cuts: [] } : c))}>Keep these sections instead</button></details>}
          <SourcePreview sourceId={clip.source_id} start={clip.start} end={clip.end} />
          {clip.metadata && <MetadataEditor value={clip.metadata} onChange={metadata => onChange(clips.map(c => c.id === clip.id ? { ...c, metadata } : c))} />}
        </fieldset>
      </article>)}</div>
    </section>
    {[...batches].reverse().map(batch => <section className="studio-card space-y-4" key={batch.id}><div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-semibold">Export queue · {batch.items.filter(i => i.stage === "ready").length}/{batch.items.length} ready</h2><p className="text-xs text-slate-500">{batch.stage === "running" ? "Processing clips one at a time" : batch.stage === "ready" ? "Completed" : "Needs attention"}</p></div>{batch.download_url && <a className="studio-button" href={batch.download_url} download><Download size={15} />Download finished clips + metadata (ZIP)</a>}</div>{batch.error && <p className="studio-error">{batch.error}</p>}
      <div className="grid gap-4 lg:grid-cols-2">{batch.items.map(item => <article key={item.id} className="rounded-xl border border-slate-800 p-4 space-y-3"><div className="flex justify-between gap-3"><h3 className="font-medium text-sm break-words">{item.clip.name}</h3><span className={`text-xs ${item.stage === "error" ? "text-rose-300" : item.stage === "ready" ? "text-emerald-300" : "text-violet-300"}`}>{item.stage}</span></div><progress className="w-full accent-violet-500" max={100} value={item.progress} /><p className="text-xs text-slate-400">{item.message} · {item.progress.toFixed(0)}%</p>{item.elapsed_seconds > 0 && <p className="text-xs text-slate-500">Elapsed {Math.round(item.elapsed_seconds)}s{item.remaining_seconds != null && item.stage === "rendering" ? ` · roughly ${Math.round(item.remaining_seconds)}s remaining in this render phase, based on current progress` : ""}</p>}
        {item.error && <p className="studio-error">{item.error}</p>}
        {item.stage === "error" && <button type="button" className="studio-button secondary text-xs" disabled={busy || batch.stage === "running"} onClick={() => void retry(batch.id, item.id)}><RotateCcw size={13} />Retry this clip</button>}
        {item.output_url && item.stage === "ready" && <><video src={item.output_url} controls preload="none" className={`rounded-lg bg-black w-full ${item.clip.aspect_ratio === "9:16" ? "max-h-96" : "aspect-video"}`} /><a href={`${item.output_url}?download=1`} download className="studio-button secondary text-xs"><Download size={13} />Download MP4</a><p className="text-xs text-slate-500">{item.encoder} · {item.enhancer} · {item.clip.export_config.quality_preset.toUpperCase()} · {item.clip.aspect_ratio}</p></>}
      </article>)}</div>
    </section>)}
  </div>;
}
