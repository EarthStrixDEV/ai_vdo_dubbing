"""Stage 5 & 6 — Audio assembly and video merge (spec §4.5 + §4.6)."""
from __future__ import annotations

import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .errors import DubbingPipelineError, ErrorCode

log = logging.getLogger(__name__)


def assemble_audio(
    segments_th_path: Path,
    dubbed_dir: Path,
    original_audio: Path,
    tmp_dir: Path,
    config: dict[str, Any],
) -> Path:
    from pydub import AudioSegment

    segments = json.loads(segments_th_path.read_text(encoding="utf-8"))
    original_vol_db = float(config.get("original_vol_db", -18.0))
    dubbed_vol_db = float(config.get("dubbed_vol_db", 0.0))
    sample_rate = int(config.get("output_sample_rate", 44100))
    normalize = bool(config.get("normalize", True))
    normalize_peak_db = float(config.get("normalize_peak_db", -3.0))

    orig = AudioSegment.from_wav(str(original_audio)).set_frame_rate(sample_rate)
    timeline = AudioSegment.silent(duration=len(orig), frame_rate=sample_rate)

    for seg in segments:
        seg_path = dubbed_dir / f"seg_{int(seg['id']):04d}.wav"
        if not seg_path.exists():
            raise DubbingPipelineError(
                "assemble", ErrorCode.E009, f"Missing dubbed segment: {seg_path}"
            )
        clip = AudioSegment.from_wav(str(seg_path)).set_frame_rate(sample_rate)
        clip = clip + dubbed_vol_db
        start_ms = int(float(seg["start"]) * 1000)
        timeline = timeline.overlay(clip, position=start_ms)

    orig_bed = orig + original_vol_db
    mixed = timeline.overlay(orig_bed)

    if normalize:
        current_peak = mixed.max_dBFS
        if current_peak != float("-inf"):
            mixed = mixed + (normalize_peak_db - current_peak)

    out = tmp_dir / "dubbed_audio.wav"
    mixed.export(str(out), format="wav")
    log.info("assemble: wrote mixed audio -> %s", out)
    return out


def merge_video(
    input_video: Path, dubbed_audio: Path, output_video: Path
) -> Path:
    if shutil.which("ffmpeg") is None:
        raise DubbingPipelineError(
            "merge", ErrorCode.E010, "FFmpeg not found on PATH."
        )
    if not dubbed_audio.exists():
        raise DubbingPipelineError(
            "merge", ErrorCode.E010, f"Dubbed audio missing: {dubbed_audio}"
        )

    output_video.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-i", str(input_video), "-i", str(dubbed_audio),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-map", "0:v:0", "-map", "1:a:0",
        "-shortest", str(output_video), "-y",
    ]
    log.info("merge: running ffmpeg -> %s", output_video)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise DubbingPipelineError(
            "merge", ErrorCode.E010,
            f"FFmpeg merge failed (rc={proc.returncode}): {proc.stderr[-500:]}",
        )
    return output_video
