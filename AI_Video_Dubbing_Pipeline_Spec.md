# AI Video Dubbing Pipeline
## Technical Specification Document

**Version:** 1.0.0 | **Status:** Draft | **Updated:** April 2025  
**Author:** Min-Ju / Engineering Team  
**Target Language:** Thai (th-TH)  
**Stack:** Python 3.10+, FFmpeg, Whisper Large V3, Typhoon-7B, XTTS v2

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [System Architecture](#2-system-architecture)
3. [Tools & Dependencies](#3-tools--dependencies)
4. [Module Specifications](#4-module-specifications)
5. [CLI Interface](#5-cli-interface)
6. [Auto Installation](#6-auto-installation-installpy)
7. [Error Handling & Logging](#7-error-handling--logging)
8. [Configuration File](#8-configuration-file-configyaml)
9. [Performance Benchmarks](#9-performance-benchmarks)
10. [Future Roadmap](#10-future-roadmap)
11. [References](#11-references)

---

## 1. Project Overview

This document defines the full technical specification for an AI-powered video dubbing pipeline that automatically converts any video with spoken language into a Thai-dubbed version. The system uses four core open-source/open-weight tools orchestrated by a Python script, requiring zero manual audio editing.

### 1.1 Objective

- Accept any MP4 video file as input
- Automatically transcribe the original speech (Whisper Large V3)
- Translate the transcript to Thai (Typhoon-7B via local inference)
- Synthesize Thai speech with timing awareness (XTTS v2)
- Merge the new audio back into the original video (FFmpeg)
- Preserve original video resolution, frame rate, and quality

### 1.2 Scope

**In Scope:**
- Single-speaker and multi-speaker detection (via timestamps)
- Segment-level audio generation and gap padding
- Voice cloning from a reference speaker sample (optional)
- Automatic dependency installation script
- CLI interface with progress logging

**Out of Scope (v1.0):**
- Lip-sync video warping / facial re-animation
- Real-time streaming dubbing
- GUI or web interface
- Non-Thai target languages (planned for v2.0)

---

## 2. System Architecture

### 2.1 High-Level Flow

The pipeline is linear (sequential stages). Each stage outputs an artifact consumed by the next. Failure at any stage raises an exception and halts with a descriptive error message.

| Stage | Tool | Input | Output |
|-------|------|-------|--------|
| 1 — Extract Audio | FFmpeg | `video.mp4` | `audio.wav` (16kHz mono) |
| 2 — Transcribe | Whisper Large V3 | `audio.wav` | `segments.json` (text + timestamps) |
| 3 — Translate | Typhoon-7B | `segments.json` (EN) | `segments_th.json` (TH) |
| 4 — TTS Synthesis | XTTS v2 | `segments_th.json` | `dubbed_segments/*.wav` |
| 5 — Audio Assembly | FFmpeg + pydub | `dubbed_segments/*.wav` | `dubbed_audio.wav` |
| 6 — Merge Back | FFmpeg | `video.mp4` + `dubbed_audio.wav` | `output_dubbed.mp4` |

### 2.2 Directory Structure

```
project/
├── dub.py                  # Main orchestrator script
├── install.py              # Auto dependency installer
├── requirements.txt        # Python packages
├── config.yaml             # Pipeline configuration
├── modules/
│   ├── extractor.py        # FFmpeg audio extraction
│   ├── transcriber.py      # Whisper inference
│   ├── translator.py       # Typhoon-7B inference
│   ├── synthesizer.py      # XTTS v2 TTS
│   └── assembler.py        # Audio + video merge
├── models/                 # Downloaded model weights (auto)
├── tmp/                    # Intermediate artifacts (auto-cleaned)
└── output/                 # Final dubbed videos
```

---

## 3. Tools & Dependencies

### 3.1 Tool Versions & Sources

| Tool | Version / Model ID | Source | License |
|------|--------------------|--------|---------|
| Python | 3.10 or 3.11 | python.org | PSF |
| FFmpeg | 6.x (static build) | ffmpeg.org / auto-install | LGPL 2.1+ |
| Whisper Large V3 | `openai/whisper-large-v3` | Hugging Face | MIT |
| Typhoon-7B | `typhoon-ai/typhoon-7b` | Hugging Face | Apache 2.0 |
| XTTS v2 | `coqui/XTTS-v2` | Hugging Face / TTS lib | Coqui Public |
| pydub | 0.25.x | PyPI | MIT |
| transformers | 4.40+ | PyPI (HuggingFace) | Apache 2.0 |
| torch | 2.2+ (CUDA 12.1) | PyPI / pytorch.org | BSD |
| torchaudio | 2.2+ | PyPI | BSD |
| soundfile | latest | PyPI | BSD |
| TTS (Coqui) | 0.22+ | PyPI | Coqui Public |

### 3.2 Hardware Requirements

| Tier | GPU | VRAM | Expected Speed |
|------|-----|------|----------------|
| Minimum | NVIDIA RTX 3060 / T4 | 8 GB | ~0.3x realtime (slow) |
| Recommended | NVIDIA RTX 3090 / A10 | 16–24 GB | ~1x realtime |
| Optimal | NVIDIA A100 / H100 | 40–80 GB | ~3–5x realtime |
| CPU-only (fallback) | Any x86-64 CPU | N/A | ~0.05x (very slow) |

### 3.3 Python Dependencies (`requirements.txt`)

```
torch>=2.2.0
torchaudio>=2.2.0
transformers>=4.40.0
accelerate>=0.28.0
openai-whisper>=20231117
TTS>=0.22.0
pydub>=0.25.1
soundfile>=0.12.1
huggingface_hub>=0.22.0
PyYAML>=6.0
tqdm>=4.66.0
numpy>=1.24.0
```

---

## 4. Module Specifications

### 4.1 Stage 1 — Audio Extraction (`extractor.py`)

**Purpose:** Extract audio from the input video and convert it to a Whisper-compatible format: WAV, 16 kHz, mono, 16-bit PCM.

**FFmpeg Command:**
```bash
ffmpeg -i {input_video} -ar 16000 -ac 1 -sample_fmt s16 -vn {output_audio} -y
```

**Parameters:**

| Flag | Value | Reason |
|------|-------|--------|
| `-ar 16000` | 16,000 Hz sample rate | Required by Whisper |
| `-ac 1` | Mono channel | Required by Whisper |
| `-sample_fmt s16` | 16-bit signed PCM | Standard, lossless |
| `-vn` | No video stream | Audio-only output |
| `-y` | Overwrite output | Non-interactive pipeline |

**Output:**
- File: `tmp/audio_raw.wav`
- Format: WAV / PCM 16kHz / Mono

---

### 4.2 Stage 2 — Speech-to-Text (`transcriber.py`)

**Purpose:** Transcribe speech from the extracted audio into timestamped text segments using Whisper Large V3. Each segment carries a start time, end time, and text string.

**Model Configuration:**

| Config Key | Value | Notes |
|------------|-------|-------|
| `model_id` | `openai/whisper-large-v3` | Best multilingual accuracy |
| `task` | `transcribe` | Source language detection |
| `language` | `auto-detect` | Can force with `--lang` flag |
| `device` | `cuda` if available else `cpu` | Auto-detected |
| `compute_type` | `float16` (GPU) / `int8` (CPU) | Memory vs speed tradeoff |
| `beam_size` | `5` | Balance speed / accuracy |
| `word_timestamps` | `True` | For fine-grained timing |
| `condition_on_prev_text` | `False` | Avoid hallucination drift |

**Output Schema (`segments.json`):**
```json
[
  {
    "id": 0,
    "start": 1.24,
    "end": 4.86,
    "text": "Hello world!",
    "avg_logprob": -0.21
  }
]
```

**Filtering Rules:**
- Discard segments where `avg_logprob < -1.0` (low confidence)
- Merge segments shorter than 0.3 seconds with adjacent segment
- Cap maximum segment duration at 15 seconds

---

### 4.3 Stage 3 — Translation (`translator.py`)

**Purpose:** Translate each segment's English text to Thai using Typhoon-7B. The model is loaded locally via HuggingFace Transformers in 4-bit quantized mode to conserve VRAM.

**Model Configuration:**

| Config Key | Value |
|------------|-------|
| `model_id` | `typhoon-ai/typhoon-7b` |
| `quantization` | BitsAndBytes 4-bit (nf4) |
| `max_new_tokens` | 512 per segment |
| `temperature` | 0.3 (low for deterministic translation) |
| `do_sample` | `False` |
| `batch_size` | 4 segments per batch |
| `device_map` | `auto` |

**Prompt Template:**
```
System: You are a professional Thai translator. Translate naturally for spoken audio dubbing.
        Preserve sentence rhythm. Output Thai text only. No explanations.
User:   Translate to Thai: "{source_text}"
```

**Post-Processing Rules:**
- Strip leading/trailing whitespace from output
- Remove any English text or explanation that Typhoon may append
- If Thai output is empty → flag segment as untranslatable, keep original

**Output Schema (`segments_th.json`):**
```json
{ "...all fields from segments.json...", "text_th": "สวัสดีชาวโลก!" }
```

---

### 4.4 Stage 4 — Text-to-Speech Synthesis (`synthesizer.py`)

**Purpose:** Generate Thai speech audio for each translated segment using XTTS v2. The synthesis duration is stretched or compressed to match the original segment duration, ensuring audio-visual timing is preserved.

**Model Configuration:**

| Config Key | Value |
|------------|-------|
| `model_name` | `tts_models/multilingual/multi-dataset/xtts_v2` |
| `language` | `th` |
| `speaker_wav` | Optional: path to reference audio for voice cloning |
| `speaker` | Default: `Claribel Dervla` (built-in) |
| `split_sentences` | `True` |
| `speed` | Dynamically adjusted per segment |

**Timing Algorithm:**

For each segment `[start, end]`:

1. Generate TTS audio at default speed → get `duration_tts`
2. Calculate `target_duration = end - start`
3. Calculate `speed_factor = duration_tts / target_duration`
4. Clamp `speed_factor` to range `[0.6, 1.8]`
5. If out of range → pad silence or truncate gracefully
6. Re-synthesize with adjusted speed or apply FFmpeg `atempo` filter

**FFmpeg atempo for Speed Adjustment:**
```bash
# speed_factor = 1.3 (30% faster)
ffmpeg -i segment_raw.wav -filter:a "atempo=1.3" segment_timed.wav
```

**Output:**
- Directory: `tmp/dubbed_segments/`
- Naming: `seg_{id:04d}.wav`
- Format: WAV 24kHz, Mono, 32-bit float (XTTS native)

---

### 4.5 Stage 5 — Audio Assembly (`assembler.py`)

**Purpose:** Place each synthesized segment at its original timestamp to create the full-length dubbed audio track. Gaps are filled with silence. The original audio is reduced (not removed) to retain ambient sound and music optionally.

**Assembly Logic:**
1. Create empty audio timeline = length of original audio
2. For each segment: overlay dubbed WAV at `segment.start` position
3. Mix with original audio at reduced volume (default: `-18dB`)
4. Normalize final output to `-3dBFS` peak

**Configuration:**

| Option | Default | Description |
|--------|---------|-------------|
| `original_vol_db` | `-18` | Background original audio volume |
| `dubbed_vol_db` | `0` | Dubbed audio volume (normalized) |
| `gap_fill` | `silence` | Fill gaps with silence or original audio |
| `normalize_output` | `True` | Peak normalize to -3dBFS |
| `sample_rate` | `44100` | Output sample rate for final WAV |

---

### 4.6 Stage 6 — Video Merge (`assembler.py`)

**Purpose:** Replace the original audio stream with the newly assembled dubbed audio while preserving all video data exactly (no re-encoding).

**FFmpeg Command:**
```bash
ffmpeg -i {input_video} -i dubbed_audio.wav \
       -c:v copy -c:a aac -b:a 192k \
       -map 0:v:0 -map 1:a:0 \
       -shortest {output_video} -y
```

**Key Flags:**

| Flag | Purpose |
|------|---------|
| `-c:v copy` | Copy video stream bit-for-bit — zero quality loss |
| `-c:a aac -b:a 192k` | Re-encode audio to AAC 192kbps for MP4 compatibility |
| `-map 0:v:0` | Use video from original file |
| `-map 1:a:0` | Use audio from dubbed file |
| `-shortest` | End at shorter stream (avoid overrun) |

---

## 5. CLI Interface

### 5.1 Main Script Usage

```bash
python dub.py --input video.mp4 [OPTIONS]
```

### 5.2 Arguments

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `--input / -i` | str | required | Path to input MP4 file |
| `--output / -o` | str | `output/dubbed_{input}.mp4` | Output file path |
| `--source-lang` | str | `auto` | Source language code (e.g. `en`, `ja`) |
| `--speaker-wav` | str | `None` | Reference WAV for XTTS voice cloning |
| `--whisper-device` | str | `auto` | Force `cpu` or `cuda` for Whisper |
| `--llm-device` | str | `auto` | Force `cpu` or `cuda` for Typhoon-7B |
| `--keep-tmp` | flag | `False` | Keep `tmp/` directory after completion |
| `--original-vol` | float | `-18.0` | Original audio mix volume (dB) |
| `--config` | str | `config.yaml` | Path to config override file |
| `--dry-run` | flag | `False` | Run pipeline without TTS synthesis |
| `--verbose / -v` | flag | `False` | Enable debug logging |

### 5.3 Example Commands

```bash
# Basic usage
python dub.py -i myvideo.mp4

# With voice cloning and custom output path
python dub.py -i myvideo.mp4 -o thai_dubbed.mp4 --speaker-wav ref_voice.wav

# Force CPU mode (no GPU)
python dub.py -i myvideo.mp4 --whisper-device cpu --llm-device cpu

# Keep temp files for debugging
python dub.py -i myvideo.mp4 --keep-tmp --verbose
```

---

## 6. Auto Installation (`install.py`)

Running `install.py` automatically installs and configures all dependencies. No manual setup is required beyond having Python 3.10+ installed.

### 6.1 Install Script Steps

1. Detect OS: Linux / macOS / Windows
2. Check Python version (require >= 3.10)
3. Detect NVIDIA GPU (`nvidia-smi`) → choose CUDA or CPU PyTorch build
4. Install FFmpeg: `apt-get` / `brew` / `winget` / download static binary
5. `pip install -r requirements.txt`
6. Download Whisper Large V3 weights via `transformers.snapshot_download()`
7. Download Typhoon-7B via `huggingface_hub.snapshot_download()`
8. Download XTTS v2 via TTS first-run download
9. Run smoke test: short sample audio through full pipeline
10. Print install summary report

### 6.2 Disk Space Requirements

| Component | Approx. Size |
|-----------|-------------|
| Whisper Large V3 | ~3.1 GB |
| Typhoon-7B (4-bit quantized) | ~4.5 GB |
| XTTS v2 | ~1.9 GB |
| Python packages (torch etc.) | ~5–8 GB |
| **Total (recommended free space)** | **> 20 GB** |

---

## 7. Error Handling & Logging

### 7.1 Error Strategy

The pipeline uses a fail-fast approach. Any unrecoverable error raises a `DubbingPipelineError` with a stage name, error code, and human-readable message. Partial outputs are preserved in `tmp/` unless `--keep-tmp=False`.

### 7.2 Error Codes

| Code | Stage | Cause | Recovery |
|------|-------|-------|----------|
| `E001` | Extract | FFmpeg not found | Run `install.py` |
| `E002` | Extract | Invalid or corrupt video file | Check input file |
| `E003` | Transcribe | Whisper CUDA OOM | Set `--whisper-device cpu` or reduce batch size |
| `E004` | Transcribe | No speech detected | Check input audio levels |
| `E005` | Translate | Typhoon-7B load failure | Check VRAM; reduce quantization |
| `E006` | Translate | Empty translation output | Inspect prompt log; retry with higher temperature |
| `E007` | Synthesize | XTTS language not supported | Verify `th` is in XTTS language list |
| `E008` | Synthesize | Segment duration mismatch > 3s | Logged as warning; pipeline continues |
| `E009` | Assemble | Audio length mismatch | Check `dubbed_segments` integrity |
| `E010` | Merge | FFmpeg merge failure | Check `tmp/dubbed_audio.wav` exists |

### 7.3 Log Levels

| Level | When Used |
|-------|-----------|
| `INFO` | Stage progress, file paths, durations |
| `WARNING` | Non-fatal issues (timing mismatch, low-confidence segments) |
| `ERROR` | Fatal issues with full traceback |
| `DEBUG` | Model inputs/outputs, FFmpeg commands (`--verbose` only) |

---

## 8. Configuration File (`config.yaml`)

```yaml
# config.yaml — AI Video Dubbing Pipeline

pipeline:
  tmp_dir: ./tmp
  output_dir: ./output
  clean_tmp_after: true

whisper:
  model_id: openai/whisper-large-v3
  language: auto
  beam_size: 5
  word_timestamps: true
  min_segment_duration: 0.3
  max_segment_duration: 15.0
  confidence_threshold: -1.0

translator:
  model_id: typhoon-ai/typhoon-7b
  quantization: 4bit
  batch_size: 4
  temperature: 0.3
  max_new_tokens: 512

tts:
  model_name: tts_models/multilingual/multi-dataset/xtts_v2
  language: th
  speaker_wav: null
  speed_min: 0.6
  speed_max: 1.8

audio:
  original_vol_db: -18.0
  dubbed_vol_db: 0.0
  output_sample_rate: 44100
  normalize: true
  normalize_peak_db: -3.0
```

---

## 9. Performance Benchmarks

Benchmarks based on a **10-minute video**, tested on NVIDIA RTX 3090 (24GB VRAM):

| Stage | Time (GPU) | Time (CPU) | Bottleneck |
|-------|-----------|-----------|------------|
| Audio Extraction (FFmpeg) | ~5s | ~5s | I/O |
| Transcription (Whisper) | ~45s | ~600s | GPU compute |
| Translation (Typhoon-7B) | ~90s | ~1,200s | GPU compute / batching |
| TTS Synthesis (XTTS v2) | ~180s | ~1,800s | GPU compute (slowest) |
| Audio Assembly (FFmpeg) | ~10s | ~10s | I/O |
| Video Merge (FFmpeg) | ~8s | ~8s | I/O |
| **TOTAL** | **~6 min** | **~60+ min** | — |

---

## 10. Future Roadmap

### v1.1 — Quality Improvements
- Speaker diarization (`pyannote.audio`) for multi-speaker support
- Confidence-based segment retry mechanism
- Background music/SFX preservation via source separation (Demucs)

### v2.0 — Feature Expansion
- Support additional target languages: Japanese, Chinese, Korean
- Lip-sync video warping integration (SadTalker / LatentSync)
- Web UI (Gradio or FastAPI + React)
- REST API endpoint for batch processing

### v3.0 — Production Scale
- Docker container + CUDA base image
- Queue-based processing (Celery + Redis)
- Cloud storage integration (S3 / GCS)
- Cost optimization: quantized models + dynamic batching

---

## 11. References

| Resource | URL |
|----------|-----|
| FFmpeg Documentation | https://ffmpeg.org/documentation.html |
| Whisper Large V3 (HF) | https://huggingface.co/openai/whisper-large-v3 |
| Typhoon-7B (HF) | https://huggingface.co/typhoon-ai/typhoon-7b |
| XTTS v2 (HF) | https://huggingface.co/coqui/XTTS-v2 |
| Coqui TTS Library | https://github.com/coqui-ai/TTS |
| HuggingFace Transformers | https://github.com/huggingface/transformers |
| BitsAndBytes Quantization | https://github.com/TimDettmers/bitsandbytes |
| pydub Audio Library | https://github.com/jiaaro/pydub |

---

*— End of Document — v1.0.0 | April 2025*
