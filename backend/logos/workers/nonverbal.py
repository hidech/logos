"""Señales no verbales MEDIDAS (MediaPipe) en un subproceso, vía el paquete hermano logos_nonverbal.

Uso: python -m logos.workers.nonverbal <video.mp4> <turns.json> <out.json> [--fps 5] [--map '{"S1":"P1"}']
A >= 5 fps el paquete mide asentir/negar y gestos por minuto; con menos solo da señales "instantáneas".
"""
import argparse
import json

from logos.workers._guard import watch_parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("turns")
    ap.add_argument("out")
    ap.add_argument("--fps", type=float, default=5.0)
    ap.add_argument("--map", default="")
    a = ap.parse_args()
    watch_parent()
    import logos_nonverbal
    turns = [{"start": t["start"], "end": t["end"], "speaker": t["speaker"]} for t in json.load(open(a.turns))]
    smap = json.loads(a.map) if a.map else None
    res = logos_nonverbal.analyze_video(a.video, fps=a.fps, speakers_turns=turns, speaker_map=smap)
    res["status"] = "ok"
    res["kind"] = "medido"
    res["fps"] = a.fps
    res["package_version"] = getattr(logos_nonverbal, "__version__", "?")
    with open(a.out, "w") as f:
        json.dump(res, f, ensure_ascii=False)


if __name__ == "__main__":
    main()
