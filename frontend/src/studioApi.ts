import type { AISettings, AITask, ModelCatalog, ProviderId, AnalysisEstimate, AnalysisRequest, AnalysisStatus, ExportBatch, ExportClip, ProviderChoice, ProviderInfo, SourceInfo } from "./studioTypes";

export async function request<T>(url: string, body?: unknown, method?: string): Promise<T> {
  const response = await fetch(`/api${url}`, { method: method ?? (body === undefined ? "GET" : "POST"),
    headers: { "X-StreamCut-Client": "studio", ...(body !== undefined ? { "Content-Type": "application/json" } : {}) },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}) });
  const text = await response.text();
  let data;
  try { data = JSON.parse(text); } catch { throw new Error(`Server returned HTTP ${response.status}. Check that the backend is running.`); }
  if (!response.ok) {
    const detail = data.detail;
    throw new Error(typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map((d: { msg: string }) => d.msg).join("; ") : `Request failed (HTTP ${response.status})`);
  }
  return data as T;
}

export const loadSources = () => request<SourceInfo[]>("/sources");
export const loadYouTube = (url: string) => request<SourceInfo>("/sources/youtube", { url });
export const providerInfo = () => request<ProviderInfo>("/providers");
export const readAISettings = () => request<AISettings>("/ai/settings");
export const saveAIProvider = (provider: ProviderId, model: string, apiKey?: string) => request<AISettings>("/ai/settings/provider", { provider, model, ...(apiKey ? { api_key: apiKey } : {}), make_default: true });
export const removeAIKey = (provider: ProviderId) => request<AISettings>(`/ai/settings/${provider}/key`, undefined, "DELETE");
export const saveAITasks = (advanced: boolean, tasks: Partial<Record<AITask, ProviderChoice | null>>) => request<AISettings>("/ai/settings/tasks", { advanced, tasks });
export const listAIModels = (provider: ProviderId, refresh = false) => request<ModelCatalog>(`/ai/models/${provider}?refresh=${refresh}`);
export const testProvider = (choice: ProviderChoice, consent = false, task: "text" | "vision" | "audio" = "vision") => request<{ ok: boolean; message: string; test_result: string }>("/ai/test", { ...choice, cloud_consent: consent, task });
export const estimateAnalysis = (req: AnalysisRequest) => request<AnalysisEstimate>("/highlights/estimate", req);
export const startAnalysis = (req: AnalysisRequest) => request<AnalysisStatus>("/highlights", req);
export const getAnalysis = (id: string) => request<AnalysisStatus>(`/highlights/${id}`);
export const cancelAnalysis = (id: string) => request<AnalysisStatus>(`/highlights/${id}/cancel`, {});
export const createExport = (clips: ExportClip[]) => request<ExportBatch>("/cinematic-exports", { clips });
export const getExports = () => request<ExportBatch[]>("/cinematic-exports");
export const retryExport = (id: string, item: string) => request<ExportBatch>(`/cinematic-exports/${id}/retry/${item}`, {});

export function uploadSource(file: File, onProgress: (percent: number) => void): Promise<SourceInfo> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/sources/upload");
    xhr.upload.onprogress = e => { if (e.lengthComputable) onProgress(Math.round(e.loaded/e.total*100)); };
    xhr.onerror = () => reject(new Error("Upload connection failed. Check the backend and try again."));
    xhr.onload = () => {
      try {
        const data = JSON.parse(xhr.responseText);
        if (xhr.status >= 400) reject(new Error(typeof data.detail === "string" ? data.detail : "Upload failed"));
        else resolve(data);
      } catch { reject(new Error("Could not read the upload response.")); }
    };
    const form = new FormData(); form.append("file", file); xhr.send(form);
  });
}
