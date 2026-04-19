"""Stage 1 — Audio extraction via FFmpeg (spec §4.1)."""
from __future__ import annotations

import logging
import shutil
import subprocess
from pathlib import Path

from .errors import DubbingPipelineError, ErrorCode

log = logging.getLogger(__name__)


def extract_audio(video: Path, tmp_dir: Path) -> Path:
    if shutil.which("ffmpeg") is None:
        raise DubbingPipelineError(
            "extract", ErrorCode.E001, "FFmpeg not found on PATH. Run install.py."
        )
    if not video.exists():
        raise DubbingPipelineError(
            "extract", ErrorCode.E002, f"Input video not found: {video}"
        )

    tmp_dir.mkdir(parents=True, exist_ok=True)
    out = tmp_dir / "audio_raw.wav"
    cmd = [
        "ffmpeg", "-i", str(video),
        "-ar", "16000", "-ac", "1", "-sample_fmt", "s16",
        "-vn", str(out), "-y",
    ]
    log.info("extract: running ffmpeg -> %s", out)
    log.debug("extract: cmd=%s", cmd)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise DubbingPipelineError(
            "extract", ErrorCode.E002,
            f"FFmpeg failed (rc={proc.returncode}): {proc.stderr[-500:]}",
        )
    return out
