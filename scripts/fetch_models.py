"""Download the speech models Logos uses, once. The app itself runs offline (HF_HUB_OFFLINE=1).

- Whisper (transcription): mlx-community/whisper-large-v3-mlx-4bit on Apple Silicon,
  Systran/faster-whisper-large-v3 elsewhere. Not gated.
- pyannote/speaker-diarization-3.1 (who speaks when). GATED on Hugging Face (MIT license, free):
  1. accept the conditions at https://huggingface.co/pyannote/speaker-diarization-3.1
     and https://huggingface.co/pyannote/segmentation-3.0
  2. log in once with a read token from https://huggingface.co/settings/tokens:
       .venv/bin/hf auth login          (or pass it as HF_TOKEN=hf_... below)
  3. .venv/bin/python scripts/fetch_models.py
Usage: python scripts/fetch_models.py [--whisper large-v3|medium|small|base|tiny]
"""
import argparse
import os
import platform
import sys

os.environ.pop("HF_HUB_OFFLINE", None)
from huggingface_hub import snapshot_download  # noqa: E402

MLX = {"tiny": "mlx-community/whisper-tiny-mlx", "base": "mlx-community/whisper-base-mlx",
       "small": "mlx-community/whisper-small-mlx", "medium": "mlx-community/whisper-medium-mlx",
       "large-v3": "mlx-community/whisper-large-v3-mlx-4bit"}
PYANNOTE = ["pyannote/speaker-diarization-3.1", "pyannote/segmentation-3.0",
            "pyannote/wespeaker-voxceleb-resnet34-LM"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--whisper", default="large-v3", choices=sorted(MLX))
    a = ap.parse_args()
    apple = sys.platform == "darwin" and platform.machine() == "arm64"
    whisper = MLX[a.whisper] if apple else f"Systran/faster-whisper-{a.whisper}"
    print(f"Whisper: {whisper}")
    snapshot_download(whisper)
    token = os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN")
    ok = True
    for repo in PYANNOTE:
        try:
            snapshot_download(repo, token=token)
            print(f"pyannote: {repo} ok")
        except Exception as e:  # gated / no token
            ok = False
            print(f"pyannote: {repo} FAILED ({type(e).__name__}).", file=sys.stderr)
    if not ok:
        print(__doc__.split("Usage:")[0], file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
