import { useState } from "react";

export function FullDownloadFallback({ available, url, disabled, onRetry }: { available: boolean; url: string; disabled: boolean; onRetry: () => Promise<void> }) {
  const [approvedLink, setApprovedLink] = useState<string | null>(null);
  if (!available) return null;
  const approved = !!url.trim() && approvedLink === url.trim();
  return <section className="studio-card space-y-4"><h3 className="font-semibold">Try a full-video download and local trim</h3><p className="studio-help">This uses only normally available sources. A long video can use substantial time, data and disk space. Restricted content remains unavailable.</p><label className="studio-check"><input type="checkbox" checked={approved} disabled={disabled} onChange={e => setApprovedLink(e.target.checked ? url.trim() : null)} />I own this video or have permission to download it. I approve downloading the full available video and trimming it locally if section downloading fails.</label><button className="studio-button" type="button" disabled={!approved || disabled} onClick={() => void onRetry()}>Retry with approved full-video fallback</button><p className="studio-help">You can also choose Local / OBS recording in step 1.</p></section>;
}
