import { useEffect, useMemo, useState } from "react";
import { Check, Copy, Play, ScanEye, Sparkles, Square, Wand2 } from "lucide-react";
import { cancelAnalysis, estimateAnalysis, getAnalysis, loadSources, startAnalysis } from "../studioApi";
import { cinematicClip, type AnalysisEstimate, type AnalysisMode, type AnalysisRequest, type AnalysisStatus, type ClipMetadata, type ExportClip, type ProviderChoice, type Removal, type SourceInfo, type ModelInfo } from "../studioTypes";
import { formatSeconds } from "../types";
import { ClipExportSettings, TimeInput, validClip } from "./ClipExportSettings";
import { SourcePicker } from "./SourcePicker";
import { AIModelPicker } from "./AIModelPicker";

export function SourcePreview({ sourceId, start, end }: { sourceId: string; start: number; end: number }) {
  const [playing, setPlaying] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { setPlaying(false); setError(""); }, [sourceId, start, end]);
  return <div className="space-y-2">
    {!playing ? <button type="button" className="studio-button secondary text-xs" disabled={!Number.isFinite(start) || !Number.isFinite(end) || start < 0 || end <= start} onClick={() => setPlaying(true)}><Play size={14} />Preview this source segment</button> : <>
      <p className="text-xs text-slate-500">Preparing a browser-compatible preview locally. Longer clips can take a moment.</p>
      <video className="w-full rounded-lg bg-black max-h-96" controls preload="metadata" src={`/api/sources/${sourceId}/preview?start=${start}&end=${end}`} onError={() => setError("Preview could not load. Check the selected times and backend logs, or retry.")} />
      <button type="button" className="text-xs text-violet-300" onClick={() => setPlaying(false)}>Close preview</button>
    </>}
    {error && <p className="studio-error">{error}</p>}
  </div>;
}

function MetadataField({ label, value, onChange, multiline = false }: { label: string; value: string; onChange: (v: string) => void; multiline?: boolean }) {
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState("");
  const copy = async () => {
    try { await navigator.clipboard.writeText(value); setCopied(true); setTimeout(() => setCopied(false), 1500); }
    catch { setError("Clipboard is unavailable. Select and copy the text in this field."); }
  };
  return <div><div className="mb-1 flex justify-between items-center gap-2"><label className="text-xs text-slate-400">{label}</label><button type="button" className="text-xs text-violet-300 inline-flex gap-1" aria-label={`Copy ${label}`} onClick={() => void copy()}>{copied ? <Check size={12} /> : <Copy size={12} />}{copied ? "Copied" : "Copy"}</button></div>
    {multiline ? <textarea aria-label={label} rows={3} className="studio-input" value={value} onChange={e => onChange(e.target.value)} /> : <input aria-label={label} className="studio-input" value={value} onChange={e => onChange(e.target.value)} />}
    {error && <p className="text-xs text-amber-300">{error}</p>}
  </div>;
}

export function MetadataEditor({ value, onChange }: { value: ClipMetadata; onChange: (m: ClipMetadata) => void }) {
  return <details className="rounded-xl border border-slate-800 p-3"><summary className="cursor-pointer text-sm font-medium">YouTube titles, description & thumbnail ideas</summary><div className="mt-3 space-y-3">
    <p className="text-xs text-slate-500">Review all claims against the footage. These are editable suggestions, with no promise of views.</p>
    {value.titles.map((title, i) => <MetadataField key={i} label={`Title option ${i+1}`} value={title} onChange={text => onChange({ ...value, titles: value.titles.map((t, index) => index === i ? text : t) })} />)}
    <MetadataField label="Description" value={value.description} multiline onChange={description => onChange({ ...value, description })} />
    <MetadataField label="Tags (comma separated)" value={value.tags.join(", ")} onChange={text => onChange({ ...value, tags: text.split(",").map(t => t.trim()) })} />
    <MetadataField label="Thumbnail text" value={value.thumbnail_text} onChange={thumbnail_text => onChange({ ...value, thumbnail_text })} />
    <MetadataField label="Thumbnail concept" value={value.thumbnail_concept} multiline onChange={thumbnail_concept => onChange({ ...value, thumbnail_concept })} />
    <MetadataField label="Game category" value={value.game_category} onChange={game_category => onChange({ ...value, game_category })} />
    <MetadataField label="Why this clip was selected" value={value.selection_reason} multiline onChange={selection_reason => onChange({ ...value, selection_reason })} />
  </div></details>;
}

const MODES: { id: AnalysisMode; name: string; description: string }[] = [
  { id: "cinematic", name: "Cinematic", description: "Story & cutscenes · 5–10 minutes" },
  { id: "action", name: "Action", description: "Battles, chases & combat" },
  { id: "shorts", name: "Shorts", description: "15–40 seconds · phone format" },
  { id: "custom", name: "Custom", description: "Your scene idea & clip length" },
];

export function GamingHighlights({ choice, onChoice, onQueue, onManual, onSettings, catalogRevision = 0 }: { choice: ProviderChoice; onChoice: (c: ProviderChoice) => void; onQueue: (clips: ExportClip[]) => void; onManual: () => void; onSettings?: () => void; catalogRevision?: number }) {
  const [source, setSource] = useState<SourceInfo | null>(null);
  const [mode, setMode] = useState<AnalysisMode>("cinematic");
  const [prompt, setPrompt] = useState("");
  const [rangeStart, setRangeStart] = useState(0);
  const [rangeEnd, setRangeEnd] = useState(0);
  const [minimum, setMinimum] = useState(30);
  const [maximum, setMaximum] = useState(180);
  const [count, setCount] = useState(5);
  const [audio, setAudio] = useState(true);
  const [smartCuts, setSmartCuts] = useState(false);
  const [consent, setConsent] = useState(false);
  const [modelInfo, setModelInfo] = useState<ModelInfo | null>(null);
  const [estimateBusy, setEstimateBusy] = useState(false);
  const [usageRevision, setUsageRevision] = useState(0);
  const [usageError, setUsageError] = useState("");
  const [estimate, setEstimate] = useState<AnalysisEstimate | null>(null);
  const [job, setJob] = useState<AnalysisStatus | null>(null);
  const [jobRequest, setJobRequest] = useState<AnalysisRequest | null>(null);
  const [drafts, setDrafts] = useState<ExportClip[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [removals, setRemovals] = useState<Removal[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const active = busy || (!!job && !["ready", "error", "cancelled"].includes(job.stage));
  const request = useMemo<AnalysisRequest>(() => ({ ...choice, source_id: source?.id || "", mode, prompt,
    range_start: rangeStart, range_end: rangeEnd || undefined, min_duration: minimum, max_duration: maximum,
    clip_count: count, include_audio: audio, propose_removals: smartCuts, cloud_consent: consent, refresh: false }),
  [choice, source?.id, mode, prompt, rangeStart, rangeEnd, minimum, maximum, count, audio, smartCuts, consent]);
  const requestKey = JSON.stringify({ ...request, cloud_consent: false });
  useEffect(() => {
    let stopped = false;
    setEstimate(null); setConsent(false); setUsageError(""); setEstimateBusy(false);
    if (!source || !choice.model.trim() || !Number.isFinite(rangeStart) || !Number.isFinite(rangeEnd)) return;
    const timer = setTimeout(() => {
      setEstimateBusy(true);
      void estimateAnalysis({ ...request, cloud_consent: false }).then(next => {
        if (!stopped) setEstimate(next);
      }).catch(e => { if (!stopped) setUsageError(e instanceof Error ? e.message : "Could not check expected usage"); })
        .finally(() => { if (!stopped) setEstimateBusy(false); });
    }, 350);
    return () => { stopped = true; clearTimeout(timer); };
  }, [requestKey, catalogRevision, usageRevision]);
  const cloudApprovalNeeded = estimate?.requires_cloud_consent ?? choice.provider !== "ollama";
  const compatible = choice.provider === "ollama" || (modelInfo?.capabilities.image === true && modelInfo?.capabilities.text !== false);

  useEffect(() => {
    try {
      const saved = localStorage.getItem("streamcut-analysis");
      if (!saved) return;
      const { id, request: oldRequest } = JSON.parse(saved) as { id: string; request: AnalysisRequest };
      void Promise.all([getAnalysis(id), loadSources()]).then(([status, sources]) => {
        const src = sources.find(s => s.id === status.source_id);
        if (!src) return;
        setSource(src); setRangeStart(oldRequest.range_start); setRangeEnd(oldRequest.range_end ?? src.duration);
        setMode(oldRequest.mode); setPrompt(oldRequest.prompt); setJobRequest(oldRequest); setJob(status);
        setRemovals(status.removals);
        setDrafts(status.clips.map(c => cinematicClip(src, c, oldRequest.mode === "shorts")));
        setSelected(status.clips.map(c => c.id));
      }).catch(() => {});
    } catch { /* Local history is optional. */ }
  }, []);

  useEffect(() => {
    if (!job || ["ready", "error", "cancelled"].includes(job.stage)) return;
    let disposed = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const next = await getAnalysis(job.id);
        if (disposed) return;
        setJob(next); setError("");
        if (next.stage === "ready") {
          if (source) setDrafts(next.clips.map(c => cinematicClip(source, c, jobRequest?.mode === "shorts")));
          setSelected(next.clips.map(c => c.id)); setRemovals(next.removals); return;
        }
        if (["error", "cancelled"].includes(next.stage)) return;
      } catch (e) { if (disposed) return; setError(`Progress connection interrupted; retrying. ${e instanceof Error ? e.message : ""}`); }
      timer = setTimeout(poll, 1500);
    };
    timer = setTimeout(poll, 400);
    return () => { disposed = true; clearTimeout(timer); };
  }, [job?.id, job?.stage, source?.id, jobRequest?.mode]);

  const analyze = async () => {
    setBusy(true); setError("");
    try {
      const status = await startAnalysis({ ...request, approval_id: estimate?.approval_id });
      setJob(status); setJobRequest(request); setDrafts([]); setSelected([]); setRemovals([]);
      try { localStorage.setItem("streamcut-analysis", JSON.stringify({ id: status.id, request })); } catch { /* Optional recovery. */ }
    } catch (e) { setError(e instanceof Error ? e.message : "Could not start analysis"); }
    finally { setBusy(false); }
  };
  const queue = () => {
    if (!source) return;
    const chosen = drafts.filter(c => selected.includes(c.id));
    if (!chosen.length || chosen.some(c => !validClip(c, source))) { setError("Select clips with valid times before adding them to the queue."); return; }
    if (removals.some(r => r.status === "approved" && (!Number.isFinite(r.start) || !Number.isFinite(r.end) || r.start < 0 || r.end <= r.start || r.end > source.duration))) { setError("Check the approved removal times."); return; }
    onQueue(chosen.map(c => ({ ...c, cuts: removals.filter(r => r.status === "approved" && r.start < c.end && r.end > c.start).map(r => ({ start: String(Math.max(c.start, r.start)), end: String(Math.min(c.end, r.end)), reason: r.reason })) })));
  };

  return <div className="space-y-5">
    <div className="studio-hero"><span className="studio-kicker"><ScanEye size={15} />AI GAMING HIGHLIGHT FINDER</span><h1>Find the moments worth keeping.</h1><p>Story sequences, combat, and shorts from real visual evidence. Review the footage and make every edit yours.</p></div>
    <div className="grid gap-5 xl:grid-cols-[minmax(320px,0.85fr)_minmax(0,1.5fr)]">
      <div className="space-y-5">
        <SourcePicker step={1} source={source} disabled={active} onSource={src => { setSource(src); setRangeStart(0); setRangeEnd(src.duration); setJob(null); setDrafts([]); setRemovals([]); setSelected([]); }} />
        <fieldset disabled={active} className="studio-card space-y-4 disabled:opacity-60">
          <div className="studio-section-heading"><span className="studio-step">2</span><div><h2>Choose a mode</h2><p className="studio-help">Tell us what kind of moment you want to keep.</p></div></div>
          <div className="grid grid-cols-2 gap-3">{MODES.map(m => <button type="button" key={m.id} aria-pressed={mode === m.id} onClick={() => setMode(m.id)} className={`rounded-xl border p-4 text-left transition ${mode === m.id ? "border-violet-400 bg-violet-500/15 text-violet-100" : "border-slate-700 bg-slate-900/50 text-slate-300 hover:border-violet-400/50"}`}><strong className="text-sm">{m.name}</strong><span className="block mt-2 text-xs leading-relaxed text-slate-400">{m.description}</span></button>)}</div>
          {mode === "custom" && <label className="studio-label">Describe the scenes you want<textarea className="studio-input" rows={3} maxLength={3000} value={prompt} onChange={e => setPrompt(e.target.value)} placeholder="Find quiet story scenes with dialogue. Keep the whole conversation." /></label>}
          <button type="button" className="text-sm text-violet-300 underline underline-offset-4" onClick={onManual}>Prefer exact times? Open Manual Editor</button>
        </fieldset>
        <fieldset disabled={active} className="studio-card space-y-5 disabled:opacity-60">
          <div className="studio-section-heading"><span className="studio-step">3</span><div><h2>Choose clips, length & AI</h2><p className="studio-help">Use your saved model or explicitly choose another. No paid model is selected for you.</p></div></div>
          <label className="studio-label">Number of clips<input className="studio-input" type="number" min={1} max={20} value={count} onChange={e => setCount(Math.max(1, Math.min(20, Number(e.target.value))))} /></label>
          {(mode === "custom" || mode === "action") ? <div className="grid grid-cols-2 gap-3"><label className="studio-label">Minimum length (seconds)<input className="studio-input" type="number" min={1} max={3600} value={minimum} onChange={e => setMinimum(Number(e.target.value))} /></label><label className="studio-label">Maximum length (seconds)<input className="studio-input" type="number" min={minimum} max={3600} value={maximum} onChange={e => setMaximum(Number(e.target.value))} /></label></div> : <p className="rounded-lg border border-slate-700 bg-slate-900/60 p-3 text-sm text-slate-300">{mode === "cinematic" ? "Cinematic length: 5–10 minutes. Choose at least 5 minutes of source footage." : "Shorts length: 15–40 seconds. Clips start with a full-frame vertical layout."}</p>}
          <AIModelPicker choice={choice} onChange={onChoice} onInfo={setModelInfo} onConfigure={onSettings} disabled={active} revision={catalogRevision} />
          {!choice.model && <p className="studio-help">Open Settings to save a key, refresh models, choose one and test image support.</p>}
          <details className="rounded-xl border border-slate-700 p-4"><summary className="cursor-pointer text-sm font-medium">Advanced Settings</summary><div className="mt-4 space-y-4">
            <p className="studio-help">Try a short range first. Times refer to the original video.</p>
            <div className="grid grid-cols-2 gap-3"><TimeInput label="Analyze from" value={rangeStart} onChange={setRangeStart} /><TimeInput label="Analyze until" value={rangeEnd} onChange={setRangeEnd} /></div>
            <label className="studio-check"><input type="checkbox" checked={audio} onChange={e => setAudio(e.target.checked)} />Use dialogue/audio when available</label>
            <p className="studio-help">Native audio is sent only when supported. Otherwise local speech recognition can prepare timestamped text for compatible cloud models. Ollama retains measured audio activity.</p>
            <label className="studio-check"><input type="checkbox" checked={smartCuts} onChange={e => setSmartCuts(e.target.checked)} />Suggest loading screens, menus and inactive parts for review</label>
            <p className="studio-help">Nothing is removed until you approve it. Cinematic mode adds no automatic music, memes, subtitles or zooms.</p>
          </div></details>
        </fieldset>
        <section className="studio-card space-y-4">
          <div className="studio-section-heading"><span className="studio-step">4</span><div><h2>Find My Highlights</h2><p className="studio-help">Review the expected usage, then start real analysis.</p></div></div>
          {estimateBusy && <p role="status" className="text-sm text-violet-200">Checking expected usage… no AI generation has started.</p>}
          {usageError && <p role="alert" className="studio-error">{usageError}</p>}
          {source && choice.model && <button type="button" className="studio-button secondary text-xs" disabled={active || estimateBusy} onClick={() => setUsageRevision(value => value+1)}>Refresh usage review</button>}
          {!estimate && !estimateBusy && !usageError && <p className="studio-help">Load a video and choose a model to see expected usage here.</p>}
          {estimate && <div className="space-y-4 text-sm text-slate-400">
            <p className="rounded-lg bg-violet-500/10 p-3 text-violet-100">Up to {estimate.provider_requests} requests · {estimate.frames} frames{estimate.audio_seconds > 0 ? ` · ${formatSeconds(estimate.audio_seconds)} native audio` : ""}</p>
            {estimate.tasks?.map((task, index) => <div className="rounded-lg border border-slate-700 p-3 space-y-1" key={index}><p className="text-sm text-slate-200">{task.task} · {task.requests} request(s)</p><p className="break-all text-xs">{task.provider} / {task.model}</p><p className="text-xs text-violet-200">{task.is_free === true ? "Free in provider catalog (quotas still apply)" : task.is_free === false ? "Paid model" : "Price not verified; check provider billing"}</p>{task.token_budget_cost_usd != null && <p className="text-xs">Token-budget scenario: ${task.token_budget_cost_usd.toFixed(6)} using {task.input_token_budget_per_request} input tokens and up to {task.output_token_cap} output tokens per request. {task.cost_note}</p>}</div>)}
            <p className="studio-help">{estimate.warning}</p><p className="studio-help">{estimate.data_sent}</p>
            {estimate.local_transcription && <p className="text-xs text-amber-200">Local Whisper may download/load its speech model on first use. This step can take time and makes no extra cloud speech-recognition call.</p>}
            {!estimate.cached_source && <p className="text-xs text-amber-200">The full YouTube source downloads once to your computer for reuse. Long videos need free disk space.</p>}
            {cloudApprovalNeeded && <label className="studio-check text-slate-100"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />I approve sending the described evidence to the listed providers and understand charges or quotas may apply.</label>}
            <button type="button" className="studio-button w-full" disabled={active || !compatible || (cloudApprovalNeeded && !consent)} onClick={() => void analyze()}><Sparkles size={17} />{busy ? "Starting analysis…" : job?.stage === "error" || job?.stage === "cancelled" ? "Retry Find My Highlights" : "Find My Highlights"}</button>
          </div>}
          {error && <p role="alert" className="studio-error">{error}</p>}
        </section>
      </div>
      <div className="space-y-5 min-w-0">
        <section className="studio-card"><div className="studio-section-heading"><span className="studio-step">5</span><div><h2>Review & export your clips</h2><p className="studio-help">Preview the footage, check times and descriptions, then select what you want to export.</p></div></div></section>
        {job ? <section className="studio-card space-y-3" aria-live="polite"><div className="flex justify-between gap-3"><h2 className="font-semibold">Analysis · {job.stage}</h2>{active && <button type="button" className="text-xs text-rose-300 flex items-center gap-1" onClick={() => void cancelAnalysis(job.id).then(setJob).catch(e => setError(String(e)))}><Square size={12} />Cancel analysis</button>}</div><progress max={100} value={job.progress} className="w-full accent-violet-500" /><p className="text-sm text-slate-300">{job.message}</p><p className="text-xs text-slate-500">{job.completed_chunks}/{job.total_chunks} chunks complete · {job.requests_completed} provider requests · {job.progress.toFixed(0)}%</p>{job.error && <p role="alert" className="studio-error">{job.error}</p>}{job.usage && job.usage.length > 0 && <details className="rounded-lg border border-slate-700 p-3"><summary className="cursor-pointer text-xs">Actual provider usage returned by completed requests</summary>{job.usage.map((usage, index) => <p className="mt-2 text-xs text-slate-400" key={index}>{usage.provider} / {usage.model}: {usage.input_tokens} input, {usage.output_tokens} output tokens{usage.cost_usd != null ? ` · $${usage.cost_usd.toFixed(6)} (${usage.cost_source})` : " · cost not returned; check provider billing"}</p>)}</details>}{job.warnings.map((warning, i) => <p className="text-xs text-amber-200" key={i}>{warning}</p>)}</section> : <section className="studio-card py-12 text-center"><Wand2 className="mx-auto text-violet-400 mb-4" size={34} /><h2 className="font-semibold">Your highlight shortlist starts here</h2><p className="mx-auto mt-2 max-w-md text-sm text-slate-500">Load gameplay, choose a mode, and check usage. Results appear only after real source evidence has been analyzed.</p></section>}
        {removals.length > 0 && <section className="studio-card space-y-3"><h2 className="font-semibold">Suggested removals · approval required</h2><p className="text-xs text-slate-400">Approve, reject, or edit each range. Only approved ranges are sent to the export queue.</p>
          {removals.map(r => <div className="rounded-lg border border-slate-800 p-3 space-y-2" key={r.id}><div className="flex justify-between gap-3"><span className="text-sm capitalize">{r.kind.split("_").join(" ")}</span><select aria-label={`Decision for removal at ${formatSeconds(r.start)}`} className="studio-input max-w-36" value={r.status} onChange={e => setRemovals(prev => prev.map(x => x.id === r.id ? { ...x, status: e.target.value as Removal["status"] } : x))}><option value="pending">Review</option><option value="approved">Approve</option><option value="rejected">Reject</option></select></div><p className="text-xs text-slate-400">{r.reason}</p><div className="grid grid-cols-2 gap-3"><TimeInput label="Remove from" value={r.start} onChange={start => setRemovals(prev => prev.map(x => x.id === r.id ? { ...x, start } : x))} /><TimeInput label="Remove until" value={r.end} onChange={end => setRemovals(prev => prev.map(x => x.id === r.id ? { ...x, end } : x))} /></div>{source && <SourcePreview sourceId={source.id} start={r.start} end={r.end} />}</div>)}
        </section>}
        {drafts.length > 0 && <div className="studio-card flex flex-wrap items-center justify-between gap-3 sticky top-[124px] z-10"><label className="flex gap-2 text-sm"><input type="checkbox" checked={selected.length === drafts.length} onChange={e => setSelected(e.target.checked ? drafts.map(c => c.id) : [])} />Select all ({selected.length}/{drafts.length})</label><button type="button" disabled={!selected.length} className="studio-button" onClick={queue}>Add selected clips to Batch Export</button></div>}
        {drafts.map((clip, index) => <article key={clip.id} className="studio-card space-y-4"><div className="flex items-start justify-between gap-3"><label className="font-semibold flex gap-2"><input type="checkbox" checked={selected.includes(clip.id)} onChange={e => setSelected(prev => e.target.checked ? [...prev, clip.id] : prev.filter(id => id !== clip.id))} />Clip {index+1} · {Number.isFinite(clip.end-clip.start) ? formatSeconds(clip.end-clip.start) : "Check times"}</label><span className="text-xs text-violet-300">{Math.round((job?.clips.find(c => c.id === clip.id)?.confidence ?? 0)*100)}% model confidence</span></div>
          <p className="text-sm text-slate-400">{job?.clips.find(c => c.id === clip.id)?.description}</p>
          <ClipExportSettings clip={clip} source={source} onChange={updated => setDrafts(prev => prev.map(c => c.id === updated.id ? updated : c))} />
          <div className="relative h-5 overflow-hidden rounded bg-violet-500/15" aria-label="Proposed removals on clip timeline">{validClip(clip) && removals.filter(r => r.status !== "rejected" && r.start < clip.end && r.end > clip.start && r.end > r.start).map(r => <div key={r.id} title={`${r.kind}: ${formatSeconds(r.start)} to ${formatSeconds(r.end)} (${r.status})`} className={`absolute h-full ${r.status === "approved" ? "bg-rose-500/70" : "bg-amber-400/50"}`} style={{ left: `${100*(Math.max(clip.start, r.start)-clip.start)/(clip.end-clip.start)}%`, width: `${100*(Math.min(clip.end, r.end)-Math.max(clip.start, r.start))/(clip.end-clip.start)}%` }} />)}</div>
          <p className="text-[11px] text-slate-500">Timeline: purple = keep · amber = proposed removal · red = approved removal</p>
          <SourcePreview sourceId={clip.source_id} start={clip.start} end={clip.end} />
          {clip.metadata && <MetadataEditor value={clip.metadata} onChange={metadata => setDrafts(prev => prev.map(c => c.id === clip.id ? { ...c, metadata } : c))} />}
        </article>)}
      </div>
    </div>
  </div>;
}
