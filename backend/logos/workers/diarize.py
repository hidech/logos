"""Diarización (quién habla cuándo) con pyannote, 100 % local y sin red.

pyannote 3.1 offline desde
la caché de Hugging Face, umbral de clustering 0.8 para no partir a un hablante en dos.
Además guardamos también los SOLAPAMIENTOS (dos voces a la vez), que sirven para medir
interrupciones.

Uso: python -m logos.workers.diarize <wav> <out.json> [--speakers N] [--device cpu|mps]
"""
import argparse
import json
import os
import warnings

from logos.workers._guard import watch_parent

warnings.filterwarnings("ignore")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav")
    ap.add_argument("out")
    ap.add_argument("--speakers", type=int, default=0, help="0 = auto (pyannote estimates between 2 and 6)")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--pipeline", default="pyannote/speaker-diarization-3.1")
    a = ap.parse_args()
    watch_parent()

    import torch
    import torchaudio
    from pyannote.audio import Pipeline

    pipe = Pipeline.from_pretrained(a.pipeline)
    if a.device == "mps" and torch.backends.mps.is_available():
        pipe.to(torch.device("mps"))
    elif torch.cuda.is_available():
        pipe.to(torch.device("cuda"))
    try:
        params = pipe.parameters(instantiated=True)
        params["clustering"]["threshold"] = 0.8
        pipe.instantiate(params)
    except Exception:
        pass

    kw = {}
    if a.speakers > 0:
        kw["num_speakers"] = a.speakers
    else:
        # auto: un debate tiene al menos 2 voces; más de 6 casi siempre es un hablante partido en dos
        kw.update(min_speakers=2, max_speakers=6)
    # cargar en memoria evita depender del decodificador de archivos de pyannote
    waveform, sr = torchaudio.load(a.wav)
    out = pipe({"waveform": waveform, "sample_rate": sr}, **kw)

    def dump(ann):
        return [{"start": round(t.start, 3), "end": round(t.end, 3), "label": str(lbl)}
                for t, _, lbl in ann.itertracks(yield_label=True)]

    full = getattr(out, "speaker_diarization", out)
    excl = getattr(out, "exclusive_speaker_diarization", None)
    res = {"pipeline": a.pipeline, "segments": dump(full),
           "exclusive": dump(excl) if excl is not None else None}
    with open(a.out, "w") as f:
        json.dump(res, f)


if __name__ == "__main__":
    main()
