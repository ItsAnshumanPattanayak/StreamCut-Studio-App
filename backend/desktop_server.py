"""PyInstaller entrypoint for StreamCut Studio desktop backend & yt-dlp subprocess."""
from __future__ import annotations

import multiprocessing
import os
import sys
from pathlib import Path


def _configure_stdio_and_logs() -> None:
    """Ensure stdout/stderr are valid streams in --noconsole PyInstaller GUI builds."""
    data_dir = Path(
        os.environ.get("STREAMCUT_DATA_DIR")
        or (Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "StreamCut Studio" / "data")
    )
    log_dir = data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / "backend.log"

    # Rotate simple log if it exceeds 5 MB
    try:
        if log_path.is_file() and log_path.stat().st_size > 5 * 1024 * 1024:
            backup = log_dir / "backend.log.old"
            if backup.exists():
                backup.unlink(missing_ok=True)
            log_path.replace(backup)
    except OSError:
        pass

    if sys.stdout is None or sys.stderr is None:
        log_file = open(log_path, "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = log_file
        if sys.stderr is None:
            sys.stderr = log_file


def main() -> int:
    multiprocessing.freeze_support()

    # Subprocess dispatch for yt-dlp inside frozen executable (keeps process isolation & cancellation)
    if len(sys.argv) >= 2 and sys.argv[1] == "--yt-dlp":
        import yt_dlp
        try:
            yt_dlp.main(sys.argv[2:])
            return 0
        except SystemExit as exc:
            return int(exc.code) if isinstance(exc.code, int) else 0

    _configure_stdio_and_logs()

    import uvicorn
    from app.config import settings
    from app.main import app

    uvicorn.run(
        app,
        host=settings.host,
        port=settings.port,
        log_level="info",
        use_colors=False,
        access_log=False,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
