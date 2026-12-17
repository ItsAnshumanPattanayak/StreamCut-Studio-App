import { useRef, useState } from "react";
import {
  FileAudio,
  FileImage,
  FileVideo,
  Plus,
  Tag,
  Trash2,
  UploadCloud,
} from "lucide-react";
import type { MediaAsset } from "../types";

interface Props {
  assets: MediaAsset[];
  onUpload: (file: File, tag?: string) => Promise<void>;
  onRename: (assetId: string, newTag: string) => Promise<void>;
  onDelete: (assetId: string) => Promise<void>;
  onInsertTag: (tag: string) => void;
}

export function MediaTray({
  assets,
  onUpload,
  onRename,
  onDelete,
  onInsertTag,
}: Props) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragging, setDragging] = useState(false);
  const [customTag, setCustomTag] = useState("");
  const [uploading, setUploading] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editingTag, setEditingTag] = useState("");
  const [err, setErr] = useState<string | null>(null);

  const handleFiles = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    setErr(null);
    try {
      for (let i = 0; i < files.length; i++) {
        const tagToUse = i === 0 && customTag.trim() ? customTag.trim() : undefined;
        await onUpload(files[i], tagToUse);
      }
      setCustomTag("");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Upload failed");
    } finally {
      setUploading(false);
    }
  };

  const commitRename = async (assetId: string) => {
    if (!editingTag.trim()) {
      setEditingId(null);
      return;
    }
    try {
      setErr(null);
      await onRename(assetId, editingTag.trim());
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Rename failed");
    } finally {
      setEditingId(null);
    }
  };

  return (
    <section className="rounded-xl border border-slate-800/90 bg-[#0e121b] p-4 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Tag className="h-4 w-4 text-emerald-400" />
          <h2 className="text-sm font-semibold text-white">
            2. Meme & SFX Media Tray
          </h2>
        </div>
        <span className="text-[11px] text-slate-400">
          Reference with <code className="text-emerald-300">@tag</code>
        </span>
      </div>

      {/* Optional tag + Dropzone */}
      <div className="mb-2.5 flex gap-2">
        <input
          type="text"
          value={customTag}
          onChange={(e) => setCustomTag(e.target.value)}
          placeholder="Optional tag (e.g. @meme1)"
          className="flex-1 rounded-lg border border-slate-800 bg-[#121622] px-3 py-1.5 text-xs text-slate-200 placeholder-slate-500 outline-none focus:border-emerald-500"
        />
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={uploading}
          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600/20 px-3 py-1.5 text-xs font-semibold text-emerald-300 ring-1 ring-emerald-500/30 transition hover:bg-emerald-600/30 disabled:opacity-50"
        >
          <Plus className="h-3.5 w-3.5" />
          {uploading ? "Uploading..." : "Add Media"}
        </button>
      </div>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          void handleFiles(e.dataTransfer.files);
        }}
        onClick={() => inputRef.current?.click()}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed px-3 py-4 text-center transition ${
          dragging
            ? "border-emerald-400 bg-emerald-500/10"
            : "border-slate-800 bg-[#111521] hover:border-slate-700"
        }`}
      >
        <UploadCloud className="mb-1.5 h-5 w-5 text-slate-400" />
        <p className="text-xs text-slate-300">
          Drop meme clips, images, or SFX here
        </p>
        <p className="mt-0.5 text-[10px] text-slate-500">
          .mp4, .mov, .gif, .png, .jpg, .mp3, .wav
        </p>
        <input
          ref={inputRef}
          type="file"
          multiple
          accept=".mp4,.mov,.gif,.webm,.mkv,.png,.jpg,.jpeg,.webp,.mp3,.wav,.m4a"
          onChange={(e) => void handleFiles(e.target.files)}
          className="hidden"
        />
      </div>

      {err ? (
        <p className="mt-2 rounded bg-rose-500/10 px-2.5 py-1.5 text-xs text-rose-300">
          {err}
        </p>
      ) : null}

      {/* Uploaded Assets List */}
      <div className="mt-3 space-y-2">
        {assets.length === 0 ? (
          <p className="py-2 text-center text-xs text-slate-500">
            No local memes or SFX uploaded yet.
          </p>
        ) : (
          assets.map((asset) => {
            const Icon =
              asset.media_type === "video"
                ? FileVideo
                : asset.media_type === "image"
                  ? FileImage
                  : FileAudio;
            return (
              <div
                key={asset.id}
                className="flex items-center justify-between gap-2 rounded-lg border border-slate-800/80 bg-[#121622] px-2.5 py-2"
              >
                <div className="flex min-w-0 items-center gap-2.5">
                  <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-slate-800/80 text-emerald-300">
                    <Icon className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5">
                      {editingId === asset.id ? (
                        <input
                          autoFocus
                          value={editingTag}
                          onChange={(e) => setEditingTag(e.target.value)}
                          onBlur={() => void commitRename(asset.id)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter") void commitRename(asset.id);
                            if (e.key === "Escape") setEditingId(null);
                          }}
                          className="w-24 rounded border border-emerald-500 bg-slate-900 px-1.5 py-0.5 text-xs font-semibold text-emerald-300 outline-none"
                        />
                      ) : (
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(asset.id);
                            setEditingTag(asset.tag);
                          }}
                          title="Click to rename tag"
                          className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-xs font-semibold text-emerald-300 hover:bg-emerald-500/25"
                        >
                          {asset.tag}
                        </button>
                      )}
                      {asset.duration ? (
                        <span className="text-[10px] text-slate-400">
                          {asset.duration.toFixed(1)}s
                        </span>
                      ) : null}
                      {asset.media_type === "video" && asset.has_audio === false ? (
                        <span className="rounded bg-slate-800 px-1 py-0.5 text-[9px] text-slate-400">
                          muted
                        </span>
                      ) : null}
                    </div>
                    <p className="truncate text-[11px] text-slate-400">
                      {asset.original_name}
                    </p>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-1">
                  <button
                    type="button"
                    onClick={() => onInsertTag(asset.tag)}
                    className="rounded bg-slate-800 px-2 py-1 text-[10px] font-medium text-slate-200 hover:bg-violet-600 hover:text-white"
                    title="Insert tag into prompt"
                  >
                    Insert
                  </button>
                  <button
                    type="button"
                    onClick={() => void onDelete(asset.id)}
                    className="rounded p-1 text-slate-500 hover:bg-rose-500/15 hover:text-rose-400"
                    title="Remove asset"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            );
          })
        )}
      </div>
    </section>
  );
}
