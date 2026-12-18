import { beforeEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ClipExportSettings, TimeInput, validClip } from "./ClipExportSettings";
import { GamingHighlights, MetadataEditor } from "./GamingHighlights";
import { BatchExport } from "./BatchExport";
import { StudioSettings } from "./StudioSettings";
import { cinematicClip, type ClipMetadata, type SourceInfo } from "../studioTypes";
import * as api from "../studioApi";
import { settingsFixture, modelFixture } from "./aiTestFixtures";

vi.mock("../studioApi", () => ({ loadSources: vi.fn(), loadYouTube: vi.fn(), uploadSource: vi.fn(),
  estimateAnalysis: vi.fn(), startAnalysis: vi.fn(), getAnalysis: vi.fn(), cancelAnalysis: vi.fn(),
  createExport: vi.fn(), getExports: vi.fn(), retryExport: vi.fn(), providerInfo: vi.fn(), testProvider: vi.fn(),
  readAISettings: vi.fn(), listAIModels: vi.fn(), saveAIProvider: vi.fn(), saveAITasks: vi.fn(), removeAIKey: vi.fn() }));

const source: SourceInfo = { id: "a".repeat(24), title: "Test gameplay", kind: "local", duration: 120, width: 1920, height: 1080, fps: 30, has_audio: true, ready: true };
const metadata: ClipMetadata = { titles: ["Observed action", "A gameplay moment", "A scene worth keeping"], description: "A test description.", tags: ["gaming"], thumbnail_text: "ACTION", thumbnail_concept: "Frame from the actual clip", game_category: "Gaming", selection_reason: "Observed test evidence" };

beforeEach(() => {
  vi.resetAllMocks(); localStorage.clear();
  vi.mocked(api.loadSources).mockResolvedValue([source]);
  vi.mocked(api.getExports).mockResolvedValue([]);
  vi.mocked(api.readAISettings).mockResolvedValue(settingsFixture());
  vi.mocked(api.listAIModels).mockImplementation(async provider => ({ provider, models: [modelFixture(provider)], compatible_saved_models: [], cached_for_seconds: 300 }));
  vi.mocked(api.estimateAnalysis).mockResolvedValue({ chunks: 1, frames: 8, audio_seconds: 0, provider_requests: 1, duration_seconds: 120, cached_source: true, warning: "Check provider billing", data_sent: "Frames", approval_id: "reviewed-tasks" });
  vi.mocked(api.providerInfo).mockResolvedValue({ gemini_configured: false, gemini_model: "vision", ollama_model: "local-vision", ollama: { reachable: false, models: [] }, chunk_seconds: 120, frames_per_chunk: 8, max_hours: 12, max_source_upload_mb: 20480 });
});

describe("clip controls", () => {
  it("applies original-audio cinematic defaults and exposes all existing presets", async () => {
    const clip = cinematicClip(source);
    clip.audio.normalize_loudnorm = true; clip.subtitles_enabled = true; clip.vertical_zoom = 1.8;
    const onChange = vi.fn();
    render(<ClipExportSettings clip={clip} onChange={onChange} source={source} />);
    fireEvent.click(screen.getByText("Subtitles, audio, fades & enhancement"));
    fireEvent.click(screen.getByRole("button", { name: "Apply No Commentary Cinematic preset" }));
    const result = onChange.mock.calls[0][0];
    expect(result.audio.normalize_loudnorm).toBe(false);
    expect(result.subtitles_enabled).toBe(false);
    expect(result.vertical_zoom).toBe(1);
    expect(result.fades.fade_in_duration).toBe(0);
    expect(screen.getByRole("option", { name: "4K60 · 60 fps" })).toBeTruthy();
    expect(validClip({ ...clip, end: source.duration+1 }, source)).toBe(false);
  });

  it("validates timestamp typing rather than turning malformed times into zero", () => {
    const change = vi.fn();
    render(<TimeInput label="Start time" value={0} onChange={change} />);
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "01:32:16" } });
    expect(change).toHaveBeenLastCalledWith(5536);
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "00:99:00" } });
    expect(Number.isNaN(change.mock.calls[change.mock.calls.length - 1]?.[0])).toBe(true);
    expect(screen.getByText("Use 01:32:16 or seconds.")).toBeTruthy();
  });

  it("edits metadata fields independently and copies the selected title", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    const onChange = vi.fn();
    render(<MetadataEditor value={metadata} onChange={onChange} />);
    fireEvent.click(screen.getByText("YouTube titles, description & thumbnail ideas"));
    fireEvent.change(screen.getByLabelText("Title option 2"), { target: { value: "Edited title" } });
    expect(onChange).toHaveBeenCalledWith({ ...metadata, titles: [metadata.titles[0], "Edited title", metadata.titles[2]] });
    fireEvent.click(screen.getByRole("button", { name: "Copy Title option 1" }));
    await waitFor(() => expect(writeText).toHaveBeenCalledWith("Observed action"));
  });
});

it("requires an explicit usage review and cloud consent before starting analysis", async () => {
  const user = userEvent.setup();
  vi.mocked(api.estimateAnalysis).mockResolvedValue({ chunks: 2, frames: 16, audio_seconds: 135, provider_requests: 2, duration_seconds: 120, cached_source: true, warning: "Provider usage may be billed.", data_sent: "Frames and chunk audio" });
  vi.mocked(api.startAnalysis).mockResolvedValue({ id: "b".repeat(24), source_id: source.id, stage: "queued", progress: 0, completed_chunks: 0, total_chunks: 2, message: "Waiting", clips: [], removals: [], warnings: [], cache_hit: false, requests_completed: 0 });
  vi.mocked(api.getAnalysis).mockResolvedValue({ id: "b".repeat(24), source_id: source.id, stage: "ready", progress: 100, completed_chunks: 2, total_chunks: 2, message: "No supported highlights", clips: [], removals: [], warnings: [], cache_hit: false, requests_completed: 2 });
  render(<GamingHighlights choice={{ provider: "gemini", model: "vision" }} onChoice={vi.fn()} onQueue={vi.fn()} onManual={vi.fn()} />);
  await user.selectOptions(await screen.findByLabelText("Or reuse a loaded video"), source.id);
  await user.click(screen.getByRole("button", { name: /Shorts/ }));
  expect(api.startAnalysis).not.toHaveBeenCalled();
  const start = await screen.findByRole("button", { name: "Find My Highlights" });
  expect((start as HTMLButtonElement).disabled).toBe(true);
  await user.click(screen.getByLabelText(/I approve sending the described evidence/));
  await user.click(screen.getByRole("button", { name: "Refresh usage review" }));
  await waitFor(() => expect((screen.getByLabelText(/I approve sending the described evidence/) as HTMLInputElement).checked).toBe(false));
  await user.click(screen.getByLabelText(/I approve sending the described evidence/));
  await user.click(screen.getByRole("button", { name: "Find My Highlights" }));
  expect(api.startAnalysis).toHaveBeenCalledWith(expect.objectContaining({ mode: "shorts", cloud_consent: true, source_id: source.id }));
});

it("shows failure and retry controls in the export queue", async () => {
  const clip = cinematicClip(source);
  const failed = { id: "queue", stage: "error" as const, download_url: null, error: "A clip failed", items: [{ id: "item", clip, stage: "error" as const, progress: 0, message: "Encoder failed", error: "Test failure", elapsed_seconds: 2 }] };
  vi.mocked(api.getExports).mockResolvedValue([failed]);
  vi.mocked(api.retryExport).mockResolvedValue({ ...failed, stage: "running", items: [{ ...failed.items[0], stage: "queued", error: null }] });
  render(<BatchExport clips={[]} onChange={vi.fn()} />);
  fireEvent.click(await screen.findByRole("button", { name: "Retry this clip" }));
  await waitFor(() => expect(api.retryExport).toHaveBeenCalledWith("queue", "item"));
});

it("queues only approved removals and preserves edited metadata", async () => {
  const request = { source_id: source.id, mode: "shorts", range_start: 0, range_end: 120, prompt: "", provider: "ollama", model: "vision" };
  localStorage.setItem("streamcut-analysis", JSON.stringify({ id: "c".repeat(24), request }));
  vi.mocked(api.getAnalysis).mockResolvedValue({ id: "c".repeat(24), source_id: source.id, stage: "ready", progress: 100, completed_chunks: 1, total_chunks: 1,
    message: "Test analysis", warnings: [], cache_hit: false, requests_completed: 1,
    clips: [{ id: "clip1", start: 0, end: 30, duration: 30, confidence: .9, description: "Test action", evidence_times: [0], metadata }],
    removals: [{ id: "cut1", start: 5, end: 10, kind: "loading", reason: "Test loading screen", evidence_times: [5], status: "pending" }] });
  const onQueue = vi.fn();
  render(<GamingHighlights choice={{ provider: "ollama", model: "vision" }} onChoice={vi.fn()} onQueue={onQueue} onManual={vi.fn()} />);
  const queue = await screen.findByRole("button", { name: "Add selected clips to Batch Export" });
  fireEvent.click(queue);
  expect(onQueue.mock.calls[0][0][0].cuts).toEqual([]);
  fireEvent.change(screen.getByRole("combobox", { name: /Decision for removal/ }), { target: { value: "approved" } });
  fireEvent.click(queue);
  expect(onQueue.mock.calls[1][0][0].cuts).toEqual([{ start: "5", end: "10", reason: "Test loading screen" }]);
  expect(onQueue.mock.calls[1][0][0].metadata.titles).toEqual(metadata.titles);
});

it("never fills the key input with a saved secret and requires consent to test", async () => {
  vi.mocked(api.testProvider).mockResolvedValue({ ok: true, message: "Connected", test_result: "purple" });
  render(<StudioSettings onSaved={vi.fn()} health={null} />);
  await waitFor(() => expect((screen.getByLabelText("Available AI model") as HTMLSelectElement).value).toBe("vision"));
  expect((screen.getByLabelText("Private API key") as HTMLInputElement).value).toBe("");
  const button = screen.getByRole("button", { name: "Test connection" }) as HTMLButtonElement;
  expect(button.disabled).toBe(true);
  fireEvent.click(screen.getByLabelText(/Allow one small provider request/));
  fireEvent.click(button);
  await waitFor(() => expect(api.testProvider).toHaveBeenCalledWith({ provider: "gemini", model: "vision" }, true, "vision"));
});
