import { useEffect, useState } from "react";
import { CheckCircle2, Settings2 } from "lucide-react";
import { providerInfo, testProvider } from "../studioApi";
import type { ProviderChoice, ProviderInfo } from "../studioTypes";
import type { AIMode, HealthInfo } from "../types";

export function StudioSettings({ choice, onChoice, aiMode, onAiMode, geminiModel, onGeminiModel, ollamaModel, onOllamaModel, transcriber, onTranscriber, health }: {
  choice: ProviderChoice; onChoice: (c: ProviderChoice) => void; aiMode: AIMode; onAiMode: (v: AIMode) => void;
  geminiModel: string; onGeminiModel: (v: string) => void; ollamaModel: string; onOllamaModel: (v: string) => void;
  transcriber: "auto" | "gemini" | "faster_whisper"; onTranscriber: (v: "auto" | "gemini" | "faster_whisper") => void; health: HealthInfo | null;
}) {
  const [info, setInfo] = useState<ProviderInfo | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [consent, setConsent] = useState(false);
  useEffect(() => { void providerInfo().then(setInfo).catch(e => setError(String(e))); }, []);
  const test = async () => {
    setBusy(true); setError(""); setMessage("");
    try { const result = await testProvider(choice, consent); setMessage(`${result.message} Test image result: ${result.test_result}.`); }
    catch (e) { setError(e instanceof Error ? e.message : "Connection test failed"); }
    finally { setBusy(false); }
  };
  return <div className="space-y-5 max-w-5xl mx-auto">
    <div className="studio-hero"><span className="studio-kicker"><Settings2 size={15} />SETTINGS</span><h1>Your models. Your workflow.</h1><p>Choose cloud or local AI. API keys stay in the backend environment and are never returned to this screen.</p></div>
    <section className="studio-card space-y-4"><h2 className="font-semibold">Gaming analysis provider</h2><div className="grid gap-4 sm:grid-cols-2">
      <label className="text-xs text-slate-400">Provider<select className="studio-input mt-1" value={choice.provider} onChange={e => { onChoice({ provider: e.target.value as ProviderChoice["provider"], model: e.target.value === "gemini" ? info?.gemini_model || "gemini-3.5-flash-lite" : info?.ollama_model || "llava:7b" }); setConsent(false); setMessage(""); }}><option value="gemini">Gemini (cloud)</option><option value="ollama">Ollama (local vision)</option></select></label>
      <label className="text-xs text-slate-400">Model ID<input className="studio-input mt-1" value={choice.model} onChange={e => { onChoice({ ...choice, model: e.target.value }); setConsent(false); setMessage(""); }} /></label>
    </div><p className="text-sm text-slate-400">{choice.provider === "gemini" ? "Uses timestamped frames plus chunk audio when enabled. Select a model that supports image/audio input and structured output." : "Requires an installed vision model. Frames and measured audio activity are analyzed; this adapter does not transcribe or listen to dialogue."}</p>
      <div className="rounded-xl bg-violet-500/10 p-4 text-sm text-violet-200 space-y-2"><p className="flex gap-2 items-center"><CheckCircle2 size={16} />Gemini key: {info?.gemini_configured ? "configured on backend" : "not configured"}</p><p className="font-mono text-xs">Set GEMINI_API_KEY in the project root .env and restart the backend.</p><p className="text-xs">Do not paste keys into model names, prompts, or source links. Keys are not stored in browser storage.</p></div>
      {info?.ollama.models.length ? <p className="text-xs text-slate-400">Installed Ollama models: {info.ollama.models.join(", ")} (not all are vision models).</p> : <p className="text-xs text-slate-500">No local models detected. Start Ollama and install a vision model to use local analysis.</p>}
      {choice.provider === "gemini" && <label className="flex gap-2 text-xs text-amber-200"><input type="checkbox" checked={consent} onChange={e => setConsent(e.target.checked)} />I approve one small image request to test this model. Provider charges/quota may apply.</label>}
      <button type="button" className="studio-button" disabled={busy || !choice.model.trim() || (choice.provider === "gemini" && !consent)} onClick={() => void test()}>{busy ? "Testing a real vision request…" : "Test provider connection"}</button>
      {message && <p role="status" className="text-sm text-emerald-300">{message}</p>}{error && <p role="alert" className="studio-error">{error}</p>}
    </section>
    <section className="studio-card space-y-4"><h2 className="font-semibold">Manual editor AI & subtitles</h2><p className="text-xs text-slate-500">The timestamp-based editor works without an AI key. These settings apply when you request AI planning or subtitles in the original editors.</p><div className="grid gap-4 sm:grid-cols-2">
      <label className="text-xs text-slate-400">Planning provider<select className="studio-input mt-1" value={aiMode} onChange={e => onAiMode(e.target.value as AIMode)}><option value="gemini">Gemini</option><option value="ollama">Ollama</option></select></label>
      <label className="text-xs text-slate-400">Planning model<input className="studio-input mt-1" value={aiMode === "gemini" ? geminiModel : ollamaModel} onChange={e => aiMode === "gemini" ? onGeminiModel(e.target.value) : onOllamaModel(e.target.value)} /></label>
      <label className="text-xs text-slate-400">Subtitle provider<select className="studio-input mt-1" value={transcriber} onChange={e => onTranscriber(e.target.value as "auto" | "gemini" | "faster_whisper")}><option value="auto">Choose automatically</option><option value="gemini">Gemini (cloud audio; provider usage applies)</option><option value="faster_whisper">Local faster-whisper</option></select></label>
    </div></section>
    <section className="studio-card space-y-3"><h2 className="font-semibold">Processing & hardware</h2><p className="text-sm text-slate-400">Encoder: <span className="text-violet-300">{health?.encoder || "Backend not connected"}</span></p><p className="text-xs text-slate-500">{info?.chunk_seconds ?? "…"} second chunks · {info?.frames_per_chunk ?? "…"} frames/chunk · up to {info?.max_hours ?? "…"} hours/analysis · {info?.max_source_upload_mb ?? "…"} MB/source upload.</p><p className="text-xs text-slate-500">Configure ANALYSIS_CHUNK_SECONDS, ANALYSIS_FRAMES_PER_CHUNK, ANALYSIS_MAX_HOURS and MAX_SOURCE_UPLOAD_MB in the backend environment. Optional enhancement tools remain under the existing editor quality controls.</p><p className="text-xs text-amber-200">Frame sampling can miss quick events. A model may misread a scene; review all suggestions and precise boundaries. Automatic character tracking and verified mission recognition are not applied.</p></section>
  </div>;
}
