"""CLI: python -m logos_nonverbal <frames_dir|video> --fps 0.5 --out signals.json"""
from __future__ import annotations

import argparse
import json
import os
import sys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="logos_nonverbal", description="Measured nonverbal signals (no LLM)")
    ap.add_argument("source", help="frames folder (frame k -> t = k/fps) or, with --video, a video file")
    ap.add_argument("--fps", type=float, required=True, help="sampling frames per second")
    ap.add_argument("--out", default="-", help="output JSON file (- = stdout)")
    ap.add_argument("--video", action="store_true", help="source is a video: extract frames with ffmpeg at --fps")
    ap.add_argument("--turns", help="JSON with turns [[start,end,speaker],...] or [{start,end,speaker},...]")
    ap.add_argument("--speaker-map", help='JSON {"S1": "P1", ...} to pin speaker -> person')
    ap.add_argument("--hands", action="store_true", help="enable HandLandmarker (slower)")
    ap.add_argument("--pose-model", default="pose_lite", choices=["pose_lite", "pose_full"])
    a = ap.parse_args(argv)

    os.environ.setdefault("GLOG_minloglevel", "2")
    from . import analyze_frames, analyze_video

    turns = json.load(open(a.turns)) if a.turns else None
    smap = json.load(open(a.speaker_map)) if a.speaker_map else None
    kw = dict(speaker_map=smap, use_hands=a.hands, pose_model=a.pose_model)
    if a.video:
        res = analyze_video(a.source, fps=a.fps, speakers_turns=turns, **kw)
    else:
        res = analyze_frames(a.source, a.fps, turns, **kw)
    txt = json.dumps(res, ensure_ascii=False, indent=1, allow_nan=False)
    if a.out == "-":
        print(txt)
    else:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(txt)
        perf = res.get("rendimiento", {})
        print(f"{res['n_frames']} frames, {len(res['personas'])} person(s), "
              f"{perf.get('frames_por_segundo') or 0:.1f} frames/s -> {a.out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
