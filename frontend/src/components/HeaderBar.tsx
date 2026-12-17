import { Cpu, Film, KeyRound, RectangleHorizontal, RectangleVertical, Server, Sparkles } from "lucide-react";
import type { AIMode, HealthInfo, StudioTab } from "../types";

interface Props {
  activeTab: StudioTab;
  onChangeTab: (tab: StudioTab) => void;
  health: HealthInfo | null;
  aiMode: AIMode;
  onChangeAiMode: (mode: AIMode) => void;
  geminiModel: string;
  onChangeGeminiModel: (m: string) => void;
  ollamaModel: string;
  onChangeOllamaModel: (m: string) => void;
  geminiApiKey: string;
  onChangeGeminiApiKey: (k: string) => void;
  transcribeBackend: "auto" | "gemini" | "faster_whisper";
  onChangeTranscribeBackend: (b: "auto" | "gemini" | "faster_whisper") => void;
}

export function HeaderBar({
  activeTab,
  onChangeTab,
  health,
  aiMode,
  onChangeAiMode,
  geminiModel,
  onChangeGeminiModel,
  ollamaModel,
  onChangeOllamaModel,
  geminiApiKey,
  onChangeGeminiApiKey,
  transcribeBackend,
  onChangeTranscribeBackend,
}: Props) {
  const isNvenc = health?.encoder === "h264_nvenc";
  const ollamaOnline = health?.ollama?.reachable ?? false;
  const ollamaModels = health?.ollama?.models?.length
    ? health.ollama.models
    : [ollamaModel || "qwen2.5:7b"];

  return (
    <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-[#0b0e15]/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-4 px-5 py-3">
        {/* Brand */}
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-violet-600 to-fuchsia-600 shadow-lg shadow-violet-600/25">
            <Film className="h-5 w-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-bold tracking-tight text-white">
                StreamCut Studio
              </h1>
              <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-semibold tracking-wider text-violet-300 uppercase">
                {activeTab === "vertical" ? "9:16 • Shorts" : "16:9 • 1080p+"}
              </span>
            </div>
            <p className="text-xs text-slate-400">
              Turn long videos into highlights and shorts
            </p>
          </div>
        </div>

        {/* 2-Tab Mode Switcher */}
        <nav className="flex items-center rounded-xl border border-slate-800 bg-[#121622] p-1">
          <button
            type="button"
            onClick={() => onChangeTab("horizontal")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              activeTab === "horizontal"
                ? "bg-gradient-to-r from-violet-600 to-fuchsia-600 text-white shadow"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <RectangleHorizontal className="h-3.5 w-3.5" />
            Horizontal video
          </button>
          <button
            type="button"
            onClick={() => onChangeTab("vertical")}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              activeTab === "vertical"
                ? "bg-gradient-to-r from-rose-600 to-amber-500 text-white shadow"
                : "text-slate-400 hover:text-slate-200"
            }`}
          >
            <RectangleVertical className="h-3.5 w-3.5" />
            Vertical shorts
          </button>
        </nav>

        {/* AI Mode & Hardware Controls */}
        <details className="w-full">
          <summary className="cursor-pointer text-xs text-slate-400">AI & subtitle settings (optional)</summary>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          {/* Encoder Badge */}
          <div
            className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium ${
              isNvenc
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                : "border-slate-700 bg-slate-800/70 text-slate-300"
            }`}
            title="Auto-detected FFmpeg H.264 encoder"
          >
            <Cpu className="h-3.5 w-3.5" />
            <span>{health?.encoder ?? "detecting..."}</span>
          </div>

          {/* Dual AI Mode Toggle */}
          <div className="flex items-center rounded-lg border border-slate-800 bg-[#121622] p-0.5">
            <button
              type="button"
              onClick={() => onChangeAiMode("gemini")}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                aiMode === "gemini"
                  ? "bg-violet-600 text-white shadow"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" />
              Cloud AI (Gemini)
            </button>
            <button
              type="button"
              onClick={() => onChangeAiMode("ollama")}
              className={`flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-semibold transition ${
                aiMode === "ollama"
                  ? "bg-cyan-600 text-white shadow"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              <Server className="h-3.5 w-3.5" />
              Local AI (Ollama)
            </button>
          </div>

          {/* Model + Key Controls */}
          {aiMode === "gemini" ? (
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={geminiModel}
                onChange={(e) => onChangeGeminiModel(e.target.value)}
                className="rounded-lg border border-slate-700/80 bg-[#121622] px-2.5 py-1.5 text-xs text-slate-200 outline-none focus:border-violet-500"
                title="Gemini Planner Model"
              >
                {(health?.gemini_models ?? [
                  "gemini-3.5-flash-lite",
                  "gemini-4-hydrogen",
                  "gemini-4-argon",
                ]).map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>

              <div className="relative flex items-center">
                <KeyRound className="pointer-events-none absolute left-2.5 h-3.5 w-3.5 text-slate-500" />
                <input
                  type="password"
                  value={geminiApiKey}
                  onChange={(e) => onChangeGeminiApiKey(e.target.value)}
                  placeholder={
                    health?.gemini_configured
                      ? "Using .env GEMINI_API_KEY"
                      : "Enter GEMINI_API_KEY..."
                  }
                  className="w-44 rounded-lg border border-slate-700/80 bg-[#121622] py-1.5 pr-2.5 pl-8 text-xs text-slate-200 placeholder-slate-500 outline-none focus:border-violet-500"
                />
              </div>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <span
                className={`h-2 w-2 rounded-full ${
                  ollamaOnline ? "bg-emerald-400" : "bg-amber-400"
                }`}
                title={
                  ollamaOnline
                    ? "Ollama running at localhost:11434"
                    : "Ollama not reachable at localhost:11434"
                }
              />
              <select
                value={ollamaModel}
                onChange={(e) => onChangeOllamaModel(e.target.value)}
                className="rounded-lg border border-slate-700/80 bg-[#121622] px-2.5 py-1.5 text-xs text-slate-200 outline-none focus:border-cyan-500"
                title="Local Ollama Model"
              >
                {ollamaModels.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            </div>
          )}

          {/* Transcriber Selector */}
          <select
            value={transcribeBackend}
            onChange={(e) =>
              onChangeTranscribeBackend(
                e.target.value as "auto" | "gemini" | "faster_whisper"
              )
            }
            className="rounded-lg border border-slate-700/80 bg-[#121622] px-2.5 py-1.5 text-xs text-slate-300 outline-none focus:border-violet-500"
            title="Word-Level Subtitle Transcriber"
          >
            <option value="auto">Subtitles: choose automatically</option>
            <option value="gemini">Subtitles: Cloud AI</option>
            <option value="faster_whisper">Subtitles: on this computer</option>
          </select>
        </div>
        </details>
      </div>
    </header>
  );
}
