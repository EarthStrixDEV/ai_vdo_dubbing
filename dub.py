#!/usr/bin/env python3
"""AI Video Dubbing Pipeline - CLI orchestrator (spec §5)."""
from __future__ import annotations

import argparse
import logging
import shutil
import sys
from pathlib import Path

import yaml

from modules.assembler import assemble_audio, merge_video
from modules.errors import DubbingPipelineError
from modules.extractor import extract_audio
from modules.synthesizer import synthesize
from modules.transcriber import transcribe
from modules.translator import translate


def main() -> int:
    args = _parse_args()
    _setup_logging(args.verbose)
    log = logging.getLogger("dub")

    config = _load_config(Path(args.config))
    _apply_cli_overrides(config, args)

    tmp_dir = Path(config["pipeline"]["tmp_dir"])
    output_dir = Path(config["pipeline"]["output_dir"])
    input_video = Path(args.input).resolve()
    output_video = Path(args.output) if args.output else (
        output_dir / f"dubbed_{input_video.stem}.mp4"
    )
    tmp_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    exit_code = 0
    try:
        log.info("Stage 1/6 - extract audio")
        audio = extract_audio(input_video, tmp_dir)

        log.info("Stage 2/6 - transcribe (Whisper Large V3)")
        segments = transcribe(audio, tmp_dir, config["whisper"])

        log.info("Stage 3/6 - translate (Typhoon-7B)")
        segments_th = translate(segments, tmp_dir, config["translator"])

        if args.dry_run:
            log.warning("dry-run: stopping before TTS synthesis")
            return 0

        log.info("Stage 4/6 - synthesize (XTTS v2)")
        dubbed_dir = synthesize(segments_th, tmp_dir, config["tts"])

        log.info("Stage 5/6 - assemble audio")
        dubbed_audio = assemble_audio(
            segments_th, dubbed_dir, audio, tmp_dir, config["audio"]
        )

        log.info("Stage 6/6 - merge video")
        merge_video(input_video, dubbed_audio, output_video)

        log.info("Done -> %s", output_video)
    except DubbingPipelineError as e:
        log.error("%s", e)
        exit_code = 1
    finally:
        keep = args.keep_tmp or not config["pipeline"].get("clean_tmp_after", True)
        if exit_code == 0 and not keep:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        elif exit_code != 0:
            log.info("tmp/ preserved at %s for inspection", tmp_dir)
    return exit_code


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="dub", description="AI Video Dubbing Pipeline (Thai)"
    )
    p.add_argument("--input", "-i", required=True, help="Path to input MP4")
    p.add_argument("--output", "-o", default=None, help="Output MP4 path")
    p.add_argument("--source-lang", default="auto", help="Source language code")
    p.add_argument("--speaker-wav", default=None, help="XTTS voice cloning ref WAV")
    p.add_argument("--whisper-device", default="auto", choices=["auto", "cpu", "cuda"])
    p.add_argument("--llm-device", default="auto", choices=["auto", "cpu", "cuda"])
    p.add_argument("--keep-tmp", action="store_true")
    p.add_argument("--original-vol", type=float, default=None)
    p.add_argument("--config", default="config.yaml")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--verbose", "-v", action="store_true")
    return p.parse_args()


def _setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def _load_config(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"config file not found: {path}")
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _apply_cli_overrides(config: dict, args: argparse.Namespace) -> None:
    if args.source_lang != "auto":
        config["whisper"]["language"] = args.source_lang
    if args.whisper_device != "auto":
        config["whisper"]["device"] = args.whisper_device
    if args.llm_device != "auto":
        config["translator"]["device"] = args.llm_device
    if args.speaker_wav:
        config["tts"]["speaker_wav"] = args.speaker_wav
    if args.original_vol is not None:
        config["audio"]["original_vol_db"] = args.original_vol


if __name__ == "__main__":
    sys.exit(main())
