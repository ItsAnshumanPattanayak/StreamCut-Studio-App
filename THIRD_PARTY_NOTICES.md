# Third-Party Notices & Licenses

StreamCut Studio Windows Desktop Edition bundles and integrates the following third-party open-source software and components.

## Bundled Components (Included in Windows Installer & Portable Edition)

### 1. FFmpeg & ffprobe (Gyan.dev Full Build)
- **Version**: 9.0.2-full_build (or latest CI build on release)
- **Website**: https://ffmpeg.org/ | Windows builds: https://www.gyan.dev/ffmpeg/builds/
- **License**: GNU General Public License v3.0 (GPL-3.0)
- **Notice**: FFmpeg and ffprobe are bundled unmodified in `resources/bin/` for video decoding, encoding (`libx264` / `h264_nvenc`), filtering, and ASS subtitle rendering. Full GPL-3.0 license text is included alongside the application in `resources/licenses/FFmpeg-LICENSE.txt` and `resources/licenses/FFmpeg-README.txt`. Source code corresponding to the FFmpeg build is available from https://ffmpeg.org/download.html and https://github.com/GyanD/codexffmpeg.

### 2. Node.js Runtime (`node.exe`)
- **Website**: https://nodejs.org/
- **License**: MIT License (`resources/licenses/Node-LICENSE.txt`)
- **Notice**: Bundled solely as the JavaScript runtime required by `yt-dlp` (`yt-dlp-ejs`) for YouTube extraction.

### 3. yt-dlp & yt-dlp-ejs
- **Website**: https://github.com/yt-dlp/yt-dlp
- **License**: The Unlicense

### 4. Electron
- **Website**: https://www.electronjs.org/
- **License**: MIT License

### 5. Python Runtime & Backend Libraries
- **Python**: Python Software Foundation License (`PSF-2.0`)
- **FastAPI / Starlette / Uvicorn / Pydantic / HTTPX / Pillow**: MIT / BSD / HPND Licenses
- **faster-whisper & CTranslate2**: MIT License
- **google-genai**: Apache License 2.0

### 6. Bundled GLSL Shader
- **`streamcut_enhance.glsl`**: StreamCut Studio adaptive luma sharpen shader (MIT License).

---

## Optional External Components (Downloaded On-Demand by User)

The following components are **not bundled** inside the base installer to minimize download size and respect separate upstream distributions. They can be downloaded on-demand from the **Enhancer Health Check** panel inside the app (saved into the user's writable data directory under `bin/`):

1. **Real-ESRGAN NCNN Vulkan** (`realesrgan-ncnn-vulkan`) — MIT License — https://github.com/xinntao/Real-ESRGAN
2. **RIFE NCNN Vulkan** (`rife-ncnn-vulkan`) — MIT License — https://github.com/nihui/rife-ncnn-vulkan
3. **FSRCNNX GLSL Shader** (`FSRCNNX_x2_8-0-4-1.glsl`) — MIT License — https://github.com/igv/FSRCNN-TensorFlow
4. **Local AI (Ollama)** — MIT License — https://ollama.com/ (installed separately by the user if using offline AI planning)
5. **Whisper Model Weights** — Downloaded from Hugging Face on first local speech-recognition run when faster-whisper is used.
