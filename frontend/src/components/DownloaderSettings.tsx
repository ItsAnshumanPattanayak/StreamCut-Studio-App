import { useState } from "react";

interface UpdateInfo { installed: string; latest: string; update_available: boolean; backend_uses: string; ejs: string; node: string; ffmpeg: string; message: string; update_command: string; uv_update_command: string }

export function DownloaderSettings() {
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState<UpdateInfo | null>(null);
  const [error, setError] = useState("");
  const check = async () => {
    setBusy(true); setError("");
    try {
      const response = await fetch("/api/downloader/updates", { headers: { "X-StreamCut-Client": "studio" } });
      const data = await response.json();
      if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Update check failed. Try again.");
      setInfo(data);
    } catch (e) { setError(e instanceof Error ? e.message : "Check your connection and retry."); }
    finally { setBusy(false); }
  };
  return <section className="studio-card space-y-4"><h2 className="font-semibold">YouTube downloader</h2><p className="studio-help">YouTube changes can affect downloading. Check the backend's actual package and tools here. Source downloads default to a 1080p limit; final export resolution is chosen in the editors.</p>
    <button type="button" className="studio-button secondary" disabled={busy} onClick={() => void check()}>{busy ? "Checking official release…" : "Check for yt-dlp Updates"}</button>
    {error && <p role="alert" className="studio-error">{error}</p>}
    {info && <div className="space-y-3"><p role="status" className={info.update_available ? "text-amber-200 text-sm" : "text-emerald-200 text-sm"}>Installed: {info.installed} · Latest: {info.latest} · {info.update_available ? "Update available" : "Up to date"}</p><p className="studio-help">{info.backend_uses}. {info.message}</p>
      <details className="rounded-lg border border-slate-700 p-3"><summary className="text-sm">Tool details & update instructions</summary><div className="mt-3 space-y-3 text-xs text-slate-400"><p>JavaScript support (EJS): {info.ejs} · Node: {info.node}</p><p className="break-words">{info.ffmpeg}</p><p>From the project root, update this backend environment, then restart the backend:</p><pre className="overflow-x-auto whitespace-pre-wrap break-all rounded bg-black/30 p-3">{info.update_command}</pre><p>If the environment has no pip, use uv:</p><pre className="overflow-x-auto whitespace-pre-wrap break-all rounded bg-black/30 p-3">{info.uv_update_command}</pre></div></details>
    </div>}
  </section>;
}
