import { useState } from "react";
import { Clock, Link2, Loader2, Radio, User } from "lucide-react";
import type { VideoMetadata } from "../types";

interface Props {
  url: string;
  onChangeUrl: (url: string) => void;
  metadata: VideoMetadata | null;
  onFetchMetadata: () => Promise<void>;
  loading: boolean;
  error: string | null;
}

export function LivestreamPanel({
  url,
  onChangeUrl,
  metadata,
  onFetchMetadata,
  loading,
  error,
}: Props) {
  const [focused, setFocused] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void onFetchMetadata();
  };

  return (
    <section className="rounded-xl border border-slate-800/90 bg-[#0e121b] p-4 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Radio className="h-4 w-4 text-rose-400" />
          <h2 className="text-sm font-semibold text-white">
            1. Add your YouTube video
          </h2>
        </div>
        <span className="rounded-full bg-slate-800/80 px-2 py-0.5 text-[11px] text-slate-400">
          Choose a part to keep
        </span>
      </div>

      <form onSubmit={handleSubmit} className="flex gap-2">
        <div
          className={`relative flex-1 rounded-lg border transition ${
            focused ? "border-violet-500 bg-[#131826]" : "border-slate-800 bg-[#121622]"
          }`}
        >
          <Link2 className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-500" />
          <input
            type="url"
            value={url}
            onFocus={() => setFocused(true)}
            onBlur={() => setFocused(false)}
            onChange={(e) => onChangeUrl(e.target.value)}
            placeholder="https://www.youtube.com/watch?v=..."
            className="w-full bg-transparent py-2 pr-3 pl-9 text-sm text-slate-100 placeholder-slate-500 outline-none"
          />
        </div>
        <button
          type="submit"
          disabled={loading || !url.trim()}
          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-slate-700 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
          {loading ? "Loading…" : "Load video"}
        </button>
      </form>

      {error ? (
        <p className="mt-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
          {error}
        </p>
      ) : null}

      {metadata ? (
        <div className="mt-3 flex gap-3 rounded-lg border border-slate-800/80 bg-[#121622] p-2.5">
          {metadata.thumbnail ? (
            <img
              src={metadata.thumbnail}
              alt={metadata.title}
              className="h-20 w-36 shrink-0 rounded-md object-cover bg-slate-900"
            />
          ) : (
            <div className="flex h-20 w-36 shrink-0 items-center justify-center rounded-md bg-slate-900 text-xs text-slate-600">
              No Thumbnail
            </div>
          )}
          <div className="min-w-0 flex-1">
            <h3 className="line-clamp-2 text-xs font-semibold leading-snug text-white">
              {metadata.title}
            </h3>
            <div className="mt-2 flex flex-wrap items-center gap-3 text-[11px] text-slate-400">
              {metadata.uploader ? (
                <span className="inline-flex items-center gap-1">
                  <User className="h-3 w-3 text-slate-500" />
                  {metadata.uploader}
                </span>
              ) : null}
              <span className="inline-flex items-center gap-1 font-mono text-violet-300">
                <Clock className="h-3 w-3" />
                {metadata.duration_formatted}
              </span>
            </div>
          </div>
        </div>
      ) : null}
    </section>
  );
}
