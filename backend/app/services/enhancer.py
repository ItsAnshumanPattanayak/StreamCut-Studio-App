from __future__ import annotations

import asyncio
import io
import platform
import shutil
import subprocess
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import httpx

from ..config import BUNDLED_BIN_DIR, ROOT_DIR, WRITABLE_BIN_DIR
from ..models import EnhancerHealth, EnhancerTier, OutputQualityPreset
from .processes import windows_subprocess_kwargs


BIN_DIR = WRITABLE_BIN_DIR
SHADERS_DIR = BIN_DIR / "shaders"
BUNDLED_SHADERS_DIR = BUNDLED_BIN_DIR / "shaders"
BUNDLED_SHADER_PATH = BUNDLED_SHADERS_DIR / "streamcut_enhance.glsl"
FSRCNNX_SHADER_PATH = SHADERS_DIR / "FSRCNNX_x2_8-0-4-1.glsl"

_VULKAN_LIBPLACEBO_CACHE: Optional[bool] = None

# Official release asset URLs for one-click optional binary installer
FSRCNNX_URL = "https://raw.githubusercontent.com/igv/FSRCNN-TensorFlow/master/models/FSRCNNX_x2_8-0-4-1.glsl"
REALESRGAN_URLS = {
    "Windows": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip",
    "Linux": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-ubuntu.zip",
    "Darwin": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-macos.zip",
}
RIFE_URLS = {
    "Windows": "https://github.com/nihui/rife-ncnn-vulkan/releases/download/20221029/rife-ncnn-vulkan-20221029-windows.zip",
    "Linux": "https://github.com/nihui/rife-ncnn-vulkan/releases/download/20221029/rife-ncnn-vulkan-20221029-ubuntu.zip",
    "Darwin": "https://github.com/nihui/rife-ncnn-vulkan/releases/download/20221029/rife-ncnn-vulkan-20221029-macos.zip",
}


@dataclass(frozen=True)
class QualityPresetSpec:
    id: OutputQualityPreset
    label: str
    width: int
    height: int
    fps: int
    bitrate: str
    maxrate: str
    bufsize: str


QUALITY_PRESETS: dict[OutputQualityPreset, QualityPresetSpec] = {
    "1080p": QualityPresetSpec("1080p", "1080p (30fps)", 1920, 1080, 30, "10M", "12M", "20M"),
    "1080p60": QualityPresetSpec("1080p60", "1080p60", 1920, 1080, 60, "15M", "18M", "30M"),
    "1440p": QualityPresetSpec("1440p", "1440p (30fps)", 2560, 1440, 30, "20M", "24M", "40M"),
    "1440p60": QualityPresetSpec("1440p60", "1440p60", 2560, 1440, 60, "28M", "34M", "56M"),
    "4k": QualityPresetSpec("4k", "4K (2160p30)", 3840, 2160, 30, "40M", "48M", "80M"),
    "4k60": QualityPresetSpec("4k60", "4K60 (2160p60)", 3840, 2160, 60, "50M", "60M", "100M"),
}


def get_preset_spec(preset_id: OutputQualityPreset) -> QualityPresetSpec:
    return QUALITY_PRESETS.get(preset_id, QUALITY_PRESETS["1080p"])


def detect_vulkan_libplacebo(force_refresh: bool = False) -> bool:
    """Verify host FFmpeg supports Vulkan hardware upload + libplacebo GPU shader scaling."""
    global _VULKAN_LIBPLACEBO_CACHE
    if _VULKAN_LIBPLACEBO_CACHE is not None and not force_refresh:
        return _VULKAN_LIBPLACEBO_CACHE

    ok = False
    try:
        flt = subprocess.run(
            ["ffmpeg", "-hide_banner", "-filters"],
            capture_output=True,
            text=True,
            timeout=10,
            **windows_subprocess_kwargs(),
        )
        if flt.returncode == 0 and "libplacebo" in flt.stdout:
            probe = subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-hide_banner",
                    "-init_hw_device",
                    "vulkan",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=black:s=256x256:d=0.1",
                    "-vf",
                    "hwupload,libplacebo=w=512:h=288,hwdownload,format=yuv420p",
                    "-f",
                    "null",
                    "-",
                ],
                capture_output=True,
                text=True,
                timeout=15,
                **windows_subprocess_kwargs(),
            )
            ok = probe.returncode == 0
    except Exception:
        ok = False

    _VULKAN_LIBPLACEBO_CACHE = ok
    return ok


def find_enhancer_binary(binary_name: str) -> Optional[Path]:
    """Locate binary in writable data/bin, bundled bin, or system PATH."""
    BIN_DIR.mkdir(parents=True, exist_ok=True)
    suffix = ".exe" if platform.system() == "Windows" else ""
    for base in (BIN_DIR, BUNDLED_BIN_DIR):
        if not base.exists():
            continue
        for c in (base / f"{binary_name}{suffix}", base / binary_name / f"{binary_name}{suffix}"):
            if c.is_file():
                return c
        for p in base.rglob(f"{binary_name}{suffix}"):
            if p.is_file():
                return p
    found = shutil.which(binary_name)
    return Path(found) if found else None


def get_active_shader_path() -> Optional[Path]:
    if FSRCNNX_SHADER_PATH.is_file():
        return FSRCNNX_SHADER_PATH
    if (SHADERS_DIR / "streamcut_enhance.glsl").is_file():
        return SHADERS_DIR / "streamcut_enhance.glsl"
    if BUNDLED_SHADER_PATH.is_file():
        return BUNDLED_SHADER_PATH
    return None


def get_enhancer_health(encoder_name: str) -> EnhancerHealth:
    BIN_DIR.mkdir(parents=True, exist_ok=True)
    return EnhancerHealth(
        nvenc=(encoder_name == "h264_nvenc"),
        encoder_name=encoder_name,
        vulkan_libplacebo=detect_vulkan_libplacebo(),
        fsrcnnx_shader=(get_active_shader_path() is not None),
        realesrgan_ncnn_vulkan=(find_enhancer_binary("realesrgan-ncnn-vulkan") is not None),
        rife_ncnn_vulkan=(find_enhancer_binary("rife-ncnn-vulkan") is not None),
        bin_dir=str(BIN_DIR),
    )


def resolve_effective_tier(
    requested_tier: EnhancerTier,
    log_callback: Optional[Callable[[str], None]] = None,
) -> EnhancerTier:
    """Resolve requested enhancer tier with graceful fallbacks when GPU/AI binaries are missing."""
    if requested_tier == "deep_ai":
        if find_enhancer_binary("realesrgan-ncnn-vulkan") is not None:
            return "deep_ai"
        if log_callback:
            log_callback("realesrgan-ncnn-vulkan not found in backend/bin; falling back to neural_shader/fast_studio.")
        requested_tier = "neural_shader"

    if requested_tier == "neural_shader":
        if detect_vulkan_libplacebo():
            return "neural_shader"
        if log_callback:
            log_callback("Vulkan/libplacebo unavailable on host FFmpeg; falling back to fast_studio.")
        return "fast_studio"

    return "fast_studio"


def build_enhancement_filter(
    preset: QualityPresetSpec,
    tier: EnhancerTier,
    use_relative_shader_path: bool = False,
) -> tuple[str, list[str]]:
    """Build FFmpeg video filter chain and extra global flags for fast_studio or neural_shader.

    Always applied BEFORE burning .ass subtitles so subtitle text renders natively at target resolution.
    """
    global_flags: list[str] = []

    if tier == "neural_shader" and detect_vulkan_libplacebo():
        global_flags = ["-init_hw_device", "vulkan"]
        shader = get_active_shader_path()
        placebo_args = [
            f"w={preset.width}",
            f"h={preset.height}",
            "upscaler=ewa_lanczos",
            "downscaler=mitchell",
            "antiringing=0.8",
        ]
        if shader is not None:
            if use_relative_shader_path:
                # Keep relative path or escaped absolute path
                s_str = str(shader).replace("\\", "/").replace(":", "\\:")
            else:
                s_str = str(shader).replace("\\", "/").replace(":", "\\:")
            placebo_args.append(f"custom_shader_path='{s_str}'")
        filter_str = (
            f"fps={preset.fps},"
            f"hwupload,"
            f"libplacebo={':'.join(placebo_args)},"
            f"hwdownload,"
            f"format=yuv420p,"
            f"setsar=1"
        )
        return filter_str, global_flags

    # fast_studio: spline for 4K, lanczos for 1440p/1080p + subtle luma-only sharpen (chroma=0.0)
    scale_algo = "spline" if preset.width >= 3840 else "lanczos"
    filter_str = (
        f"fps={preset.fps},"
        f"scale={preset.width}:{preset.height}:flags={scale_algo},"
        f"unsharp=5:5:0.6:5:5:0.0,"
        f"format=yuv420p,"
        f"setsar=1"
    )
    return filter_str, global_flags


def run_deep_ai_piped_upscale_sync(
    input_video: Path,
    output_video: Path,
    preset: QualityPresetSpec,
    source_fps: float,
    model_name: str = "realesr-animevideov3",
    enable_rife: bool = True,
    encoder: str = "libx264",
    progress_callback: Optional[Callable[[float, str], None]] = None,
) -> Path:
    """Stream video through realesrgan-ncnn-vulkan (and optional rife-ncnn-vulkan) in micro-batches
    piped directly as raw RGB24 frames into FFmpeg stdin to prevent SSD PNG bloat.
    """
    realesrgan_bin = find_enhancer_binary("realesrgan-ncnn-vulkan")
    if realesrgan_bin is None:
        raise FileNotFoundError("realesrgan-ncnn-vulkan binary not found in backend/bin")

    rife_bin = find_enhancer_binary("rife-ncnn-vulkan") if (enable_rife and source_fps < 50.0 and preset.fps == 60) else None
    scale_factor = 2 if preset.height <= 2160 else 4
    model_dir = realesrgan_bin.parent / "models"

    # Micro-batch size (24 frames = <1s) keeps disk usage tiny instead of dumping thousands of PNGs
    batch_size = 24

    with tempfile.TemporaryDirectory(prefix="sc_deepai_") as tmp:
        tmp_dir = Path(tmp)
        in_batch_dir = tmp_dir / "in"
        out_batch_dir = tmp_dir / "out"
        rife_dir = tmp_dir / "rife"
        in_batch_dir.mkdir(parents=True, exist_ok=True)
        out_batch_dir.mkdir(parents=True, exist_ok=True)
        rife_dir.mkdir(parents=True, exist_ok=True)

        # Probe source dimensions
        probe_cmd = [
            "ffprobe", "-v", "quiet", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,nb_frames,duration",
            "-of", "json", str(input_video),
        ]
        import json
        p_out = json.loads(subprocess.check_output(probe_cmd, text=True, **windows_subprocess_kwargs()))
        st = p_out["streams"][0]
        src_w, src_h = int(st["width"]), int(st["height"])
        up_w, up_h = src_w * scale_factor, src_h * scale_factor
        target_fps = 60 if rife_bin else int(round(source_fps))

        # Start FFmpeg rawvideo stdin receiver -> scale cleanly to exact preset dimensions (audio copied)
        ffmpeg_in_cmd = [
            "ffmpeg", "-y",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{up_w}x{up_h}",
            "-r", str(target_fps),
            "-i", "pipe:0",
            "-i", str(input_video),
            "-map", "0:v:0",
            "-map", "1:a?",
            "-vf", f"scale={preset.width}:{preset.height}:flags=lanczos,fps={preset.fps},format=yuv420p,setsar=1",
            "-c:v", encoder,
            "-b:v", preset.bitrate,
            "-c:a", "copy",
            str(output_video),
        ]
        enc_proc = subprocess.Popen(ffmpeg_in_cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE, **windows_subprocess_kwargs())

        # Decode input video stream frame-by-frame as raw RGB24 bytes from FFmpeg stdout
        dec_cmd = [
            "ffmpeg", "-v", "quiet",
            "-i", str(input_video),
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "pipe:1",
        ]
        dec_proc = subprocess.Popen(dec_cmd, stdout=subprocess.PIPE, **windows_subprocess_kwargs())

        frame_bytes = src_w * src_h * 3
        up_frame_bytes = up_w * up_h * 3
        batch_idx = 0

        def _flush_batch(raw_frames: list[bytes]) -> None:
            nonlocal batch_idx
            if not raw_frames:
                return
            for p in in_batch_dir.glob("*"):
                p.unlink(missing_ok=True)
            for p in out_batch_dir.glob("*"):
                p.unlink(missing_ok=True)

            # Write tiny PPM raw frames (uncompressed, instant I/O) for ncnn binary, then wipe right away
            for i, fb in enumerate(raw_frames):
                ppm_path = in_batch_dir / f"{i:06d}.png"
                # Convert single raw frame via lightweight PPM header -> png or direct PPM
                # realesrgan-ncnn-vulkan supports .png/.jpg/.webp; write PPM and convert or pipe via ffmpeg
                ppm_raw = f"P6\n{src_w} {src_h}\n255\n".encode("ascii") + fb
                (in_batch_dir / f"{i:06d}.ppm").write_bytes(ppm_raw)

            # Convert PPM micro-batch -> PNGs for ncnn, run realesrgan, pipe raw RGB24 back to enc_proc
            # Wait: convert in-place using ffmpeg pattern for tiny batch
            for ppm_f in sorted(in_batch_dir.glob("*.ppm")):
                png_f = ppm_f.with_suffix(".png")
                subprocess.run(
                    ["ffmpeg", "-y", "-v", "quiet", "-i", str(ppm_f), str(png_f)],
                    check=True,
                    **windows_subprocess_kwargs(),
                )
                ppm_f.unlink(missing_ok=True)

            esr_cmd = [
                str(realesrgan_bin),
                "-i", str(in_batch_dir),
                "-o", str(out_batch_dir),
                "-n", model_name,
                "-s", str(scale_factor),
                "-f", "png",
            ]
            if model_dir.exists():
                esr_cmd.extend(["-m", str(model_dir)])
            subprocess.run(esr_cmd, check=True, capture_output=True, **windows_subprocess_kwargs())

            frame_dir = out_batch_dir
            if rife_bin is not None:
                for p in rife_dir.glob("*"):
                    p.unlink(missing_ok=True)
                subprocess.run(
                    [str(rife_bin), "-i", str(out_batch_dir), "-o", str(rife_dir)],
                    check=True,
                    capture_output=True,
                    **windows_subprocess_kwargs(),
                )
                frame_dir = rife_dir

            # Pipe upscaled frames as rawvideo RGB24 directly into enc_proc.stdin
            assert enc_proc.stdin is not None
            pipe_dec = subprocess.run(
                [
                    "ffmpeg", "-v", "quiet",
                    "-framerate", str(target_fps),
                    "-i", str(frame_dir / "%06d.png"),
                    "-f", "rawvideo",
                    "-pix_fmt", "rgb24",
                    "pipe:1",
                ],
                capture_output=True,
                check=True,
                **windows_subprocess_kwargs(),
            )
            enc_proc.stdin.write(pipe_dec.stdout)
            batch_idx += 1
            if progress_callback:
                progress_callback(min(95.0, batch_idx * 5.0), f"Deep AI processed batch {batch_idx}")

        try:
            assert dec_proc.stdout is not None
            batch: list[bytes] = []
            while True:
                buf = dec_proc.stdout.read(frame_bytes)
                if not buf or len(buf) < frame_bytes:
                    break
                batch.append(buf)
                if len(batch) >= batch_size:
                    _flush_batch(batch)
                    batch.clear()
            if batch:
                _flush_batch(batch)
        finally:
            if enc_proc.stdin:
                enc_proc.stdin.close()
            dec_proc.wait()
            ret = enc_proc.wait()
            if ret != 0:
                err = enc_proc.stderr.read().decode("utf-8", errors="replace") if enc_proc.stderr else ""
                raise RuntimeError(f"Deep AI raw-frame FFmpeg pipe failed (exit {ret}): {err[-500:]}")

    return output_video


async def download_enhancer_binaries(targets: list[str]) -> dict:
    """Download optional FSRCNNX shader, realesrgan-ncnn-vulkan, and/or rife-ncnn-vulkan into backend/bin."""
    BIN_DIR.mkdir(parents=True, exist_ok=True)
    SHADERS_DIR.mkdir(parents=True, exist_ok=True)
    sys_name = platform.system()
    results: dict[str, str] = {}

    async with httpx.AsyncClient(follow_redirects=True, timeout=180.0) as client:
        if "shader" in targets or "fsrcnnx" in targets:
            try:
                r = await client.get(FSRCNNX_URL)
                r.raise_for_status()
                FSRCNNX_SHADER_PATH.write_bytes(r.content)
                results["fsrcnnx_shader"] = "downloaded"
            except Exception as exc:
                results["fsrcnnx_shader"] = f"error: {exc}"

        if "realesrgan" in targets:
            url = REALESRGAN_URLS.get(sys_name)
            if not url:
                results["realesrgan"] = f"unsupported OS: {sys_name}"
            else:
                try:
                    r = await client.get(url)
                    r.raise_for_status()
                    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
                        zf.extractall(BIN_DIR / "realesrgan-ncnn-vulkan")
                    results["realesrgan"] = "downloaded"
                except Exception as exc:
                    results["realesrgan"] = f"error: {exc}"

        if "rife" in targets:
            url = RIFE_URLS.get(sys_name)
            if not url:
                results["rife"] = f"unsupported OS: {sys_name}"
            else:
                try:
                    r = await client.get(url)
                    r.raise_for_status()
                    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
                        zf.extractall(BIN_DIR / "rife-ncnn-vulkan")
                    results["rife"] = "downloaded"
                except Exception as exc:
                    results["rife"] = f"error: {exc}"

    return results
