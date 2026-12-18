import { BookOpen } from "lucide-react";

export function StudioGuide() {
  return <details className="rounded-xl border border-violet-400/15 bg-violet-500/5 px-4 py-3">
    <summary className="cursor-pointer text-sm font-medium text-violet-200"><span className="inline-flex items-center gap-2"><BookOpen size={16} />How to use StreamCut Studio</span></summary>
    <ul className="mt-4 grid gap-3 text-sm leading-relaxed text-slate-400 md:grid-cols-2">
      <li><strong className="text-slate-200">Manual Editor:</strong> load a YouTube video, enter the part to keep, review your edits, then create the video. AI is optional.</li>
      <li><strong className="text-slate-200">AI Gaming Highlights:</strong> load a video, choose a mode and model, approve usage, then click Find My Highlights. Review every suggestion before export.</li>
      <li><strong className="text-slate-200">Vertical Shorts:</strong> set times for up to 10 phone-format clips. Each clip has its own subtitle and layout controls.</li>
      <li><strong className="text-slate-200">Batch Export:</strong> collect clips, choose each clip's quality and shape, and export them in order. Download MP4s individually or together in a ZIP.</li>
      <li><strong className="text-slate-200">Settings:</strong> save your provider key privately, refresh models, choose one, save and test it. You can remember a different key/model for each provider.</li>
      <li><strong className="text-slate-200">Keep it simple:</strong> start with one provider and the No Commentary Cinematic Gaming preset. Separate task models are optional and may add API usage.</li>
    </ul>
  </details>;
}
