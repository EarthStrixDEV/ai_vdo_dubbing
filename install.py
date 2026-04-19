#!/usr/bin/env python3
"""AI Video Dubbing Pipeline - auto installer (spec §6)."""
from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from pathlib import Path

MIN_PYTHON = (3, 10)
REQUIRED_FREE_GB = 20


def main() -> int:
    print("== AI Video Dubbing - install.py ==")
    print(f"  OS: {platform.system()} {platform.release()}")

    _check_python()
    _check_disk_space()
    has_gpu = _detect_gpu()
    _install_ffmpeg()
    _pip_install(has_gpu)
    _download_models()
    _smoke_test()
    _summary(has_gpu)
    return 0


def _check_python() -> None:
    if sys.version_info < MIN_PYTHON:
        raise SystemExit(
            f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ required, "
            f"got {sys.version_info.major}.{sys.version_info.minor}"
        )
    print(f"[OK] Python {sys.version_info.major}.{sys.version_info.minor}")


def _check_disk_space() -> None:
    _, _, free = shutil.disk_usage(Path.cwd())
    free_gb = free / (1024 ** 3)
    if free_gb < REQUIRED_FREE_GB:
        raise SystemExit(
            f"Need {REQUIRED_FREE_GB} GB free disk; have {free_gb:.1f} GB"
        )
    print(f"[OK] Disk space: {free_gb:.1f} GB free")


def _detect_gpu() -> bool:
    if shutil.which("nvidia-smi") is None:
        print("[..] No nvidia-smi - installing CPU PyTorch build")
        return False
    try:
        subprocess.run(["nvidia-smi"], check=True, capture_output=True)
        print("[OK] NVIDIA GPU detected - installing CUDA PyTorch build")
        return True
    except subprocess.CalledProcessError:
        return False


def _install_ffmpeg() -> None:
    if shutil.which("ffmpeg"):
        print("[OK] FFmpeg already installed")
        return
    system = platform.system()
    print(f"[..] Installing FFmpeg for {system}")
    if system == "Linux":
        subprocess.run(["sudo", "apt-get", "install", "-y", "ffmpeg"], check=True)
    elif system == "Darwin":
        subprocess.run(["brew", "install", "ffmpeg"], check=True)
    elif system == "Windows":
        try:
            subprocess.run(["winget", "install", "-e", "--id", "Gyan.FFmpeg"],
                           check=True)
        except Exception:
            raise SystemExit(
                "winget install failed - please install FFmpeg manually "
                "from https://ffmpeg.org and ensure it is on PATH"
            )
    else:
        raise SystemExit(f"Unsupported OS: {system}")


def _pip_install(has_gpu: bool) -> None:
    print("[..] Installing PyTorch")
    index_url = (
        "https://download.pytorch.org/whl/cu121"
        if has_gpu
        else "https://download.pytorch.org/whl/cpu"
    )
    subprocess.run([
        sys.executable, "-m", "pip", "install",
        "torch>=2.2.0", "torchaudio>=2.2.0",
        "--index-url", index_url,
    ], check=True)

    print("[..] Installing remaining requirements")
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
        check=True,
    )
    print("[OK] Python packages installed")


def _download_models() -> None:
    print("[..] Downloading model weights (this may take a while)")
    from huggingface_hub import snapshot_download  # type: ignore

    snapshot_download("openai/whisper-large-v3")
    snapshot_download("typhoon-ai/typhoon-7b")
    try:
        from TTS.api import TTS  # type: ignore
        TTS("tts_models/multilingual/multi-dataset/xtts_v2")
    except Exception as e:  # noqa: BLE001
        print(f"  [warn] XTTS v2 download deferred to first run: {e}")
    print("[OK] Model weights ready")


def _smoke_test() -> None:
    print("[..] Running smoke test")
    sample = Path("tests/sample.mp4")
    if not sample.exists():
        print("  [skip] tests/sample.mp4 not present - smoke test skipped")
        return
    rc = subprocess.run(
        [sys.executable, "dub.py", "-i", str(sample), "--dry-run"]
    ).returncode
    if rc != 0:
        raise SystemExit("Smoke test failed")
    print("[OK] Smoke test passed")


def _summary(has_gpu: bool) -> None:
    print()
    print("=" * 50)
    print("Install summary")
    print("=" * 50)
    print(f"  GPU:     {'CUDA' if has_gpu else 'CPU-only (slow)'}")
    print(f"  FFmpeg:  {shutil.which('ffmpeg')}")
    print(f"  Python:  {sys.executable}")
    print("  Next:    python dub.py -i your_video.mp4")
    print("=" * 50)


if __name__ == "__main__":
    sys.exit(main())
