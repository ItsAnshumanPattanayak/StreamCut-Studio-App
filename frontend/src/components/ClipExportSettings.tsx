import type { ExportClip, SourceInfo } from "../studioTypes";
import { formatSeconds, parseTimestampToSeconds, type ExportConfig } from "../types";
import { useState } from "react";

export function TimeInput({ label, value, onChange }: { label: string; value: number; onChange: (n: number) => void }) {
  const [text, setText] = useState<string | null>(null);
  const [error, setError] = useState(false);
  return <label className="block text-xs text-slate-400">{label}<input className="studio-input mt-1 font-mono" value={text ?? formatSeconds(value)} onChange={e => {
    const raw = e.target.value; setText(raw);
    const match = raw.match(/^(?:(\d+):)?(\d{1,2}):(\d{1,2}(?:\.\d+)?)$/);
    const valid = (!!match && Number(match[2]) < 60 && Number(match[3]) < 60) || /^\d+(\.\d+)?$/.test(raw);
    setError(!valid); onChange(valid ? parseTimestampToSeconds(raw) : NaN);
  }} onBlur={() => { if (!error) setText(null); }} aria-invalid={error} />{error && <span className="text-rose-300">Use 01:32:16 or seconds.</span>}</label>;
}

export function validClip(clip: ExportClip, source?: SourceInfo | null) {
  return Number.isFinite(clip.start) && Number.isFinite(clip.end) && clip.start >= 0 && clip.end > clip.start && (!source || clip.end <= source.duration + 0.05) && clip.name.trim().length > 0;
}

export function ClipExportSettings({ clip, onChange, source }: { clip: ExportClip; onChange: (c: ExportClip) => void; source?: SourceInfo | null }) {
  const quality = (patch: Partial<ExportConfig>) => onChange({ ...clip, export_config: { ...clip.export_config, ...patch } });
  const applyPreset = (preset: NonNullable<ExportClip["preset"]>) => onChange(preset === "custom" ? { ...clip, preset } : {
    ...clip, preset, aspect_ratio: preset === "shorts" ? "9:16" : "16:9", subtitles_enabled: false,
    audio: { normalize_loudnorm: false, volume_boost_db: 0, target_lufs: -14 },
    fades: { fade_in_duration: 0, fade_out_duration: 0, crossfade_cuts: false, crossfade_duration: 0.4 },
    vertical_style: "blur_center_zoom", vertical_zoom: 1,
  });
  return <div className="space-y-3">
    <label className="studio-label">Editing preset<select className="studio-input" value={clip.preset ?? "custom"} onChange={e => applyPreset(e.target.value as NonNullable<ExportClip["preset"]>)}><option value="cinematic">No Commentary Cinematic Gaming</option><option value="shorts">Vertical Gaming Shorts</option><option value="custom">Custom Editing</option></select><span className="studio-help">Cinematic and Shorts keep original game audio and reset subtitles, fades and zoom. Custom keeps your choices. Times and resolution stay under your control.</span></label>
    <label className="block text-xs text-slate-400">Video name<input className="studio-input mt-1" value={clip.name} maxLength={120} onChange={e => onChange({ ...clip, name: e.target.value })} /></label>
    <div className="grid grid-cols-2 gap-3"><TimeInput label="Start time" value={clip.start} onChange={start => onChange({ ...clip, start })} /><TimeInput label="End time" value={clip.end} onChange={end => onChange({ ...clip, end })} /></div>
    {!validClip(clip, source) && <p className="studio-error">Choose a name and valid start/end times inside the source.</p>}
    <div className="grid gap-3 sm:grid-cols-2">
      <label className="block text-xs text-slate-400">Shape<select className="studio-input mt-1" value={clip.aspect_ratio} onChange={e => onChange({ ...clip, aspect_ratio: e.target.value as "16:9" | "9:16" })}><option value="16:9">Horizontal · 16:9</option><option value="9:16">Vertical · 9:16</option></select></label>
      <label className="block text-xs text-slate-400">Resolution & frame rate<select className="studio-input mt-1" value={clip.export_config.quality_preset} onChange={e => quality({ quality_preset: e.target.value as ExportConfig["quality_preset"] })}>{["1080p", "1080p60", "1440p", "1440p60", "4k", "4k60"].map(q => <option key={q} value={q}>{q.toUpperCase()} · {q.endsWith("60") ? "60" : "30"} fps</option>)}</select></label>
    </div>
    <details className="rounded-lg border border-slate-800 p-3"><summary className="text-xs cursor-pointer">Subtitles, audio, fades & enhancement</summary><div className="mt-3 space-y-3">
      <button className="studio-button secondary text-xs" type="button" onClick={() => applyPreset("cinematic")}>Apply No Commentary Cinematic preset</button>
      <p className="text-xs text-slate-500">Original game audio. No automatic music, memes, subtitles, or aggressive zoom.</p>
      <label className="flex gap-2 text-sm"><input type="checkbox" checked={clip.subtitles_enabled} onChange={e => onChange({ ...clip, subtitles_enabled: e.target.checked })} />Add subtitles (local Whisper)</label>
      {clip.subtitles_enabled && (clip.aspect_ratio === "16:9" ? <label className="block text-xs text-slate-400">Subtitle style<select className="studio-input mt-1" value={clip.subtitle_style} onChange={e => onChange({ ...clip, subtitle_style: e.target.value as ExportClip["subtitle_style"] })}><option value="gaming_pop">Bold pop</option><option value="karaoke_highlight">Highlight words</option><option value="neon_glow">Neon glow</option><option value="minimal_clean">Clean text</option></select></label> : <div className="grid grid-cols-2 gap-3">
        <label className="text-xs text-slate-400">Highlight color<input aria-label="Clip subtitle highlight color" className="block mt-1" type="color" value={clip.vertical_subtitles.highlight_color} onChange={e => onChange({ ...clip, vertical_subtitles: { ...clip.vertical_subtitles, highlight_color: e.target.value.toUpperCase() } })} /></label>
        <label className="text-xs text-slate-400">Word style<select className="studio-input mt-1" value={clip.vertical_subtitles.pop_style} onChange={e => onChange({ ...clip, vertical_subtitles: { ...clip.vertical_subtitles, pop_style: e.target.value as "word_highlight_pop" | "single_word_pop" } })}><option value="word_highlight_pop">Highlight words</option><option value="single_word_pop">One word at a time</option></select></label>
      </div>)}
      {clip.aspect_ratio === "9:16" && <><label className="block text-xs text-slate-400">Portrait layout<select className="studio-input mt-1" value={clip.vertical_style} onChange={e => onChange({ ...clip, vertical_style: e.target.value as ExportClip["vertical_style"] })}><option value="blur_center_zoom">Keep full game frame · blurred background</option><option value="full_vertical_crop">Fill screen · crop sides</option></select></label><p className="text-xs text-amber-200">Keeping the full frame preserves characters and HUD. Center cropping may hide important action or UI; automatic subject tracking is not applied.</p><label className="block text-xs text-slate-400">Zoom: {clip.vertical_zoom.toFixed(2)}×<input type="range" className="block w-full accent-violet-500" min={1} max={2} step={0.05} value={clip.vertical_zoom} onChange={e => onChange({ ...clip, vertical_zoom: Number(e.target.value) })} /></label></>}
      <div className="grid grid-cols-2 gap-3">{(["fade_in_duration", "fade_out_duration"] as const).map((field, index) => <label className="block text-xs text-slate-400" key={field}>{index ? "Fade out (seconds)" : "Fade in (seconds)"}<input className="studio-input mt-1" type="number" min={0} max={5} step={0.1} value={clip.fades[field]} onChange={e => onChange({ ...clip, fades: { ...clip.fades, [field]: Math.min(5, Math.max(0, Number(e.target.value))) } })} /></label>)}</div>
      <label className="flex gap-2 text-sm"><input type="checkbox" checked={clip.audio.normalize_loudnorm} onChange={e => onChange({ ...clip, audio: { ...clip.audio, normalize_loudnorm: e.target.checked } })} />Keep volume consistent</label>
      <label className="block text-xs text-slate-400">Volume adjustment: {clip.audio.volume_boost_db} dB<input className="block w-full accent-violet-500" type="range" min={-20} max={20} step={1} value={clip.audio.volume_boost_db} onChange={e => onChange({ ...clip, audio: { ...clip.audio, volume_boost_db: Number(e.target.value) } })} /></label>
      <label className="block text-xs text-slate-400">Picture improvement<select className="studio-input mt-1" value={clip.export_config.enhancer_tier} onChange={e => quality({ enhancer_tier: e.target.value as ExportConfig["enhancer_tier"] })}><option value="fast_studio">Fast Studio</option><option value="neural_shader">Neural Shader · Vulkan required</option><option value="deep_ai">Deep AI · external tools required</option></select></label>
      {clip.export_config.enhancer_tier === "deep_ai" && <><label className="block text-xs text-slate-400">Enhancement model<select className="studio-input mt-1" value={clip.export_config.deep_ai_model} onChange={e => quality({ deep_ai_model: e.target.value as ExportConfig["deep_ai_model"] })}><option value="realesr-animevideov3">Anime video</option><option value="realesrgan-x4plus">General video</option></select></label><label className="flex gap-2 text-sm"><input type="checkbox" checked={clip.export_config.enable_rife_interpolation} onChange={e => quality({ enable_rife_interpolation: e.target.checked })} />Use RIFE for 60 fps when available</label></>}
    </div></details>
  </div>;
}
