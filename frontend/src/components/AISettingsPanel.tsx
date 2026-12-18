import { useEffect, useState } from "react";
import { Eye, EyeOff, KeyRound, Save, ShieldCheck, Trash2, Wifi } from "lucide-react";
import { readAISettings, removeAIKey, saveAIProvider, saveAITasks, testProvider } from "../studioApi";
import type { AISettings, AITask, ProviderChoice, ProviderId } from "../studioTypes";
import type { HealthInfo } from "../types";
import { AIModelPicker, AI_PROVIDERS } from "./AIModelPicker";
import { DownloaderSettings } from "./DownloaderSettings";

const TASKS: { id: AITask; title: string; help: string }[] = [
  { id: "analysis", title: "Gameplay & cutscene analysis", help: "Needs an image-capable model. This becomes the default choice on the Highlights page." },
  { id: "metadata", title: "YouTube titles & descriptions", help: "Optional text model for clip metadata. A different choice adds requests after visual analysis." },
  { id: "editing", title: "Video editing instructions", help: "Used when you click Plan my edits in Manual Editor." },
  { id: "transcript", title: "Transcript & subtitle preparation", help: "Local speech recognition keeps the timestamps. This optional text model summarizes dialogue or prepares subtitle spelling; it can add provider charges." },
];

export function AISettingsPanel({ health, onSaved, transcriber = "auto", onTranscriber }: {
  health: HealthInfo | null; onSaved: (data: AISettings) => void;
  transcriber?: "auto" | "gemini" | "faster_whisper"; onTranscriber?: (value: "auto" | "gemini" | "faster_whisper") => void;
}) {
  const [snapshot, setSnapshot] = useState<AISettings | null>(null);
  const [provider, setProvider] = useState<ProviderId>("gemini");
  const [model, setModel] = useState("");
  const [keyInput, setKeyInput] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [testTask, setTestTask] = useState<"vision" | "text" | "audio">("vision");
  const [consent, setConsent] = useState(false);
  const [advanced, setAdvanced] = useState(false);
  const [tasks, setTasks] = useState<Partial<Record<AITask, ProviderChoice | null>>>({});
  const [revision, setRevision] = useState(0);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const row = snapshot?.providers.find(p => p.id === provider);

  useEffect(() => {
    void readAISettings().then(data => {
      setSnapshot(data); setProvider(data.default.provider); setModel(data.default.model);
      setAdvanced(data.advanced); setTasks(data.tasks);
    }).catch(e => setError(e instanceof Error ? e.message : "Could not read local AI settings"));
  }, []);
  const accept = (data: AISettings) => { setSnapshot(data); onSaved(data); setRevision(r => r+1); };
  const save = async () => {
    setBusy(true); setMessage(""); setError("");
    try {
      const data = await saveAIProvider(provider, model, keyInput.trim() || undefined);
      setKeyInput(""); setShowKey(false); accept(data);
      setMessage(model ? "Settings saved. This provider/model is your simple default unless an advanced task choice overrides it." : "Key saved securely. Refresh models, choose a model, and save again to finish setup.");
    } catch (e) { setError(e instanceof Error ? e.message : "Settings could not be saved"); }
    finally { setBusy(false); }
  };
  const remove = async () => {
    setBusy(true); setError(""); setMessage("");
    try { accept(await removeAIKey(provider)); setKeyInput(""); setShowKey(false); setMessage("Saved OS credential removed. A separately configured environment key, if present, is still available."); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not remove this key"); }
    finally { setBusy(false); }
  };
  const test = async () => {
    setBusy(true); setError(""); setMessage("");
    try {
      const result = await testProvider({ provider, model }, provider === "ollama" || consent, testTask);
      accept(await readAISettings()); setMessage(`${result.message} Test reply: ${result.test_result}`);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Connection failed");
      try { accept(await readAISettings()); } catch { /* Keep the visible connection error. */ }
    } finally { setBusy(false); }
  };
  const saveTasks = async () => {
    setBusy(true); setError(""); setMessage("");
    try { accept(await saveAITasks(advanced, tasks)); setMessage(advanced ? "Advanced task choices saved. Highlights will show every selected provider and expected request count before analysis." : "Simple workflow saved. Your default model handles analysis, metadata and editing; subtitles keep local speech recognition."); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not save task choices"); }
    finally { setBusy(false); }
  };
  return <div className="space-y-6 max-w-6xl mx-auto">
    <div className="studio-hero"><span className="studio-kicker"><ShieldCheck size={16} />AI SETTINGS</span><h1>Connect your AI, once.</h1><p>Save a key privately, choose a live model, and test it. Each provider remembers its own saved key and model. Start with one provider; advanced task choices are optional.</p></div>
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1.2fr)_minmax(280px,0.8fr)]">
      <section className="studio-card space-y-5"><div className="studio-section-heading"><span className="studio-step">1</span><div><h2>Choose a provider & save its key</h2><p className="studio-help">Keys are stored by the local backend in your OS credential store.</p></div></div>
        <label className="studio-label">AI provider<select className="studio-input" value={provider} disabled={busy} onChange={e => {
          const next = e.target.value as ProviderId; setProvider(next); setModel(snapshot?.providers.find(p => p.id === next)?.selected_model ?? "");
          setKeyInput(""); setShowKey(false); setConsent(false); setMessage(""); setError("");
        }}>{AI_PROVIDERS.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
        {provider !== "ollama" ? <div className="space-y-3"><label className="studio-label"><span className="inline-flex items-center gap-2"><KeyRound size={15} />API key</span><div className="flex flex-wrap gap-2 items-end"><input className="studio-input flex-1 min-w-44" aria-label="Private API key" type={showKey ? "text" : "password"} autoComplete="off" autoCorrect="off" spellCheck={false} value={keyInput} disabled={busy} onChange={e => setKeyInput(e.target.value)} placeholder={row?.has_key ? "Leave empty to keep your saved key" : "Enter your provider API key"} /><button type="button" className="studio-button secondary" disabled={busy} onClick={() => setShowKey(v => !v)} aria-label={showKey ? "Hide entered key" : "Show entered key"}>{showKey ? <EyeOff size={16} /> : <Eye size={16} />}{showKey ? "Hide" : "Show"}</button></div></label>
          <p className="studio-help">Saved key: <span className="font-mono text-violet-200">{row?.key_mask || "None"}</span>{row?.key_source === "environment" ? " (optional backend environment)" : row?.key_source === "saved" ? ` (${row.storage})` : ""}. Show/hide applies only to a newly entered key; saved keys are never sent back to this screen.</p>
          {row?.storage_error && <p className="studio-error">{row.storage_error}</p>}
          <button type="button" className="studio-button secondary text-rose-200" disabled={busy || row?.key_source !== "saved"} onClick={() => void remove()}><Trash2 size={14} />Remove saved key</button>
        </div> : <p className="studio-help">The existing local Ollama adapter does not require an API key. Install a vision model for gameplay analysis.</p>}
        <div className="border-t border-slate-800 pt-5 space-y-4"><div className="studio-section-heading"><span className="studio-step">2</span><div><h2>Choose a model</h2><p className="studio-help">Models are fetched from the provider. No model is selected automatically.</p></div></div>
          <AIModelPicker choice={{ provider, model }} onChange={c => { setModel(c.model); setConsent(false); }} showProvider={false} purpose={testTask === "vision" ? "analysis" : "text"} disabled={busy} revision={revision} enabled={provider === "ollama" || provider === "openrouter" || !!row?.has_key} />
        </div>
        <button type="button" className="studio-button w-full" disabled={busy || (!model && !keyInput.trim()) || (!!keyInput.trim() && !!row?.storage_error)} onClick={() => void save()}><Save size={16} />{busy ? "Working…" : "Save settings"}</button>
      </section>
      <aside className="space-y-6">
        <section className="studio-card space-y-4"><div className="studio-section-heading"><span className="studio-step">3</span><div><h2>Test the connection</h2><p className="studio-help">Test the input your task needs. Image + text support is required for highlights.</p></div></div>
          <label className="studio-label">Test type<select className="studio-input" value={testTask} disabled={busy} onChange={e => { setTestTask(e.target.value as typeof testTask); setConsent(false); }}><option value="vision">Image + text (gameplay analysis)</option><option value="text">Text only (metadata / instructions)</option><option value="audio">Native audio input (optional)</option></select></label>
          <p className="text-sm text-slate-300">Status: <span className={row?.connection.status === "connected" && row.connection.model === model ? "text-emerald-300" : "text-amber-200"}>{row?.connection.model === model ? row.connection.status.split("_").join(" ") : "Not tested for this model"}</span></p>
          {row?.connection.model === model && <p className="studio-help">{row.connection.message}</p>}
          {provider !== "ollama" && <label className="studio-check"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />Allow one small provider request. Charges, credits or rate limits may apply, including free-model quotas.</label>}
          {keyInput && <p className="studio-help">Save the newly entered key before testing or refreshing models.</p>}
          <button type="button" className="studio-button w-full" disabled={busy || !model || !!keyInput || (provider !== "ollama" && (!row?.has_key || !consent))} onClick={() => void test()}><Wifi size={16} />{busy ? "Working…" : "Test connection"}</button>
        </section>
        <section className="studio-card space-y-3"><h2 className="font-semibold">Your keys stay private</h2><ul className="list-disc pl-5 text-sm text-slate-400 space-y-2"><li>Saved through the local backend to Windows Credential Manager or a supported OS keyring.</li><li>Never stored in browser localStorage, source code, logs or Git.</li><li>Switching providers reuses that provider's saved key and model.</li><li>Model-list APIs do not always advertise image/audio/video support. Unknown is shown honestly; a test can verify the selected input.</li><li>No automatic switch to a different provider or a paid model.</li></ul></section>
        <section className="studio-card space-y-2"><h2 className="font-semibold">Video processing</h2><p className="studio-help">Encoder: {health?.encoder || "Waiting for backend"}. All existing resolutions, frame rates, manual editing and optional GPU enhancement controls remain in the editors.</p></section>
      </aside>
    </div>
    <DownloaderSettings />
    {message && <p role="status" className="studio-success">{message}</p>}{error && <p role="alert" className="studio-error">{error}</p>}
    <details className="studio-card"><summary className="cursor-pointer font-semibold">Advanced Settings · different models for different tasks</summary><div className="mt-5 space-y-5">
      <p className="studio-help">Most users can leave this off. Separate metadata or transcript models can add API requests; Highlights lists them before you approve usage.</p>
      <label className="studio-check"><input type="checkbox" checked={advanced} disabled={busy} onChange={e => setAdvanced(e.target.checked)} />Use separate models for selected tasks</label>
      {advanced && <div className="grid gap-5 lg:grid-cols-2">{TASKS.map(task => <div key={task.id} className="rounded-xl border border-slate-700/70 p-4 space-y-3"><h3 className="font-medium text-sm">{task.title}</h3><p className="studio-help">{task.help}</p><label className="studio-check"><input type="checkbox" disabled={busy} checked={!!tasks[task.id]} onChange={e => setTasks(prev => ({ ...prev, [task.id]: e.target.checked ? { provider: snapshot?.default.provider ?? "gemini", model: snapshot?.default.model ?? "" } : null }))} />Choose a separate provider/model</label>
        {tasks[task.id] ? <AIModelPicker choice={tasks[task.id]!} onChange={c => setTasks(prev => ({ ...prev, [task.id]: c }))} purpose={task.id === "analysis" ? "analysis" : "text"} disabled={busy} revision={revision} /> : <p className="studio-help">{task.id === "transcript" ? "Keep local speech recognition without extra AI text preparation." : "Use the simple default (metadata can reuse the analysis reply)."}</p>}
      </div>)}</div>}
      <button type="button" className="studio-button secondary" disabled={busy || (advanced && Object.values(tasks).some(c => c && !c.model))} onClick={() => void saveTasks()}><Save size={15} />Save task choices</button>
      {onTranscriber && <label className="studio-label">Original editors: speech recognition<select className="studio-input max-w-xl" value={transcriber} onChange={e => onTranscriber(e.target.value as typeof transcriber)}><option value="auto">Automatic (existing Gemini / local behavior)</option><option value="faster_whisper">Local faster-whisper</option><option value="gemini">Gemini audio (cloud usage applies)</option></select></label>}
    </div></details>
  </div>;
}
