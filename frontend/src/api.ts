import type {
  AIMode,
  EditPlan,
  EnhancerHealth,
  ExportConfig,
  HealthInfo,
  JobStatus,
  MediaAsset,
  ParsePromptResponse,
  VerticalRenderPayload,
  VideoMetadata,
  VerticalBatchStatus,
} from "./types";

async function handleJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const err = await res.json();
      detail = err.detail || err.message || detail;
    } catch {
      detail = (await res.text()) || detail;
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export async function startVerticalBatch(clips: VerticalRenderPayload[], apiKey?: string): Promise<VerticalBatchStatus> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (apiKey?.trim()) headers["X-Gemini-Api-Key"] = apiKey.trim();
  return handleJson(await fetch("/api/vertical-batches", { method: "POST", headers, body: JSON.stringify({ clips }) }));
}

export async function fetchVerticalBatch(batchId: string): Promise<VerticalBatchStatus> {
  return handleJson(await fetch(`/api/vertical-batches/${batchId}`));
}

export async function fetchHealth(): Promise<HealthInfo> {
  const res = await fetch("/api/health");
  return handleJson<HealthInfo>(res);
}

export async function fetchMetadata(url: string): Promise<VideoMetadata> {
  const res = await fetch("/api/metadata", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  return handleJson<VideoMetadata>(res);
}

export async function listMedia(): Promise<MediaAsset[]> {
  const res = await fetch("/api/media");
  return handleJson<MediaAsset[]>(res);
}

export async function uploadMedia(file: File, tag?: string): Promise<MediaAsset> {
  const form = new FormData();
  form.append("file", file);
  if (tag && tag.trim()) {
    form.append("tag", tag.trim());
  }
  const res = await fetch("/api/media/upload", {
    method: "POST",
    body: form,
  });
  return handleJson<MediaAsset>(res);
}

export async function renameMedia(assetId: string, tag: string): Promise<MediaAsset> {
  const res = await fetch(`/api/media/${assetId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ tag }),
  });
  return handleJson<MediaAsset>(res);
}

export async function deleteMedia(assetId: string): Promise<void> {
  const res = await fetch(`/api/media/${assetId}`, { method: "DELETE" });
  await handleJson<{ deleted: boolean }>(res);
}

export async function generateEditPlan(params: {
  prompt: string;
  aiMode: AIMode;
  geminiModel?: string;
  ollamaModel?: string;
  geminiApiKey?: string;
  videoDuration?: number;
  availableTags: string[];
}): Promise<ParsePromptResponse> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (params.geminiApiKey?.trim()) {
    headers["X-Gemini-Api-Key"] = params.geminiApiKey.trim();
  }
  const res = await fetch("/api/plan", {
    method: "POST",
    headers,
    body: JSON.stringify({
      prompt: params.prompt,
      ai_mode: params.aiMode,
      gemini_model: params.geminiModel,
      ollama_model: params.ollamaModel,
      video_duration: params.videoDuration,
      available_tags: params.availableTags,
    }),
  });
  return handleJson<ParsePromptResponse>(res);
}

export async function fetchEnhancerHealth(): Promise<EnhancerHealth> {
  const res = await fetch("/api/enhancer/health");
  return handleJson<EnhancerHealth>(res);
}

export async function downloadEnhancerBinaries(
  targets: string[]
): Promise<{ results: Record<string, string>; enhancer_health: EnhancerHealth }> {
  const res = await fetch("/api/enhancer/download", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ targets }),
  });
  return handleJson<{ results: Record<string, string>; enhancer_health: EnhancerHealth }>(res);
}

export async function startRenderJob(params: {
  url: string;
  editPlan: EditPlan;
  aiMode: AIMode;
  geminiApiKey?: string;
  transcribeBackend: "auto" | "gemini" | "faster_whisper";
  ollamaModel?: string;
  videoDuration?: number;
  exportConfig: ExportConfig;
}): Promise<JobStatus> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (params.geminiApiKey?.trim()) {
    headers["X-Gemini-Api-Key"] = params.geminiApiKey.trim();
  }
  const res = await fetch("/api/render", {
    method: "POST",
    headers,
    body: JSON.stringify({
      url: params.url,
      edit_plan: params.editPlan,
      ai_mode: params.aiMode,
      transcribe_backend: params.transcribeBackend,
      ollama_model: params.ollamaModel,
      video_duration: params.videoDuration,
      export_config: params.exportConfig,
    }),
  });
  return handleJson<JobStatus>(res);
}

export async function startVerticalRenderJob(
  payload: VerticalRenderPayload,
  geminiApiKey?: string
): Promise<JobStatus> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (geminiApiKey?.trim()) {
    headers["X-Gemini-Api-Key"] = geminiApiKey.trim();
  }
  const res = await fetch("/api/render-vertical", {
    method: "POST",
    headers,
    body: JSON.stringify(payload),
  });
  return handleJson<JobStatus>(res);
}
