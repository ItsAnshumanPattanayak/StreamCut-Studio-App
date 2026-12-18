import { Film, Layers3, ListVideo, ScanEye, Settings2, Smartphone } from "lucide-react";
import type { HealthInfo, StudioTab } from "../types";

export function HeaderBar({ activeTab, onChangeTab, health, queueCount = 0 }: {
  activeTab: StudioTab; onChangeTab: (tab: StudioTab) => void; health: HealthInfo | null; queueCount?: number;
}) {
  const tabs: { id: StudioTab; label: string; icon: typeof Film }[] = [
    { id: "horizontal", label: "Manual Editor", icon: Layers3 },
    { id: "highlights", label: "AI Gaming Highlights", icon: ScanEye },
    { id: "vertical", label: "Vertical Shorts", icon: Smartphone },
    { id: "batch", label: "Batch Export", icon: ListVideo },
    { id: "settings", label: "Settings", icon: Settings2 },
  ];
  return <header className="sticky top-0 z-30 border-b border-violet-500/15 bg-[#0b0b13]/95 backdrop-blur-xl">
    <div className="mx-auto max-w-[1600px] px-5 pt-4">
      <div className="flex flex-wrap justify-between items-center gap-3">
        <div className="flex items-center gap-3"><div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-violet-600 to-fuchsia-600 shadow-lg shadow-violet-600/20"><Film size={23} /></div>
          <div><p className="font-bold tracking-tight">StreamCut Studio <span className="text-violet-300">2.1</span></p><p className="text-[10px] uppercase tracking-[0.15em] text-slate-400">Multi-Provider AI · Made Simple</p></div>
        </div>
        <span className={`text-xs hidden sm:inline-flex items-center gap-2 ${health ? "text-emerald-300" : "text-amber-300"}`}><span className="h-1.5 w-1.5 rounded-full bg-current" />{health ? `Local studio · ${health.encoder === "h264_nvenc" ? "NVIDIA GPU" : "CPU encoding"}` : "Waiting for backend"}</span>
      </div>
      <nav aria-label="Studio navigation" className="mt-4 flex gap-1 overflow-x-auto">
        {tabs.map(({ id, label, icon: Icon }) => <button type="button" key={id} aria-current={activeTab === id ? "page" : undefined} onClick={() => onChangeTab(id)}
          className={`relative flex shrink-0 items-center gap-2 rounded-t-xl px-4 py-3 text-xs font-medium transition ${activeTab === id ? "bg-violet-500/10 text-violet-200 border-b-2 border-violet-400" : "text-slate-500 hover:text-slate-200"}`}>
          <Icon size={15} />{label}{id === "batch" && queueCount > 0 && <span className="rounded-full bg-violet-500 px-1.5 text-[10px] text-white">{queueCount}</span>}
        </button>)}
      </nav>
    </div>
  </header>;
}
