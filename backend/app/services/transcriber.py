from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path
from typing import Callable, Optional

from google import genai

from ..config import settings
from .processes import safe_error, windows_subprocess_kwargs
from .credential_vault import credential_vault
from ..models import AIMode, SubtitleWindow
from .ass_generator import WordTimestamp


_WHISPER_MODEL_CACHE: dict[str, object] = {}


def _extract_audio_slice(
    video_path: Path,
    start_sec: float,
    end_sec: float,
    out_wav: Path,
) -> Path:
    """Extract only the requested subtitle time range as 16kHz mono WAV."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    duration = max(0.2, end_sec - start_sec)
    cmd = [
        "ffmpeg",
        "-y",
        "-ss",
        f"{start_sec:.3f}",
        "-t",
        f"{duration:.3f}",
        "-i",
        str(video_path),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        str(out_wav),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, **windows_subprocess_kwargs())
    if proc.returncode != 0 or not out_wav.exists():
        raise RuntimeError(f"Audio slice extraction failed: {proc.stderr[-500:]}")
    return out_wav


def _parse_offset_seconds(value: object) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    if s.endswith("s"):
        s = s[:-1]
    return float(s)


def _transcribe_slice_gemini(
    audio_path: Path,
    window_offset: float,
    api_key: str,
    model_name: str,
) -> list[WordTimestamp]:
    client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
    uploaded = client.files.upload(file=str(audio_path))
    try:
        interaction = client.interactions.create(
            model=model_name,
            input=[
                {
                    "type": "audio",
                    "uri": uploaded.uri,
                    "mime_type": "audio/wav",
                }
            ],
            generation_config={
                "transcription_config": {
                    "mode": {"type": "verbatim"},
                    "timestamp_granularities": ["word"],
                }
            },
        )
    finally:
        try:
            client.files.delete(name=uploaded.name)
        except Exception:
            pass

    words: list[WordTimestamp] = []
    for step in getattr(interaction, "steps", []) or []:
        for content in getattr(step, "content", []) or []:
            for ann in getattr(content, "annotations", []) or []:
                ann_dict = ann if isinstance(ann, dict) else getattr(ann, "__dict__", {})
                text = (ann_dict.get("text") or ann_dict.get("word") or "").strip()
                if not text:
                    continue
                start = _parse_offset_seconds(ann_dict.get("start_offset")) + window_offset
                end = _parse_offset_seconds(ann_dict.get("end_offset")) + window_offset
                if end <= start:
                    end = start + 0.15
                words.append(WordTimestamp(word=text, start=start, end=end))

    if not words and getattr(interaction, "output_text", None):
        # Safety fallback if annotations are missing: distribute words evenly
        tokens = [t for t in interaction.output_text.strip().split() if t]
        for idx, tok in enumerate(tokens):
            s = window_offset + idx * 0.32
            words.append(WordTimestamp(word=tok, start=s, end=s + 0.28))

    return words


def _get_whisper_model():
    from faster_whisper import WhisperModel

    key = f"{settings.whisper_model_size}:{settings.whisper_device}"
    if key in _WHISPER_MODEL_CACHE:
        return _WHISPER_MODEL_CACHE[key]

    device = settings.whisper_device
    if device == "auto":
        try:
            import ctranslate2

            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:
            device = "cpu"

    compute_type = "float16" if device == "cuda" else "int8"
    try:
        model = WhisperModel(settings.whisper_model_size, device=device, compute_type=compute_type)
    except Exception:
        model = WhisperModel(settings.whisper_model_size, device="cpu", compute_type="int8")

    _WHISPER_MODEL_CACHE[key] = model
    return model


def _transcribe_slice_whisper(audio_path: Path, window_offset: float) -> list[WordTimestamp]:
    model = _get_whisper_model()
    segments, _ = model.transcribe(str(audio_path), word_timestamps=True, vad_filter=True)
    words: list[WordTimestamp] = []
    for seg in segments:
        for w in getattr(seg, "words", None) or []:
            token = (w.word or "").strip()
            if not token:
                continue
            start = float(w.start) + window_offset
            end = float(w.end) + window_offset
            if end <= start:
                end = start + 0.12
            words.append(WordTimestamp(word=token, start=start, end=end))
    return words


def transcribe_subtitle_windows_sync(
    video_path: Path,
    windows: list[SubtitleWindow],
    work_dir: Path,
    ai_mode: AIMode = "gemini",
    transcribe_backend: str = "auto",
    api_key_override: Optional[str] = None,
    log_callback: Optional[Callable[[str], None]] = None,
) -> list[tuple[SubtitleWindow, list[WordTimestamp]]]:
    """Transcribe ONLY requested subtitle windows with word-level timestamps."""
    if not windows:
        return []

    use_gemini = False
    api_key = (api_key_override or credential_vault.get("gemini") or "").strip()
    if transcribe_backend == "gemini":
        use_gemini = True
    elif transcribe_backend == "auto" and ai_mode == "gemini" and api_key and api_key != "your_gemini_api_key_here":
        use_gemini = True

    results: list[tuple[SubtitleWindow, list[WordTimestamp]]] = []
    for idx, win in enumerate(windows):
        wav_path = work_dir / f"sub_slice_{idx}.wav"
        if log_callback:
            log_callback(f"Extracting audio slice {win.start} -> {win.end} for subtitles...")
        _extract_audio_slice(video_path, win.start_seconds, win.end_seconds, wav_path)

        words: list[WordTimestamp] = []
        if use_gemini:
            try:
                if log_callback:
                    log_callback(f"Transcribing slice {idx + 1}/{len(windows)} with {settings.gemini_transcribe_model}...")
                words = _transcribe_slice_gemini(
                    wav_path,
                    win.start_seconds,
                    api_key=api_key,
                    model_name=settings.gemini_transcribe_model,
                )
            except Exception as exc:
                if log_callback:
                    log_callback(f"Gemini transcribe fallback to faster-whisper ({safe_error(exc)})")
                words = _transcribe_slice_whisper(wav_path, win.start_seconds)
        else:
            if log_callback:
                log_callback(f"Transcribing slice {idx + 1}/{len(windows)} locally with faster-whisper ({settings.whisper_model_size})...")
            words = _transcribe_slice_whisper(wav_path, win.start_seconds)

        results.append((win, words))

    return results


async def transcribe_subtitle_windows(
    video_path: Path,
    windows: list[SubtitleWindow],
    work_dir: Path,
    ai_mode: AIMode = "gemini",
    transcribe_backend: str = "auto",
    api_key_override: Optional[str] = None,
    log_callback: Optional[Callable[[str], None]] = None,
) -> list[tuple[SubtitleWindow, list[WordTimestamp]]]:
    results = await asyncio.to_thread(
        transcribe_subtitle_windows_sync,
        video_path,
        windows,
        work_dir,
        ai_mode,
        transcribe_backend,
        api_key_override,
        log_callback,
    )
    from .ai_preferences import ai_preferences
    choice = ai_preferences.task_override("transcript")
    if choice:
        from .transcript_preparation import prepare_subtitle_words
        if log_callback:
            log_callback("Preparing subtitles with the explicitly configured transcript model; original word timestamps are preserved.")
        return [(window, await prepare_subtitle_words(choice, words)) for window, words in results]
    return results
