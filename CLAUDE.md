# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Current State

**Scaffolded, not yet validated end-to-end.** Full layout per spec §2.2 exists:
`dub.py`, `install.py`, `config.yaml`, `requirements.txt`, `modules/{errors,extractor,transcriber,translator,synthesizer,assembler}.py`.
No integration / smoke run has been executed yet — models are not downloaded, and there is no sample video in `tests/`. First runtime validation will happen when `install.py` executes its smoke test step.

The spec (`AI_Video_Dubbing_Pipeline_Spec.md`) remains the source of truth. If implementing or changing a stage, re-read the matching section — it contains exact FFmpeg flags, model IDs, prompt templates, and filtering thresholds that are easy to get wrong from memory.

## What This Project Is

An AI-powered video dubbing pipeline that takes an MP4 video in any source language and produces a Thai-dubbed MP4, preserving the original video stream bit-for-bit. Target stack: Python 3.10+, FFmpeg, Whisper Large V3, Typhoon-7B, XTTS v2. Target language is Thai only for v1.0 (spec §1.2).

## Architecture — Pipeline Stages

The pipeline is **strictly sequential** (spec §2.1). Each stage's output is the next stage's input. Any stage failure halts the whole pipeline with a `DubbingPipelineError`. Understanding this linear contract is critical — do not parallelize stages or skip artifact files.

| # | Module | In → Out |
|---|--------|----------|
| 1 | `modules/extractor.py` | `video.mp4` → `tmp/audio_raw.wav` (16kHz mono s16 PCM) via FFmpeg |
| 2 | `modules/transcriber.py` | `audio_raw.wav` → `segments.json` via Whisper Large V3 |
| 3 | `modules/translator.py` | `segments.json` → `segments_th.json` via Typhoon-7B (4-bit nf4) |
| 4 | `modules/synthesizer.py` | `segments_th.json` → `tmp/dubbed_segments/seg_{id:04d}.wav` via XTTS v2 |
| 5 | `modules/assembler.py` (assembly) | segment WAVs → `tmp/dubbed_audio.wav` |
| 6 | `modules/assembler.py` (merge) | `video.mp4` + `dubbed_audio.wav` → `output/*.mp4` |

`dub.py` is the CLI orchestrator that wires these together; `install.py` handles dependency bootstrap.

### Non-obvious contracts between stages

- **Whisper segment filtering (§4.2)** happens in transcriber before emitting `segments.json`: drop `avg_logprob < -1.0`, merge segments shorter than 0.3s, cap at 15s. Downstream stages assume these invariants.
- **Typhoon prompt template (§4.3)** is prescriptive — deviations produce English leakage or explanatory text that the spec explicitly requires post-processing to strip. If output is empty → keep original text, flag as untranslatable (do not fail the pipeline).
- **XTTS timing algorithm (§4.4)** is the trickiest stage: generate → measure `duration_tts` → compute `speed_factor = duration_tts / target_duration` → clamp to `[0.6, 1.8]` → re-synthesize OR apply FFmpeg `atempo`. If clamped out of range, pad silence or truncate; do not stretch beyond the clamp.
- **Video merge (§4.6)** must use `-c:v copy` (never re-encode video). Only audio is re-encoded to AAC 192k. Use `-map 0:v:0 -map 1:a:0 -shortest`.
- **Audio mixing (§4.5)** retains the original audio at `-18 dB` by default (not fully muted) for ambient/music bed, then peak-normalizes the mix to `-3 dBFS`.

## Commands

> Commands below are **planned per spec** — they will not work until the code is implemented.

### Install
```bash
python install.py
```
Detects OS + NVIDIA GPU, installs FFmpeg via apt/brew/winget (or static binary), runs `pip install -r requirements.txt`, snapshot-downloads Whisper + Typhoon + XTTS weights, then runs a smoke test (spec §6.1). Requires >20 GB free disk.

### Run the pipeline
```bash
# Basic
python dub.py -i myvideo.mp4

# With voice cloning + custom output
python dub.py -i myvideo.mp4 -o thai_dubbed.mp4 --speaker-wav ref_voice.wav

# Force CPU (no GPU available — very slow)
python dub.py -i myvideo.mp4 --whisper-device cpu --llm-device cpu

# Debug: keep tmp/ artifacts + verbose logs
python dub.py -i myvideo.mp4 --keep-tmp --verbose

# Dry run (skip TTS synthesis — useful for iterating on translation)
python dub.py -i myvideo.mp4 --dry-run
```

Full CLI flag table is in spec §5.2. Config defaults live in `config.yaml` (spec §8) and can be overridden with `--config path/to/override.yaml`.

### Tests
No test framework is defined in the spec. The built-in validation is the `install.py` smoke test (spec §6.1, step 9) — short sample audio through the full pipeline.

## Hardware Expectations

GPU tiers (spec §3.2):
- Minimum: RTX 3060 / T4, 8 GB VRAM → ~0.3x realtime
- Recommended: RTX 3090 / A10, 16–24 GB → ~1x realtime
- CPU-only fallback works but is ~0.05x realtime (10-min video takes ~60 min)

A 10-minute clip on RTX 3090 runs in ~6 min, with **TTS synthesis being the dominant stage** (~180s, spec §9). Optimize there first when profiling.

## Error Handling Conventions

Fail-fast with typed errors (spec §7). Each stage raises `DubbingPipelineError(stage, code, message)` with codes `E001`–`E010` mapped to specific causes (FFmpeg missing, CUDA OOM, empty translation, XTTS language unsupported, etc.). Partial outputs in `tmp/` are preserved for inspection unless `--keep-tmp=False`. Low-confidence segments and timing mismatches >3s log `WARNING` but do not halt.

## Out of Scope for v1.0 (do not add without discussion)

Per spec §1.2: lip-sync / facial re-animation, real-time streaming, GUI/web interface, non-Thai target languages. These are tracked in the roadmap (§10) for v1.1–v3.0.

## Project Team

Roster + responsibilities scoped to this project live in `agents/TEAM.md`.
Quick routing: MinJu (spec/ML) · Neen (Python impl) · Mint (install/QA) · Prae (scope/approval).
