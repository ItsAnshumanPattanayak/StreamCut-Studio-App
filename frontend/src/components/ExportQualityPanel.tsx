import { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Cpu,
  DownloadCloud,
  Loader2,
  MonitorUp,
  Sparkles,
  XCircle,
  Zap,
} from "lucide-react";
import { downloadEnhancerBinaries } from "../api";
import {
  parseTimestampToSeconds,
  type DeepAIModel,
  type EditPlan,
  type EnhancerHealth,
  type EnhancerTier,
  type ExportConfig,
  type OutputQualityPreset,
  type QualityPresetInfo,
} from "../types";

interface Props {
  exportConfig: ExportConfig;
  onChangeExportConfig: (cfg: ExportConfig) => void;
  enhancerHealth: EnhancerHealth | null;
  onUpdateEnhancerHealth: (health: EnhancerHealth) => void;
  presets: QualityPresetInfo[];
  editPlan: EditPlan | null;
  orientation?: "horizontal" | "vertical";
  clipDurationOverride?: number;
  onRender?: () => Promise<void>;
  renderingDisabled?: boolean;
}

const DEFAULT_PRESETS: QualityPresetInfo[] = [
  { id: "1080p", label: "1080p (30fps)", width: 1920, height: 1080, fps: 30, bitrate: "10M" },
  { id: "1080p60", label: "1080p60", width: 1920, height: 1080, fps: 60, bitrate: "15M" },
  { id: "1440p", label: "1440p (30fps)", width: 2560, height: 1440, fps: 30, bitrate: "20M" },
  { id: "1440p60", label: "1440p60", width: 2560, height: 1440, fps: 60, bitrate: "28M" },
  { id: "4k", label: "4K (2160p30)", width: 3840, height: 2160, fps: 30, bitrate: "40M" },
  { id: "4k60", label: "4K60 (2160p60)", width: 3840, height: 2160, fps: 60, bitrate: "50M" },
];

const ENHANCER_TIERS: {
  id: EnhancerTier;
  label: string;
  subtitle: string;
}[] = [
  {
    id: "fast_studio",
    label: "Fast Studio",
    subtitle: "Quick sharpening and resizing. Good for most videos.",
  },
  {
    id: "neural_shader",
    label: "Neural Shader",
    subtitle: "Sharper resizing with a supported graphics card.",
  },
  {
    id: "deep_ai",
    label: "Deep AI 4K",
    subtitle: "More detailed enhancement. Takes much longer.",
  },
];

function computeClipDuration(plan: EditPlan | null): number {
  if (!plan) return 180;
  const start = parseTimestampToSeconds(plan.trim_range.start);
  const end = parseTimestampToSeconds(plan.trim_range.end);
  const cutTotal = plan.cut_segments.reduce((acc, c) => {
    const cs = parseTimestampToSeconds(c.start);
    const ce = parseTimestampToSeconds(c.end);
    return acc + Math.max(0, ce - cs);
  }, 0);
  return Math.max(5, end - start - cutTotal);
}

function estimateRenderSeconds(
  clipDurationSec: number,
  preset: QualityPresetInfo,
  tier: EnhancerTier,
  hasNvenc: boolean
): number {
  const resMult =
    preset.width >= 3840 ? 2.4 : preset.width >= 2560 ? 1.55 : 1.0;
  const fpsMult = preset.fps >= 60 ? 1.65 : 1.0;
  const encSpeed = hasNvenc ? 0.25 : 0.9; // relative to real-time for fast_studio 1080p

  if (tier === "fast_studio") {
    return Math.max(4, Math.round(clipDurationSec * encSpeed * resMult * fpsMult));
  }
  if (tier === "neural_shader") {
    return Math.max(6, Math.round(clipDurationSec * encSpeed * resMult * fpsMult * 1.45));
  }
  // deep_ai runs frame-by-frame neural super-resolution
  return Math.max(15, Math.round(clipDurationSec * 3.8 * resMult * fpsMult));
}

function formatEstTime(sec: number): string {
  if (sec < 60) return `~${sec}s`;
  const mins = Math.floor(sec / 60);
  const rem = sec % 60;
  return rem > 0 ? `~${mins}m ${rem}s` : `~${mins}m`;
}

export function ExportQualityPanel({
  exportConfig,
  onChangeExportConfig,
  enhancerHealth,
  onUpdateEnhancerHealth,
  presets,
  editPlan,
  orientation = "horizontal",
  clipDurationOverride,
}: Props) {
  const [installing, setInstalling] = useState(false);
  const [installMsg, setInstallMsg] = useState<string | null>(null);

  const rawList = presets.length > 0 ? presets : DEFAULT_PRESETS;
  const list =
    orientation === "vertical"
      ? rawList.map((p) => ({ ...p, width: p.height, height: p.width }))
      : rawList;
  const activePreset =
    list.find((p) => p.id === exportConfig.quality_preset) ?? list[0];

  const clipDuration =
    clipDurationOverride !== undefined && clipDurationOverride > 0
      ? clipDurationOverride
      : computeClipDuration(editPlan);
  const estSeconds = estimateRenderSeconds(
    clipDuration,
    activePreset,
    exportConfig.enhancer_tier,
    enhancerHealth?.nvenc ?? false
  );
  const showDeepAiSlowWarning =
    exportConfig.enhancer_tier === "deep_ai" && clipDuration > 180;

  const missingBinaries =
    enhancerHealth &&
    (!enhancerHealth.realesrgan_ncnn_vulkan || !enhancerHealth.rife_ncnn_vulkan);

  const handleInstallBinaries = async () => {
    setInstalling(true);
    setInstallMsg(null);
    try {
      const targets: string[] = ["shader"];
      if (!enhancerHealth?.realesrgan_ncnn_vulkan) targets.push("realesrgan");
      if (!enhancerHealth?.rife_ncnn_vulkan) targets.push("rife");
      const res = await downloadEnhancerBinaries(targets);
      onUpdateEnhancerHealth(res.enhancer_health);
      const summary = Object.entries(res.results)
        .map(([k, v]) => `${k}: ${v}`)
        .join(" • ");
      setInstallMsg(summary);
    } catch (e) {
      setInstallMsg(e instanceof Error ? e.message : "Download failed");
    } finally {
      setInstalling(false);
    }
  };

  return (
    <section className="rounded-xl border border-slate-800/90 bg-[#0e121b] p-4 shadow-sm">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MonitorUp className="h-4 w-4 text-cyan-400" />
          <h2 className="text-sm font-semibold text-white">
            Video quality
          </h2>
        </div>

        {/* Estimated Render Time Badge */}
        <div className="flex items-center gap-2">
          <span
            className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/30 bg-cyan-500/10 px-2.5 py-1 text-[11px] font-semibold text-cyan-300"
            title="Estimated render time based on clip duration, preset, enhancer tier, and GPU"
          >
            <Clock className="h-3 w-3" />
            Est. Render: {formatEstTime(estSeconds)}
          </span>
          <span className="rounded-full bg-slate-800 px-2.5 py-1 font-mono text-[11px] text-slate-300">
            {activePreset.width}×{activePreset.height} • {activePreset.fps}fps • {activePreset.bitrate}
          </span>
        </div>
      </div>

      {/* Output Quality Selector */}
      <div className="mb-4">
        <label className="mb-1.5 block text-[11px] font-medium text-slate-400">
          Video resolution{" "}
          {activePreset.fps === 60 ? (
            <span className="ml-1 text-emerald-400">
              (yt-dlp prefers native 60fps source)
            </span>
          ) : null}
        </label>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
          {list.map((p) => {
            const active = exportConfig.quality_preset === p.id;
            return (
              <button
                key={p.id}
                type="button"
                onClick={() =>
                  onChangeExportConfig({
                    ...exportConfig,
                    quality_preset: p.id as OutputQualityPreset,
                  })
                }
                className={`rounded-lg border px-2.5 py-2 text-left transition ${
                  active
                    ? "border-cyan-400 bg-cyan-500/15 text-white shadow-sm shadow-cyan-500/15"
                    : "border-slate-800 bg-[#121622] text-slate-300 hover:border-slate-700"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold">{p.id.toUpperCase()}</span>
                  <span className="font-mono text-[10px] text-cyan-300">
                    {p.bitrate}
                  </span>
                </div>
                <div className="mt-0.5 text-[10px] text-slate-400">
                  {p.width}×{p.height} · {p.fps}fps
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Enhancer Mode Toggle */}
      <div className="mb-3">
        <label className="mb-1.5 block text-[11px] font-medium text-slate-400">
          Picture improvement
        </label>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
          {ENHANCER_TIERS.map((tier) => {
            const active = exportConfig.enhancer_tier === tier.id;
            const Icon =
              tier.id === "fast_studio"
                ? Zap
                : tier.id === "neural_shader"
                  ? Sparkles
                  : Cpu;
            return (
              <button
                key={tier.id}
                type="button"
                onClick={() =>
                  onChangeExportConfig({
                    ...exportConfig,
                    enhancer_tier: tier.id,
                  })
                }
                className={`rounded-lg border p-2.5 text-left transition ${
                  active
                    ? "border-violet-400 bg-violet-500/15 text-white"
                    : "border-slate-800 bg-[#121622] text-slate-300 hover:border-slate-700"
                }`}
              >
                <div className="flex items-center gap-1.5 text-xs font-semibold">
                  <Icon
                    className={`h-3.5 w-3.5 ${
                      active ? "text-violet-300" : "text-slate-400"
                    }`}
                  />
                  {tier.label}
                </div>
                <p className="mt-1 text-[11px] leading-snug text-slate-400">
                  {tier.subtitle}
                </p>
              </button>
            );
          })}
        </div>
      </div>

      {/* Deep AI Options */}
      {exportConfig.enhancer_tier === "deep_ai" ? (
        <div className="mb-3 flex flex-wrap items-center gap-3 rounded-lg border border-violet-500/25 bg-[#121622] px-3 py-2 text-xs">
          <label className="flex items-center gap-2 text-slate-300">
            Model:
            <select
              value={exportConfig.deep_ai_model}
              onChange={(e) =>
                onChangeExportConfig({
                  ...exportConfig,
                  deep_ai_model: e.target.value as DeepAIModel,
                })
              }
              className="rounded border border-slate-700 bg-[#0b0e15] px-2 py-1 text-xs text-violet-200"
            >
              <option value="realesr-animevideov3">
                realesr-animevideov3 (Fast video/gaming)
              </option>
              <option value="realesrgan-x4plus">
                realesrgan-x4plus (Maximum detail)
              </option>
            </select>
          </label>
          <label className="flex cursor-pointer items-center gap-1.5 text-slate-300">
            <input
              type="checkbox"
              checked={exportConfig.enable_rife_interpolation}
              onChange={(e) =>
                onChangeExportConfig({
                  ...exportConfig,
                  enable_rife_interpolation: e.target.checked,
                })
              }
              className="accent-violet-500"
            />
            RIFE AI 30→60fps interpolation (if source &lt; 50fps)
          </label>
        </div>
      ) : null}

      {/* >3 Min Deep AI Friendly Warning */}
      {showDeepAiSlowWarning ? (
        <div className="mb-3 flex items-start gap-2 rounded-lg border border-amber-500/35 bg-amber-500/10 p-2.5 text-xs text-amber-200">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <div>
            <span className="font-semibold">Heads-up:</span> Your clip is{" "}
            {Math.round(clipDuration / 60)}m {Math.round(clipDuration % 60)}s
            (&gt; 3 minutes). <span className="font-semibold">Deep AI 4K</span>{" "}
            processes frames sequentially via neural super-resolution and will
            run significantly slower than{" "}
            <span className="font-semibold">Neural Shader</span> or{" "}
            <span className="font-semibold">Fast Studio</span>.
          </div>
        </div>
      ) : null}

      {/* Enhancer Health Check Strip */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-[#0b0e15] px-3 py-2">
        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span className="font-semibold text-slate-400">
            Available tools:
          </span>
          <HealthBadge
            label="GPU NVENC"
            ok={enhancerHealth?.nvenc ?? false}
          />
          <HealthBadge
            label="Vulkan / libplacebo"
            ok={enhancerHealth?.vulkan_libplacebo ?? false}
          />
          <HealthBadge
            label="Real-ESRGAN"
            ok={enhancerHealth?.realesrgan_ncnn_vulkan ?? false}
          />
          <HealthBadge
            label="RIFE 60fps"
            ok={enhancerHealth?.rife_ncnn_vulkan ?? false}
          />
        </div>

        {missingBinaries ? (
          <button
            type="button"
            disabled={installing}
            onClick={() => void handleInstallBinaries()}
            className="inline-flex items-center gap-1.5 rounded-md border border-violet-500/35 bg-violet-600/20 px-2.5 py-1 text-[11px] font-semibold text-violet-200 transition hover:bg-violet-600/30 disabled:opacity-50"
            title={`Install Real-ESRGAN / RIFE binaries into ${enhancerHealth?.bin_dir}`}
          >
            {installing ? (
              <Loader2 className="h-3 w-3 animate-spin" />
            ) : (
              <DownloadCloud className="h-3 w-3" />
            )}
            {installing ? "Installing tools…" : "Install optional enhancement tools"}
          </button>
        ) : null}
      </div>

      {installMsg ? (
        <p className="mt-2 rounded bg-slate-900 px-2.5 py-1.5 font-mono text-[11px] text-slate-300">
          {installMsg}
        </p>
      ) : null}
    </section>
  );
}

function HealthBadge({ label, ok }: { label: string; ok: boolean }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-medium ${
        ok
          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
          : "border-slate-700 bg-slate-800/70 text-slate-400"
      }`}
    >
      {ok ? (
        <CheckCircle2 className="h-3 w-3 text-emerald-400" />
      ) : (
        <XCircle className="h-3 w-3 text-slate-500" />
      )}
      {label}
    </span>
  );
}
