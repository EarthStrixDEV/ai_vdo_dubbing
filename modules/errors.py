"""Typed errors for the dubbing pipeline.

Error codes map 1:1 to spec §7.2. Pipeline is fail-fast: any stage
failure raises DubbingPipelineError and halts. Partial tmp/ artifacts
are preserved for inspection unless `clean_tmp_after` is true.
"""
from __future__ import annotations

from enum import Enum


class ErrorCode(str, Enum):
    E001 = "E001"  # FFmpeg not found
    E002 = "E002"  # Invalid or corrupt video
    E003 = "E003"  # Whisper CUDA OOM
    E004 = "E004"  # No speech detected
    E005 = "E005"  # Typhoon-7B load failure
    E006 = "E006"  # Empty translation output
    E007 = "E007"  # XTTS language not supported
    E008 = "E008"  # Segment duration mismatch (warn only)
    E009 = "E009"  # Audio length mismatch
    E010 = "E010"  # FFmpeg merge failure


class DubbingPipelineError(Exception):
    def __init__(self, stage: str, code: ErrorCode, message: str) -> None:
        self.stage = stage
        self.code = code
        self.message = message
        super().__init__(f"[{code.value}] {stage}: {message}")
