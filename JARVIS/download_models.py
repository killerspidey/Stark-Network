"""
J.A.R.V.I.S. — Whisper Model Pre-Downloader
Run this once after install to download the Whisper model in advance
so the first launch of JARVIS doesn't stall on a surprise 150 MB download.

Usage:
    python download_models.py
    python download_models.py --model small    # higher accuracy
    python download_models.py --model tiny     # fastest / smallest (~40 MB)
"""

from __future__ import annotations
import sys
import os
import argparse
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))


MODELS = {
    "tiny":   ("~40 MB",  "Fastest. Accuracy ~80%. Good for quiet rooms."),
    "base":   ("~150 MB", "Recommended. Good balance of speed and accuracy."),
    "small":  ("~480 MB", "Better accuracy. Slightly slower."),
    "medium": ("~1.5 GB", "High accuracy. Needs 4 GB+ RAM."),
    "large-v3": ("~3 GB", "Best accuracy. Needs 8 GB+ RAM."),
}


def main():
    parser = argparse.ArgumentParser(description="Pre-download Whisper model for JARVIS")
    parser.add_argument(
        "--model", default=None,
        choices=list(MODELS.keys()),
        help="Whisper model size (default: read from .env or 'base')",
    )
    parser.add_argument(
        "--list", action="store_true",
        help="List available models and exit",
    )
    args = parser.parse_args()

    if args.list:
        print("\n  Available Whisper models:\n")
        for name, (size, desc) in MODELS.items():
            default = " ← RECOMMENDED" if name == "base" else ""
            print(f"    {name:12s}  {size:8s}  {desc}{default}")
        print()
        return

    # Load .env to respect user's WHISPER_MODEL setting
    try:
        from dotenv import load_dotenv
        load_dotenv(ROOT / ".env")
    except ImportError:
        pass

    model_size = args.model or os.getenv("WHISPER_MODEL", "base")
    size_str, desc = MODELS.get(model_size, ("?", "Custom model"))

    print(f"""
  ╔══════════════════════════════════════════════════════╗
  ║      J.A.R.V.I.S. — Whisper Model Downloader        ║
  ╚══════════════════════════════════════════════════════╝

  Model  : {model_size}
  Size   : {size_str}
  Info   : {desc}
""")

    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("  ❌  faster-whisper not installed.")
        print("  Run: pip install faster-whisper\n")
        sys.exit(1)

    print(f"  ⬇️  Downloading '{model_size}' model…")
    print("  (This only happens once. Future launches will be instant.)\n")

    try:
        # Instantiating the model triggers the download
        device = "cpu"
        model = WhisperModel(model_size, device=device, compute_type="int8")

        # Quick smoke test
        import numpy as np
        silence = np.zeros(16000, dtype=np.float32)
        segs, _ = model.transcribe(silence, beam_size=1)
        _ = list(segs)   # Force iteration

        # Report cache location
        import huggingface_hub
        cache = Path(huggingface_hub.constants.HUGGINGFACE_HUB_CACHE)
        print(f"  ✅  Model ready! Cached at:\n      {cache}\n")
        print("  You can now launch JARVIS without any first-run delays.\n")

    except Exception as e:
        print(f"\n  ❌  Download failed: {e}")
        print("  Check your internet connection and try again.\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
