import { beforeEach, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { DownloaderSettings } from "./DownloaderSettings";
import { FullDownloadFallback } from "./FullDownloadFallback";
import { ManualSourcePanel } from "./ManualSourcePanel";
import * as api from "../studioApi";
import type { SourceInfo } from "../studioTypes";

vi.mock("../studioApi", () => ({ loadSources: vi.fn(), uploadSource: vi.fn() }));
const local: SourceInfo = { id: "a".repeat(24), title: "OBS recording.mkv", kind: "local", duration: 60, width: 1920, height: 1080, fps: 60, has_audio: true, ready: true };
beforeEach(() => {
  vi.resetAllMocks(); vi.unstubAllGlobals();
  vi.mocked(api.loadSources).mockResolvedValue([local]);
});

it("copies a Manual Editor recording locally and exposes its ready source ID", async () => {
  vi.mocked(api.uploadSource).mockResolvedValue(local);
  const onSource = vi.fn();
  render(<ManualSourcePanel mode="local" onMode={vi.fn()} source={null} onSource={onSource} disabled={false}><p>YouTube form</p></ManualSourcePanel>);
  expect(screen.queryByText("YouTube form")).toBeNull();
  const file = new File(["test video bytes"], "OBS recording.mkv", { type: "video/x-matroska" });
  fireEvent.change(screen.getByLabelText("Choose local recording for Manual Editor"), { target: { files: [file] } });
  await waitFor(() => expect(onSource).toHaveBeenLastCalledWith(local));
  expect(onSource).toHaveBeenCalledWith(null);
  expect(api.uploadSource).toHaveBeenCalledWith(file, expect.any(Function));
});

it("reuses a cached local recording without an upload or a YouTube call", async () => {
  const onSource = vi.fn();
  render(<ManualSourcePanel mode="local" onMode={vi.fn()} source={null} onSource={onSource} disabled={false}><p>YouTube form</p></ManualSourcePanel>);
  fireEvent.change(await screen.findByLabelText("Reuse a local recording"), { target: { value: local.id } });
  expect(onSource).toHaveBeenCalledWith(local);
  expect(api.uploadSource).not.toHaveBeenCalled();
});

it("requires explicit full-video approval bound to the current link", async () => {
  const retry = vi.fn().mockResolvedValue(undefined);
  const { rerender } = render(<FullDownloadFallback available={true} url="https://youtu.be/one" disabled={false} onRetry={retry} />);
  const button = screen.getByRole("button", { name: "Retry with approved full-video fallback" }) as HTMLButtonElement;
  expect(button.disabled).toBe(true);
  fireEvent.click(button); expect(retry).not.toHaveBeenCalled();
  fireEvent.click(screen.getByLabelText(/I own this video or have permission/));
  fireEvent.click(button); await waitFor(() => expect(retry).toHaveBeenCalledTimes(1));
  rerender(<FullDownloadFallback available={true} url="https://youtu.be/two" disabled={false} onRetry={retry} />);
  expect(button.disabled).toBe(true);
  rerender(<FullDownloadFallback available={false} url="https://youtu.be/two" disabled={false} onRetry={retry} />);
  expect(screen.queryByRole("button")).toBeNull();
});

it("checks the official downloader release only after clicking and never auto-installs", async () => {
  const fetch = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ installed: "2026.12.6", latest: "2026.12.12", update_available: true, backend_uses: "Backend Python", ejs: "0.9.0", node: "v24", ffmpeg: "FFmpeg", message: "No automatic install", update_command: "python -m pip install", uv_update_command: "uv pip install" }) });
  vi.stubGlobal("fetch", fetch);
  render(<DownloaderSettings />);
  expect(fetch).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Check for yt-dlp Updates" }));
  await screen.findByText(/Update available/);
  expect(fetch).toHaveBeenCalledOnce();
  expect(fetch).toHaveBeenCalledWith("/api/downloader/updates", { headers: { "X-StreamCut-Client": "studio" } });
  expect(screen.getByText("Tool details & update instructions").closest("details")?.open).toBe(false);
});

it("shows an actionable update-check failure without hiding the button", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, json: async () => ({ detail: "Check your connection and retry." }) }));
  render(<DownloaderSettings />);
  fireEvent.click(screen.getByRole("button", { name: "Check for yt-dlp Updates" }));
  expect(await screen.findByRole("alert")).toHaveProperty("textContent", "Check your connection and retry.");
  expect((screen.getByRole("button", { name: "Check for yt-dlp Updates" }) as HTMLButtonElement).disabled).toBe(false);
});
