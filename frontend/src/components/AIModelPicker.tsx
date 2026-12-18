import { useEffect, useState } from "react";
import { RefreshCw, Search } from "lucide-react";
import { listAIModels, readAISettings } from "../studioApi";
import type { ModelInfo, ProviderChoice, ProviderId } from "../studioTypes";

export const AI_PROVIDERS: { id: ProviderId; name: string }[] = [
  { id: "gemini", name: "Google Gemini" }, { id: "openrouter", name: "OpenRouter" },
  { id: "openai", name: "OpenAI" }, { id: "ollama", name: "Local Ollama (existing workflow)" },
];

export function modelPrice(model: ModelInfo | null) {
  if (!model) return "Pricing not available";
  if (model.provider === "ollama") return "Local processing · no cloud API bill";
  if (model.is_free === true) return "Free in current catalog · quotas may apply";
  if (model.pricing.prompt != null && model.pricing.completion != null) {
    const usd = (value: string) => (Number(value)*1_000_000).toLocaleString("en-US", { maximumFractionDigits: 6 });
    return `Paid · $${usd(model.pricing.prompt)} input / $${usd(model.pricing.completion)} output per million tokens`;
  }
  return "Price not advertised · do not assume this model is free";
}

export function AIModelPicker({ choice, onChange, purpose = "analysis", disabled = false, revision = 0, showProvider = true, onInfo, onConfigure, enabled = true }: {
  choice: ProviderChoice; onChange: (c: ProviderChoice) => void; purpose?: "analysis" | "text"; disabled?: boolean; revision?: number;
  showProvider?: boolean; onInfo?: (m: ModelInfo | null) => void; onConfigure?: () => void; enabled?: boolean;
}) {
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [saved, setSaved] = useState<Partial<Record<ProviderId, string>>>({});
  const [suggestions, setSuggestions] = useState<ProviderChoice[]>([]);
  const [query, setQuery] = useState("");
  const [manual, setManual] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    void readAISettings().then(data => setSaved(Object.fromEntries(data.providers.map(p => [p.id, p.selected_model])))).catch(() => {});
  }, [revision]);
  useEffect(() => {
    let cancelled = false;
    setModels([]); setError(""); setQuery("");
    if (!enabled) { setLoading(false); return; }
    setLoading(true);
    void listAIModels(choice.provider, refresh > 0).then(data => {
      if (cancelled) return;
      setModels(data.models); setSuggestions(data.compatible_saved_models);
    }).catch(e => { if (!cancelled) setError(e instanceof Error ? e.message : "Could not load models"); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [choice.provider, revision, refresh, enabled]);
  const selected = models.find(m => m.id === choice.model) ?? null;
  useEffect(() => { onInfo?.(selected); }, [selected, onInfo]);
  const update = (next: ProviderChoice) => {
    setSaved(prev => ({ ...prev, [choice.provider]: choice.model, [next.provider]: next.model }));
    onChange(next);
  };
  const filtered = models.filter(m => `${m.id} ${m.name} ${m.owner}`.toLowerCase().includes(query.toLowerCase()));
  const badVision = purpose === "analysis" && choice.provider !== "ollama" && (selected?.capabilities.image !== true || selected?.capabilities.text === false);
  return <div className="space-y-4 min-w-0">
    {showProvider && <label className="studio-label">AI provider<select className="studio-input" value={choice.provider} disabled={disabled} onChange={e => { const provider = e.target.value as ProviderId; setManual(false); update({ provider, model: saved[provider] ?? "" }); }}>{AI_PROVIDERS.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>}
    <div className="flex flex-wrap items-end gap-2"><label className="studio-label flex-1 min-w-40"><span className="inline-flex items-center gap-2"><Search size={13} />Search available models</span><input className="studio-input" placeholder="Search by model or maker" aria-label="Search available models" value={query} disabled={disabled || loading} onChange={e => setQuery(e.target.value)} /></label><button type="button" className="studio-button secondary" disabled={disabled || loading || !enabled} onClick={() => setRefresh(x => x+1)}><RefreshCw size={14} className={loading ? "animate-spin" : ""} />{loading ? "Loading…" : "Refresh models"}</button></div>
    <label className="studio-label">Available model<select className="studio-input" aria-label="Available AI model" value={choice.model} disabled={disabled || loading || !enabled} onChange={e => { setManual(false); update({ ...choice, model: e.target.value }); }}>
      <option value="">Choose a model — nothing is selected automatically</option>
      {choice.model && !filtered.some(m => m.id === choice.model) && <option value={choice.model}>{choice.model} (current/manual choice)</option>}
      {filtered.map(m => <option key={m.id} value={m.id}>{m.name} · {m.owner} · {m.is_free === true ? "Free" : m.is_free === false ? "Paid" : "Price unknown"}</option>)}
    </select></label>
    <label className="studio-check"><input type="checkbox" checked={manual} disabled={disabled} onChange={e => setManual(e.target.checked)} />Enter a model ID manually</label>
    {manual && <label className="studio-label">Exact model identifier<input className="studio-input font-mono" aria-label="Manual model identifier" value={choice.model} placeholder="Paste the model ID from the provider" disabled={disabled} onChange={e => update({ ...choice, model: e.target.value.trim() })} /><span className="studio-help">This field is for a model ID, never an API key. Unlisted models need a compatibility test.</span></label>}
    {!enabled && <p className="studio-help">Save an API key first, then refresh the provider's model list.</p>}
    {error && <p role="alert" className="studio-error">{error}</p>}
    {selected && <div className="rounded-xl border border-violet-400/20 bg-violet-500/5 p-4 space-y-3"><div><p className="font-medium text-sm break-words">{selected.name}</p><p className="text-xs text-slate-400 mt-1 break-all">{selected.id} · maker: {selected.owner || selected.provider}</p></div>
      <div className="flex flex-wrap gap-2">{(["text", "image", "audio", "video"] as const).map(cap => <span key={cap} className={`rounded-full border px-2.5 py-1 text-xs ${selected.capabilities[cap] === true ? "border-emerald-500/25 text-emerald-200" : selected.capabilities[cap] === false ? "border-slate-700 text-slate-500" : "border-amber-500/20 text-amber-200"}`}>{cap === "image" ? "Images" : cap === "video" ? "Direct video" : cap[0].toUpperCase()+cap.slice(1)}: {selected.capabilities[cap] === true ? "supported" : selected.capabilities[cap] === false ? "not supported" : "not verified"}</span>)}<span className="rounded-full border border-slate-700 px-2.5 py-1 text-xs text-slate-400">Multimodal: {selected.capabilities.image && selected.capabilities.text ? "images + text" : "check capabilities"}</span></div>
      <p className="text-xs text-violet-200">{modelPrice(selected)}</p><p className="studio-help">{selected.capabilities.source} The highlight workflow uses sampled frames and supported audio/transcripts, not direct video upload.</p>
      {selected.pricing.image != null && <p className="studio-help">Catalog image fee: ${selected.pricing.image} per provider-defined image unit. Check provider billing for any additional fees.</p>}
    </div>}
    {purpose === "text" && selected?.capabilities.text === false && <p role="alert" className="studio-error">This model does not advertise text generation. Choose a text-capable model for metadata, editing instructions or transcript preparation.</p>}
    {choice.model && badVision && <div className="rounded-lg border border-amber-500/25 bg-amber-500/5 p-3 text-xs text-amber-100 space-y-2"><p>{selected?.capabilities.image === false || selected?.capabilities.text === false ? "This model does not support the image + text workflow required to find visual gameplay highlights." : "Image support is not verified. Test an image + text connection in Settings before analyzing gameplay."}</p>{onConfigure && <button type="button" className="underline text-violet-200" onClick={onConfigure}>Open AI Settings</button>}{suggestions.filter(s => s.provider !== choice.provider || s.model !== choice.model).map(s => <button type="button" key={`${s.provider}/${s.model}`} className="block underline" disabled={disabled} onClick={() => update(s)}>Use saved compatible model: {s.provider} / {s.model}</button>)}</div>}
  </div>;
}
