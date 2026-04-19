"""Stage 2 — Whisper Large V3 transcription (spec §4.2)."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from .errors import DubbingPipelineError, ErrorCode

log = logging.getLogger(__name__)


def transcribe(audio: Path, tmp_dir: Path, config: dict[str, Any]) -> Path:
    import torch
    import whisper

    device = _select_device(config.get("device", "auto"))
    log.info("transcribe: loading whisper large-v3 on device=%s", device)

    try:
        model = whisper.load_model("large-v3", device=device)
    except torch.cuda.OutOfMemoryError as e:
        raise DubbingPipelineError(
            "transcribe", ErrorCode.E003, f"Whisper CUDA OOM: {e}"
        ) from e

    language = config.get("language", "auto")
    if language == "auto":
        language = None

    result = model.transcribe(
        str(audio),
        language=language,
        beam_size=config.get("beam_size", 5),
        word_timestamps=config.get("word_timestamps", True),
        condition_on_previous_text=False,
    )

    raw_segments = result.get("segments") or []
    if not raw_segments:
        raise DubbingPipelineError(
            "transcribe", ErrorCode.E004,
            "No speech detected in audio. Check input levels.",
        )

    segments = _filter_and_merge(
        raw_segments,
        min_dur=config.get("min_segment_duration", 0.3),
        max_dur=config.get("max_segment_duration", 15.0),
        conf_thresh=config.get("confidence_threshold", -1.0),
    )

    out = tmp_dir / "segments.json"
    out.write_text(json.dumps(segments, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("transcribe: wrote %d segments -> %s", len(segments), out)
    return out


def _select_device(pref: str) -> str:
    import torch
    if pref == "cuda":
        return "cuda"
    if pref == "cpu":
        return "cpu"
    return "cuda" if torch.cuda.is_available() else "cpu"


def _filter_and_merge(
    raw: list[dict], min_dur: float, max_dur: float, conf_thresh: float
) -> list[dict]:
    kept = [s for s in raw if s.get("avg_logprob", 0.0) >= conf_thresh]

    merged: list[dict] = []
    for s in kept:
        dur = s["end"] - s["start"]
        if merged and dur < min_dur:
            prev = merged[-1]
            prev["end"] = s["end"]
            prev["text"] = f"{prev['text']} {s['text']}".strip()
        else:
            merged.append(dict(s))

    capped: list[dict] = []
    for i, s in enumerate(merged):
        if s["end"] - s["start"] > max_dur:
            log.warning("segment %d exceeds max_dur=%.1fs; capping", i, max_dur)
            s = {**s, "end": s["start"] + max_dur}
        capped.append({
            "id": i,
            "start": round(float(s["start"]), 3),
            "end": round(float(s["end"]), 3),
            "text": s["text"].strip(),
            "avg_logprob": float(s.get("avg_logprob", 0.0)),
        })
    return capped
