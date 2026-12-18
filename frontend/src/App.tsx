import { useEffect, useRef, useState } from "react";
import { deleteMedia, fetchHealth, fetchMetadata, generateEditPlan, listMedia, renameMedia, startRenderJob, startVerticalBatch, fetchVerticalBatch, uploadMedia } from "./api";
import { FullDownloadFallback } from "./components/FullDownloadFallback";
import { ManualSourcePanel } from "./components/ManualSourcePanel";
import { QuickEditPanel } from "./components/QuickEditPanel";
import { EditPlanPreview } from "./components/EditPlanPreview";
import { ExportQualityPanel } from "./components/ExportQualityPanel";
import { HeaderBar } from "./components/HeaderBar";
import { LivestreamPanel } from "./components/LivestreamPanel";
import { MediaTray } from "./components/MediaTray";
import { PromptEditor } from "./components/PromptEditor";
import { RenderExportPanel } from "./components/RenderExportPanel";
import { VerticalShortsPanel } from "./components/VerticalShortsPanel";
import { GamingHighlights } from "./components/GamingHighlights";
import { BatchExport } from "./components/BatchExport";
import { StudioSettings } from "./components/StudioSettings";
import type { AISettings, ExportClip, ProviderChoice, SourceInfo } from "./studioTypes";
import { readAISettings } from "./studioApi";
import { StudioGuide } from "./components/StudioGuide";
import { formatSeconds } from "./types";
import type { AIMode, EditPlan, EnhancerHealth, ExportConfig, HealthInfo, JobStatus, MediaAsset, StudioTab, VerticalRenderPayload, VerticalBatchStatus, VideoMetadata } from "./types";

export default function App() {
  const [activeTab, setActiveTab] = useState<StudioTab>("horizontal");
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [aiMode, setAiMode] = useState<AIMode>("gemini");
  const [geminiModel, setGeminiModel] = useState("");
  const [ollamaModel, setOllamaModel] = useState("");
  // API keys are configured only on the backend. Legacy requests use its configured key.
  const geminiApiKey = "";
  const [analysisChoice, setAnalysisChoice] = useState<ProviderChoice>({ provider: "gemini", model: "" });
  const [aiRevision, setAiRevision] = useState(0);
  const [pendingClips, setPendingClips] = useState<ExportClip[]>([]);
  const [workspaceNotice, setWorkspaceNotice] = useState("");
  const [transcribeBackend, setTranscribeBackend] = useState<"auto" | "gemini" | "faster_whisper">("auto");
  const [manualMode, setManualMode] = useState<"youtube" | "local">("youtube");
  const [manualSource, setManualSource] = useState<SourceInfo | null>(null);
  const [url, setUrl] = useState("");
  const sourceRef = useRef("");
  const [metadata, setMetadata] = useState<VideoMetadata | null>(null);
  const [metaLoading, setMetaLoading] = useState(false);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [assets, setAssets] = useState<MediaAsset[]>([]);
  const [prompt, setPrompt] = useState("Keep 00:00:00 to 00:10:00. Add bold subtitles and a gentle fade at the start and end.");
  const [parsing, setParsing] = useState(false);
  const [parseError, setParseError] = useState<string | null>(null);
  const [lastModelInfo, setLastModelInfo] = useState<string | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
  const [editPlan, setEditPlan] = useState<EditPlan | null>(null);
  const [exportConfig, setExportConfig] = useState<ExportConfig>({ quality_preset: "1080p", enhancer_tier: "fast_studio", deep_ai_model: "realesr-animevideov3", enable_rife_interpolation: true });
  const [enhancerHealth, setEnhancerHealth] = useState<EnhancerHealth | null>(null);
  const [job, setJob] = useState<JobStatus | null>(null);
  const [verticalBatch, setVerticalBatch] = useState<VerticalBatchStatus | null>(null);
  const [verticalError, setVerticalError] = useState<string | null>(null);
  const sseRef = useRef<EventSource | null>(null);
  const manualMetadata: VideoMetadata | null = manualMode === "local" ? (manualSource ? { id: manualSource.id, url: "", title: manualSource.title, duration: manualSource.duration, duration_formatted: formatSeconds(manualSource.duration), thumbnail: null, uploader: "Local recording", is_live: false, was_live: false } : null) : metadata;
  const manualReady = manualMode === "local" ? !!manualSource : !!url.trim();
  const applyAISettings = (data: AISettings) => {
    setAnalysisChoice(data.advanced && data.tasks.analysis ? data.tasks.analysis : data.default);
    setAiMode(data.default.provider);
    setGeminiModel(data.providers.find(p => p.id === "gemini")?.selected_model || "");
    setOllamaModel(data.providers.find(p => p.id === "ollama")?.selected_model || "");
    setAiRevision(value => value+1);
  };

  useEffect(() => {
    void readAISettings().then(applyAISettings).catch(() => {});
    void (async () => {
      try {
        const [h, media] = await Promise.all([fetchHealth(), listMedia()]);
        setHealth(h); setEnhancerHealth(h.enhancer_health ?? null);
        setAssets(media);
      } catch { /* The backend may still be starting. */ }
    })();
    return () => { sseRef.current?.close(); };
  }, []);

  useEffect(() => {
    if (!verticalBatch || verticalBatch.stage !== "running") return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const refresh = async () => {
      try {
        const next = await fetchVerticalBatch(verticalBatch.batch_id);
        if (stopped) return;
        setVerticalBatch(next); setVerticalError(null);
        if (next.stage !== "running") return;
      } catch (error) {
        if (stopped) return;
        setVerticalError(`Progress connection interrupted. Retrying… ${error instanceof Error ? error.message : ""}`);
      }
      if (!stopped) timer = setTimeout(refresh, 1500);
    };
    timer = setTimeout(refresh, 500);
    return () => { stopped = true; clearTimeout(timer); };
  }, [verticalBatch?.batch_id, verticalBatch?.stage]);

  const changeUrl = (value: string) => {
    sourceRef.current = value; setUrl(value); setMetadata(null); setMetaError(null);
  };
  const handleFetchMetadata = async () => {
    const requestedUrl = url;
    setMetaLoading(true); setMetaError(null);
    try {
      const meta = await fetchMetadata(requestedUrl);
      if (sourceRef.current === requestedUrl) setMetadata(meta);
    } catch (e) {
      if (sourceRef.current === requestedUrl) setMetaError(e instanceof Error ? e.message : "Could not load this video");
    } finally { setMetaLoading(false); }
  };
  const handleUploadMedia = async (file: File, tag?: string) => {
    const uploaded = await uploadMedia(file, tag);
    setAssets(prev => [...prev.filter(a => a.tag.toLowerCase() !== uploaded.tag.toLowerCase()), uploaded]);
  };
  const handleRenameMedia = async (id: string, tag: string) => {
    const updated = await renameMedia(id, tag);
    setAssets(prev => prev.map(a => a.id === id ? updated : a));
  };
  const handleDeleteMedia = async (id: string) => {
    await deleteMedia(id); setAssets(prev => prev.filter(a => a.id !== id));
  };
  const handleGeneratePlan = async () => {
    setParsing(true); setParseError(null);
    try {
      const result = await generateEditPlan({ prompt, aiMode, geminiModel, ollamaModel, geminiApiKey, videoDuration: manualMetadata?.duration, availableTags: assets.map(a => a.tag) });
      setEditPlan(result.edit_plan); setWarnings(result.warnings); setLastModelInfo(`Planned with ${result.mode_used}`);
    } catch (e) { setParseError(e instanceof Error ? e.message : "Could not plan these edits"); }
    finally { setParsing(false); }
  };
  const handleCreateBlankPlan = () => {
    setParseError(null); setWarnings([]);
    setEditPlan({ title: "My highlight", trim_range: { start: "00:00:00", end: manualMetadata?.duration_formatted || "00:10:00" }, cut_segments: [], subtitle_windows: [], meme_insertions: [], overlays: [], zoom_effects: [], speed_segments: [], fade_config: { fade_in_duration: 0.4, fade_out_duration: 0.4, crossfade_cuts: false, crossfade_duration: 0.4 }, audio_config: { normalize_loudnorm: true, volume_boost_db: 0, target_lufs: -14 } });
  };
  const handleRender = async (allowFullDownload = false) => {
    if (!editPlan) return;
    if (!manualReady) { setParseError("Load a local recording or YouTube video in step 1 before creating your video."); return; }
    sseRef.current?.close();
    try {
      const initial = await startRenderJob({ url: manualMode === "youtube" ? url.trim() : "", sourceId: manualMode === "local" ? manualSource?.id : undefined, allowFullDownload, editPlan, aiMode, geminiApiKey, transcribeBackend, ollamaModel, videoDuration: manualMetadata?.duration, exportConfig });
      setJob(initial);
      const es = new EventSource(`/api/jobs/${initial.job_id}/events`);
      sseRef.current = es;
      es.onmessage = event => {
        try {
          const status = JSON.parse(event.data) as JobStatus;
          setJob(status);
          if (status.stage === "ready" || status.stage === "error") es.close();
        } catch { /* Ignore malformed messages. */ }
      };
    } catch (e) {
      setJob({ job_id: "err", stage: "error", progress: 0, message: "Could not start your video", error: e instanceof Error ? e.message : "Unknown error", logs: [] });
    }
  };
  const handleRenderVertical = async (clips: VerticalRenderPayload[]) => {
    setVerticalError(null);
    try { setVerticalBatch(await startVerticalBatch(clips, geminiApiKey)); }
    catch (e) { setVerticalError(e instanceof Error ? e.message : "Could not start your clips. Please try again."); }
  };
  const isRendering = job !== null && job.stage !== "ready" && job.stage !== "error";
  return <div className="min-h-screen bg-[#090b10] text-slate-100">
    <HeaderBar activeTab={activeTab} onChangeTab={setActiveTab} health={health} queueCount={pendingClips.length} />
    <div className="mx-auto max-w-[1600px] px-5 pt-4"><StudioGuide /></div>
    {workspaceNotice && <div className="mx-auto max-w-[1600px] px-5 pt-3"><p role="alert" className="studio-error">{workspaceNotice}<button type="button" className="ml-3 underline" onClick={() => setWorkspaceNotice("")}>Dismiss</button></p></div>}
    <main className={`mx-auto max-w-[1600px] px-5 py-6 ${activeTab === "highlights" ? "" : "hidden"}`}>
      <GamingHighlights choice={analysisChoice} onChoice={setAnalysisChoice} catalogRevision={aiRevision} onSettings={() => setActiveTab("settings")} onManual={() => setActiveTab("horizontal")} onQueue={clips => {
        const additions = clips.filter(clip => !pendingClips.some(existing => existing.id === clip.id));
        if (pendingClips.length + additions.length > 20) { setWorkspaceNotice("A batch can contain at most 20 clips. Export or remove some pending clips first."); return; }
        setPendingClips(prev => [...prev, ...additions]); setWorkspaceNotice(""); setActiveTab("batch");
      }} />
    </main>
    <main className={`mx-auto max-w-[1600px] px-5 py-6 ${activeTab === "batch" ? "" : "hidden"}`}><BatchExport clips={pendingClips} onChange={setPendingClips} /></main>
    <main className={`mx-auto max-w-[1600px] px-5 py-6 ${activeTab === "settings" ? "" : "hidden"}`}>
      <StudioSettings onSaved={applyAISettings} transcriber={transcribeBackend} onTranscriber={setTranscribeBackend} health={health} />
    </main>
    <main className={`mx-auto max-w-[1600px] px-5 py-5 ${activeTab === "vertical" ? "" : "hidden"}`}>
      <VerticalShortsPanel url={url} onChangeUrl={changeUrl} metadata={metadata} onFetchMetadata={handleFetchMetadata} metaLoading={metaLoading} metaError={metaError} exportConfig={exportConfig} onChangeExportConfig={setExportConfig} enhancerHealth={enhancerHealth} onUpdateEnhancerHealth={setEnhancerHealth} presets={health?.quality_presets ?? []} aiMode={aiMode} transcribeBackend={transcribeBackend} batch={verticalBatch} batchError={verticalError} onRenderVertical={handleRenderVertical} />
    </main>
    <main className={`mx-auto max-w-[1600px] px-5 py-5 ${activeTab === "horizontal" ? "" : "hidden"}`}>
      <div className="mb-5 rounded-xl border border-violet-500/20 bg-violet-500/5 p-5">
        <h2 className="text-xl font-bold">Make a highlight video</h2>
        <p className="mt-1 text-sm text-slate-400">Load a YouTube video or local recording. Choose the part to keep, review your edits, then create and download.</p>
      </div>
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
        <div className="space-y-5 xl:col-span-4">
          <ManualSourcePanel mode={manualMode} onMode={setManualMode} source={manualSource} onSource={setManualSource} disabled={isRendering}><LivestreamPanel url={url} onChangeUrl={changeUrl} metadata={metadata} onFetchMetadata={handleFetchMetadata} loading={metaLoading} error={metaError} /></ManualSourcePanel>
          <details className="rounded-xl border border-slate-800 p-3"><summary className="cursor-pointer text-sm text-slate-300">Add pictures, sounds, or meme clips (optional)</summary>
            <MediaTray assets={assets} onUpload={handleUploadMedia} onRename={handleRenameMedia} onDelete={handleDeleteMedia} onInsertTag={tag => setPrompt(p => `${p.trimEnd()} ${tag}`)} />
          </details>
        </div>
        <div className="space-y-5 xl:col-span-8">
          <QuickEditPanel metadata={manualMetadata} disabled={isRendering} onCreate={plan => { setEditPlan(plan); setWarnings([]); setParseError(null); }} />
          <details className="rounded-xl border border-slate-800 p-3"><summary className="cursor-pointer text-sm text-slate-300">Describe extra edits with AI (optional)</summary>
            <PromptEditor prompt={prompt} onChangePrompt={setPrompt} assets={assets} onGeneratePlan={handleGeneratePlan} onCreateBlankPlan={handleCreateBlankPlan} parsing={parsing} error={parseError} lastModelInfo={lastModelInfo} />
          </details>
          {parseError && <p role="alert" className="text-sm text-rose-300">{parseError}</p>}
          {editPlan && <EditPlanPreview plan={editPlan} onChangePlan={setEditPlan} assets={assets} warnings={warnings} onRender={() => handleRender()} renderingDisabled={isRendering || !manualReady} />}
          <details className="rounded-xl border border-slate-800 p-3"><summary className="cursor-pointer text-sm text-slate-300">Video quality (optional • defaults to 1080p)</summary>
            <ExportQualityPanel exportConfig={exportConfig} onChangeExportConfig={setExportConfig} enhancerHealth={enhancerHealth} onUpdateEnhancerHealth={setEnhancerHealth} presets={health?.quality_presets ?? []} editPlan={editPlan} />
          </details>
          <RenderExportPanel job={job} />
          <FullDownloadFallback available={manualMode === "youtube" && job?.stage === "error" && !!job.full_download_available} url={url} disabled={!manualReady || isRendering} onRetry={() => handleRender(true)} />

        </div>
      </div>
    </main>
  </div>;
}
