#!/usr/bin/env bash
# Logos: one-command setup (macOS Apple Silicon tested; Linux untested).
#   ./setup.sh               venv + Python deps + sibling packages + frontend + MediaPipe models + AI models
#   ./setup.sh --no-models   skip the Whisper / pyannote downloads
set -euo pipefail
cd "$(dirname "$0")"
MODELS=1; [[ "${1:-}" == "--no-models" ]] && MODELS=0

need() { command -v "$1" >/dev/null 2>&1 || { echo "Missing: $1 ($2)" >&2; exit 1; }; }
need uv     "https://docs.astral.sh/uv/  (brew install uv)"
need ffmpeg "brew install ffmpeg  /  apt install ffmpeg"
JS=bun; command -v bun >/dev/null 2>&1 || { need npm "install bun (https://bun.sh) or Node.js"; JS=npm; }
command -v ollama >/dev/null 2>&1 || echo "Note: Ollama not found. Install it from https://ollama.com for the local AI provider (or use a cloud provider / the mock provider)."

[[ -x .venv/bin/python ]] || uv venv --python 3.12 .venv
PY=.venv/bin/python
echo "==> Python dependencies"
uv pip install --python $PY -r backend/requirements.txt
uv pip install --python $PY -e "packages/providers[all]" -e packages/nonverbal
echo "==> Frontend dependencies ($JS)"
(cd frontend && $JS install)
echo "==> MediaPipe models (downloaded from Google; see each model card)"
packages/nonverbal/scripts/fetch_models.sh >/dev/null
if [[ $MODELS == 1 ]]; then
  echo "==> Speech models (Whisper + pyannote)"
  if ! $PY scripts/fetch_models.py; then
    echo
    echo "Speech models incomplete. pyannote is gated on Hugging Face (free, MIT). Once:"
    echo "  1) accept https://huggingface.co/pyannote/speaker-diarization-3.1 and https://huggingface.co/pyannote/segmentation-3.0"
    echo "  2) .venv/bin/hf auth login        (read token from https://huggingface.co/settings/tokens)"
    echo "  3) .venv/bin/python scripts/fetch_models.py"
    echo "After that Logos runs offline (HF_HUB_OFFLINE=1)."
  fi
fi
echo
echo "Done. Start Logos with:  ./dev.sh   ->  http://127.0.0.1:5181"
