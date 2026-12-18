"""Transcripción con marcas de tiempo por palabra. Corre como subproceso (libera RAM al salir).

Motor :
  Apple Silicon -> mlx-whisper (Metal), large-v3 en 4-bit
  resto         -> faster-whisper (CUDA fp16 o CPU int8)

Uso: python -m logos.workers.transcribe <wav> <out.json> [--model large-v3] [--lang auto] [--hint "título"]
"""
import argparse
import json
import os
import platform
import sys

from logos.workers._guard import watch_parent

os.environ.setdefault("HF_HUB_OFFLINE", "1")  # nunca descargar en silencio; los modelos ya están en caché

MLX_REPOS = {
    "tiny": "mlx-community/whisper-tiny-mlx",
    "base": "mlx-community/whisper-base-mlx",
    "small": "mlx-community/whisper-small-mlx",
    "medium": "mlx-community/whisper-medium-mlx",
    "large-v3": "mlx-community/whisper-large-v3-mlx-4bit",
}

# Whisper tiende a "limpiar" muletillas. Un prompt inicial con muletillas lo empuja a transcribir
# más literal (no garantizado: el conteo de muletillas sigue siendo un MÍNIMO).
INITIAL_PROMPT = {
    "es": "Eh, este... o sea, mmm, bueno, pues sí, digamos que, eh, ¿no?",
    "en": "Um, uh... like, you know, I mean, uh, so, yeah.",
}


def build_prompt(lang, hint=""):
    """Prompt inicial: el título del video (nombres propios bien escritos) + muletillas del idioma.
    Whisper usa el prompt como contexto previo: sesga la ortografía de los nombres sin inventarlos."""
    parts = [f"{hint.strip().rstrip('.')}." if hint and hint.strip() else "", INITIAL_PROMPT.get(lang or "", "")]
    return " ".join(p for p in parts if p) or None


def transcribe_mlx(wav, model, lang, hint=""):
    import mlx_whisper
    r = mlx_whisper.transcribe(
        wav,
        path_or_hf_repo=MLX_REPOS.get(model, MLX_REPOS["large-v3"]),
        language=lang,
        word_timestamps=True,
        initial_prompt=build_prompt(lang, hint),
        condition_on_previous_text=False,
    )
    segs = []
    for s in r.get("segments", []):
        words = [{"w": w["word"].strip(), "start": round(float(w["start"]), 3), "end": round(float(w["end"]), 3),
                  "p": round(float(w.get("probability", 0)), 3)} for w in s.get("words", []) if w.get("word", "").strip()]
        segs.append({"start": round(float(s["start"]), 3), "end": round(float(s["end"]), 3),
                     "text": s.get("text", "").strip(), "words": words})
    return {"engine": "mlx-whisper", "model": MLX_REPOS.get(model), "language": r.get("language", lang), "segments": segs}


def transcribe_ct2(wav, model, lang, hint=""):
    from faster_whisper import WhisperModel
    try:
        import torch
        cuda = torch.cuda.is_available()
    except Exception:
        cuda = False
    m = WhisperModel(model, device="cuda" if cuda else "cpu", compute_type="float16" if cuda else "int8")
    it, info = m.transcribe(wav, language=lang, word_timestamps=True, vad_filter=True,
                            initial_prompt=build_prompt(lang, hint))
    segs = []
    for s in it:
        words = [{"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3), "p": round(w.probability, 3)}
                 for w in (s.words or []) if w.word.strip()]
        segs.append({"start": round(s.start, 3), "end": round(s.end, 3), "text": s.text.strip(), "words": words})
    return {"engine": "faster-whisper", "model": model, "language": info.language, "segments": segs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("out")
    ap.add_argument("--model", default="large-v3")
    ap.add_argument("--lang", default="auto")
    ap.add_argument("--hint", default="", help="video title: hint for proper names")
    a = ap.parse_args()
    watch_parent()
    lang = None if a.lang in ("", "auto") else a.lang
    apple = sys.platform == "darwin" and platform.machine() == "arm64"
    if apple:
        try:
            import mlx_whisper  # noqa: F401
            res = transcribe_mlx(a.wav, a.model, lang, a.hint)
        except ImportError:
            res = transcribe_ct2(a.wav, a.model, lang, a.hint)
    else:
        res = transcribe_ct2(a.wav, a.model, lang, a.hint)
    with open(a.out, "w") as f:
        json.dump(res, f, ensure_ascii=False)


if __name__ == "__main__":
    main()
