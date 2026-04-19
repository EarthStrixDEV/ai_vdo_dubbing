"""Stage 4 — XTTS v2 Thai speech synthesis with timing (spec §4.4)."""
from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path
from typing import Any

import soundfile as sf

from .errors import DubbingPipelineError, ErrorCode

log = logging.getLogger(__name__)


def synthesize(segments_th_path: Path, tmp_dir: Path, config: dict[str, Any]) -> Path:
    from TTS.api import TTS

    segments = json.loads(segments_th_path.read_text(encoding="utf-8"))
    out_dir = tmp_dir / "dubbed_segments"
    out_dir.mkdir(parents=True, exist_ok=True)

    model_name = config.get(
        "model_name", "tts_models/multilingual/multi-dataset/xtts_v2"
    )
    language = config.get("language", "th")
    speaker_wav = config.get("speaker_wav")
    speed_min = float(config.get("speed_min", 0.6))
    speed_max = float(config.get("speed_max", 1.8))

    try:
        tts = TTS(model_name)
    except Exception as e:
        raise DubbingPipelineError(
            "synthesize", ErrorCode.E007,
            f"XTTS v2 load failure (verify '{language}' supported): {e}",
        ) from e

    for seg in segments:
        sid = int(seg["id"])
        target_duration = float(seg["end"]) - float(seg["start"])
        raw_path = out_dir / f"seg_{sid:04d}_raw.wav"
        final_path = out_dir / f"seg_{sid:04d}.wav"

        kwargs: dict[str, Any] = dict(
            text=seg["text_th"],
            language=language,
            file_path=str(raw_path),
            split_sentences=True,
        )
        if speaker_wav:
            kwargs["speaker_wav"] = speaker_wav
        else:
            kwargs["speaker"] = "Claribel Dervla"

        tts.tts_to_file(**kwargs)

        duration_tts = _wav_duration(raw_path)
        speed_factor = duration_tts / max(target_duration, 0.01)
        clamped = max(speed_min, min(speed_max, speed_factor))

        if abs(clamped - 1.0) < 0.01:
            raw_path.replace(final_path)
        else:
            _apply_atempo(raw_path, final_path, clamped)
            raw_path.unlink(missing_ok=True)

        diff = abs(_wav_duration(final_path) - target_duration)
        if diff > 3.0:
            log.warning(
                "segment %d duration mismatch %.2fs > 3s (E008)", sid, diff
            )

    log.info("synthesize: produced %d segments -> %s", len(segments), out_dir)
    return out_dir


def _apply_atempo(src: Path, dst: Path, factor: float) -> None:
    cmd = [
        "ffmpeg", "-i", str(src),
        "-filter:a", f"atempo={factor:.4f}",
        str(dst), "-y",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise DubbingPipelineError(
            "synthesize", ErrorCode.E008,
            f"atempo failed (rc={proc.returncode}): {proc.stderr[-300:]}",
        )


def _wav_duration(p: Path) -> float:
    with sf.SoundFile(p) as f:
        return len(f) / f.samplerate
