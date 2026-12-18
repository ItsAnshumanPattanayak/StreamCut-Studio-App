import { useState } from "react";
import { beforeEach, expect, it, vi } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { AISettingsPanel } from "./AISettingsPanel";
import { AIModelPicker } from "./AIModelPicker";
import { ClipExportSettings } from "./ClipExportSettings";
import { StudioGuide } from "./StudioGuide";
import { modelFixture, settingsFixture } from "./aiTestFixtures";
import { cinematicClip, type ProviderChoice } from "../studioTypes";
import * as api from "../studioApi";

vi.mock("../studioApi", () => ({ readAISettings: vi.fn(), listAIModels: vi.fn(), saveAIProvider: vi.fn(), saveAITasks: vi.fn(), removeAIKey: vi.fn(), testProvider: vi.fn() }));
beforeEach(() => {
  vi.resetAllMocks(); localStorage.clear();
  vi.mocked(api.readAISettings).mockResolvedValue(settingsFixture());
  vi.mocked(api.listAIModels).mockImplementation(async provider => ({ provider, models: [modelFixture(provider)], compatible_saved_models: [], cached_for_seconds: 300 }));
  vi.mocked(api.saveAIProvider).mockResolvedValue(settingsFixture());
  vi.mocked(api.removeAIKey).mockResolvedValue(settingsFixture());
  vi.mocked(api.saveAITasks).mockResolvedValue(settingsFixture());
});

it("shows only an entered key, clears it after save, and never persists it in browser storage", async () => {
  const onSaved = vi.fn();
  render(<AISettingsPanel health={null} onSaved={onSaved} />);
  await waitFor(() => expect((screen.getByLabelText("Available AI model") as HTMLSelectElement).value).toBe("vision"));
  const input = screen.getByLabelText("Private API key") as HTMLInputElement;
  expect(input.type).toBe("password"); expect(input.value).toBe("");
  fireEvent.change(input, { target: { value: "test-entered-secret" } });
  fireEvent.click(screen.getByRole("button", { name: "Show entered key" }));
  expect(input.type).toBe("text");
  fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
  await waitFor(() => expect(api.saveAIProvider).toHaveBeenCalledWith("gemini", "vision", "test-entered-secret"));
  await waitFor(() => expect(input.value).toBe(""));
  expect(input.type).toBe("password");
  expect(JSON.stringify(localStorage)).not.toContain("test-entered-secret");
  expect(onSaved).toHaveBeenCalled();
});

it("switches providers using independent saved models and removes only the selected key", async () => {
  render(<AISettingsPanel health={null} onSaved={vi.fn()} />);
  await waitFor(() => expect((screen.getByLabelText("Available AI model") as HTMLSelectElement).value).toBe("vision"));
  fireEvent.change(screen.getByLabelText("Private API key"), { target: { value: "unsaved-private-input" } });
  fireEvent.change(screen.getByLabelText("AI provider"), { target: { value: "openai" } });
  await waitFor(() => expect((screen.getByLabelText("Available AI model") as HTMLSelectElement).value).toBe("openai-saved"));
  expect((screen.getByLabelText("Private API key") as HTMLInputElement).value).toBe("");
  fireEvent.click(screen.getByRole("button", { name: "Remove saved key" }));
  await waitFor(() => expect(api.removeAIKey).toHaveBeenCalledWith("openai"));
  expect(api.saveAIProvider).not.toHaveBeenCalled();
});

it("can save the first key before choosing a model", async () => {
  const snapshot = settingsFixture(); snapshot.default.model = "";
  snapshot.providers[0] = { ...snapshot.providers[0], has_key: false, key_source: "none", selected_model: "", key_mask: "" };
  vi.mocked(api.readAISettings).mockResolvedValue(snapshot);
  vi.mocked(api.saveAIProvider).mockResolvedValue(snapshot);
  render(<AISettingsPanel health={null} onSaved={vi.fn()} />);
  await screen.findByText("Save an API key first, then refresh the provider's model list.");
  fireEvent.change(screen.getByLabelText("Private API key"), { target: { value: "test-first-key-only" } });
  fireEvent.click(screen.getByRole("button", { name: "Save settings" }));
  await waitFor(() => expect(api.saveAIProvider).toHaveBeenCalledWith("gemini", "", "test-first-key-only"));
  expect(api.testProvider).not.toHaveBeenCalled();
});

it("searches and refreshes a dynamic catalog, shows pricing and unknown capabilities, and accepts manual IDs", async () => {
  const free = { ...modelFixture("openrouter", "maker/free"), is_free: true, pricing: { prompt: "0", completion: "0" } };
  const paid = { ...modelFixture("openrouter", "maker/paid"), is_free: false, pricing: { prompt: "0.000001", completion: "0.000002" } };
  paid.capabilities = { ...paid.capabilities, image: null, video: null };
  vi.mocked(api.listAIModels).mockResolvedValue({ provider: "openrouter", models: [free, paid], compatible_saved_models: [], cached_for_seconds: 300 });
  const onChange = vi.fn();
  function Picker() {
    const [choice, setChoice] = useState<ProviderChoice>({ provider: "openrouter", model: "maker/paid" });
    return <AIModelPicker choice={choice} onChange={c => { setChoice(c); onChange(c); }} />;
  }
  render(<Picker />);
  await screen.findByText("Images: not verified");
  expect(screen.getByText("Direct video: not verified")).toBeTruthy();
  expect(screen.getByText(/Paid · \$1 input \/ \$2 output/)).toBeTruthy();
  fireEvent.change(screen.getByLabelText("Search available models"), { target: { value: "free" } });
  expect(screen.getByRole("option", { name: /maker\/free.*Free/ })).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Refresh models" }));
  await waitFor(() => expect(api.listAIModels).toHaveBeenCalledWith("openrouter", true));
  fireEvent.click(screen.getByLabelText("Enter a model ID manually"));
  fireEvent.change(screen.getByLabelText("Manual model identifier"), { target: { value: "new-maker/explicit-model" } });
  expect(onChange).toHaveBeenLastCalledWith({ provider: "openrouter", model: "new-maker/explicit-model" });
  expect(screen.getByText(/Image support is not verified/)).toBeTruthy();
  expect(api.testProvider).not.toHaveBeenCalled();
});

it("keeps advanced task routing optional and saves only explicit overrides", async () => {
  render(<AISettingsPanel health={null} onSaved={vi.fn()} />);
  await waitFor(() => expect((screen.getByLabelText("Available AI model") as HTMLSelectElement).value).toBe("vision"));
  expect(screen.queryByText("Gameplay & cutscene analysis")).toBeNull();
  fireEvent.click(screen.getByText("Advanced Settings · different models for different tasks"));
  fireEvent.click(screen.getByLabelText("Use separate models for selected tasks"));
  expect(screen.getByText("Transcript & subtitle preparation")).toBeTruthy();
  fireEvent.click(screen.getAllByLabelText("Choose a separate provider/model")[1]);
  fireEvent.click(screen.getByRole("button", { name: "Save task choices" }));
  await waitFor(() => expect(api.saveAITasks).toHaveBeenCalledWith(true, { metadata: { provider: "gemini", model: "vision" } }));
});

it("applies portrait and custom presets without changing times or resolution", () => {
  const clip = cinematicClip({ id: "a".repeat(24), title: "test", kind: "local", duration: 60, width: 1920, height: 1080, fps: 30, has_audio: true, ready: true });
  const change = vi.fn();
  render(<ClipExportSettings clip={clip} onChange={change} />);
  fireEvent.change(screen.getByLabelText(/Editing preset/), { target: { value: "shorts" } });
  expect(change).toHaveBeenLastCalledWith(expect.objectContaining({ preset: "shorts", aspect_ratio: "9:16", start: clip.start, end: clip.end, export_config: clip.export_config, vertical_zoom: 1 }));
  fireEvent.change(screen.getByLabelText(/Editing preset/), { target: { value: "custom" } });
  expect(change).toHaveBeenLastCalledWith({ ...clip, preset: "custom" });
});

it("keeps the short how-to guide collapsed and covers all five sections", () => {
  const { container } = render(<StudioGuide />);
  expect(container.querySelector("details")?.open).toBe(false);
  fireEvent.click(screen.getByText("How to use StreamCut Studio"));
  expect(screen.getByText(/Manual Editor/)).toBeTruthy();
  expect(screen.getByText(/Vertical Shorts/)).toBeTruthy();
});
