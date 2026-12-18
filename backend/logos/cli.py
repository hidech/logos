"""CLI para correr el pipeline sin servidor (pruebas).

python -m logos.cli run <archivo> [--provider mock|ollama|...] [--model X] [--title T]
python -m logos.cli analyze <id> --provider ollama [--model X]
"""
import argparse
import shutil
from pathlib import Path

from .pipeline.runner import Job, Runner, new_video, vdir, read_json


def main():
    ap = argparse.ArgumentParser(description="Run the Logos pipeline without the server.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="import a file and run the whole pipeline")
    r.add_argument("file", help="video or audio file")
    r.add_argument("--provider", help="AI provider (mock, ollama, ...)")
    r.add_argument("--model", help="model for the provider")
    r.add_argument("--title", default="", help="video title (also a hint for proper names)")
    r.add_argument("--speakers", type=int, default=None, help="number of speakers (0 = detect)")
    a2 = sub.add_parser("analyze", help="(re)run the AI analysis of an existing video")
    a2.add_argument("id", help="video id (folder name in data/)")
    a2.add_argument("--provider", help="AI provider (mock, ollama, ...)")
    a2.add_argument("--model", help="model for the provider")
    a2.add_argument("--redo", default="", help="stages to redo before the analysis, comma-separated (e.g. turns)")
    a = ap.parse_args()
    run = Runner.__new__(Runner)  # sin hilo de fondo: corre en primer plano
    run.listeners, run.proc, run.current = {}, None, None
    import threading
    run.lock = threading.Lock()
    if a.cmd == "run":
        src = Path(a.file)
        opts = {"num_speakers": a.speakers} if a.speakers is not None else {}
        vid = new_video(a.title or src.stem, {"type": "archivo", "filename": src.name}, opts)
        shutil.copy(src, vdir(vid) / f"source{src.suffix.lower()}")
        job = Job(vid, provider=a.provider, model=a.model)
    else:
        vid = a.id
        redo = [x for x in a.redo.split(",") if x]
        job = Job(vid, only=redo + ["analysis"], force=redo, provider=a.provider, model=a.model)
    run._run(job)
    st = read_json(vdir(vid) / "status.json")
    for k, v in st["stages"].items():
        print(f"{k:11s} {v.get('state'):8s} {v.get('seconds', '')!s:>7}s  {v.get('detail') or ''}")
    print("id:", vid)


if __name__ == "__main__":
    main()
