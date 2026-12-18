import type { AISettings, ModelInfo, ProviderId } from "../studioTypes";

// Used only by component tests; production always fetches provider catalogs.
export const settingsFixture = (): AISettings => ({
  default: { provider: "gemini", model: "vision" }, advanced: false, tasks: {},
  providers: (["gemini", "openrouter", "openai", "ollama"] as ProviderId[]).map(id => ({
    id, name: id, selected_model: id === "gemini" ? "vision" : `${id}-saved`,
    has_key: id !== "ollama", key_source: id !== "ollama" ? "saved" : "none", key_mask: id !== "ollama" ? "••••••••" : "",
    storage: "Windows Credential Manager", connection: { status: "not_tested", message: "Not tested" },
  })),
});
export const modelFixture = (provider: ProviderId = "gemini", id = "vision"): ModelInfo => ({
  id, name: `Model ${id}`, provider, owner: "Test maker", description: "Test catalog entry", pricing: {}, is_free: null,
  pricing_source: "Not advertised", capabilities: { text: true, image: true, audio: null, video: null, structured_output: true, source: "Test catalog metadata" },
});
