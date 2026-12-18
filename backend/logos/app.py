"""API HTTP (FastAPI). Solo escucha en 127.0.0.1 (ver dev.sh)."""
from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from . import analysis as an
from .config import DATA_DIR, load_settings, public_settings, save_settings
from .export import to_argdown
from .pipeline import nonverbal
from .pipeline.runner import (STAGES, Job, Runner, new_video, read_json, runner, speakers_option, vdir,
                              write_json)
from .providers import registry
from .schema import normalize_legacy, normalize_meta_speakers

app = FastAPI(title="Logos", docs_url="/api/docs", openapi_url="/api/openapi.json")
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _video_dirs() -> list[Path]:
    """Carpetas de videos en data/. Ignora archivos sueltos (.DS_Store, notas) y nombres raros."""
    if not DATA_DIR.is_dir():
        return []
    out = []
    for d in DATA_DIR.iterdir():
        if d.is_dir() and not d.name.startswith((".", "_")) and all(c.isalnum() or c in "-_" for c in d.name):
            out.append(d)
    return out


def _mark_interrupted() -> None:
    """Al arrancar no hay nada corriendo: un video que quedó 'procesando' se cortó (servidor apagado).
    Una carpeta rota (JSON corrupto, permisos) se salta: nunca debe impedir que la API arranque."""
    for d in _video_dirs():
        try:
            st = read_json(d / "status.json")
            if not isinstance(st, dict) or st.get("state") not in ("procesando", "en_cola"):
                continue
            st["state"], st["error"] = "error", "Interrupted (the server shut down). Press Retry."
            for v in (st.get("stages") or {}).values():
                if isinstance(v, dict) and v.get("state") == "en_curso":
                    v["state"], v["error"] = "error", "interrupted"
            write_json(d / "status.json", st)
            Runner._clean_tmp(d)
        except Exception as e:  # pragma: no cover - defensivo
            print(f"[logos] could not check {d.name}: {type(e).__name__}: {e}")


_mark_interrupted()
ALLOWED_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".mp3", ".m4a", ".wav", ".ogg", ".flac", ".aac"}


def _dir(vid: str) -> Path:
    try:
        d = vdir(vid)
    except ValueError:
        raise HTTPException(400, "invalid id")
    if not d.exists():
        raise HTTPException(404, "video not found")
    return d


@app.get("/api/health")
def health():
    return {"ok": True, "nonverbal": nonverbal.available()}


@app.get("/api/stages")
def stages():
    return [{"id": s, "label": l} for s, l in STAGES]


# ---------------------------------------------------------------- videos
@app.get("/api/videos")
def list_videos():
    out = []
    for d in sorted(_video_dirs(), reverse=True):
        try:
            item = _summary(d)
        except Exception as e:  # un video con datos rotos no tumba la lista entera
            print(f"[logos] video {d.name} unreadable: {type(e).__name__}: {e}")
            continue
        if item:
            out.append(item)
    return out


def _meta(d: Path, default=None):
    """meta.json con las cosmovisiones de los hablantes en su ID inglés (no reescribe el archivo)."""
    meta = read_json(d / "meta.json", default)
    if isinstance(meta, dict) and isinstance(meta.get("speakers"), dict):
        meta["speakers"] = normalize_meta_speakers(meta["speakers"])
    return meta


def _summary(d: Path) -> Optional[dict]:
    meta = _meta(d)
    if not isinstance(meta, dict):
        return None
    st = read_json(d / "status.json", {})
    st = st if isinstance(st, dict) else {}
    rep = an.load_analysis(d) or {}
    rep = rep if isinstance(rep, dict) else {}
    sp = (rep.get("analysis") or {}).get("speakers", [])
    counts = {k: sum(len(x.get(f, [])) for x in sp) for k, f in
              (("arg", "key_arguments"), ("fal", "fallacies"), ("evi", "evidence"), ("tac", "tactics"))}
    speakers = meta.get("speakers") if isinstance(meta.get("speakers"), dict) else {}
    return {**meta, "state": st.get("state"), "current": st.get("current"), "error": st.get("error"),
            "cancelled": st.get("cancelled"),
            "stages": st.get("stages", {}), "has_analysis": bool(rep), "counts": counts if rep else None,
            "is_example": rep.get("is_example"),
            # solo lo que puso el usuario; lo sugerido por el modelo no se muestra como dato
            "worldviews": sorted({v.get("worldview") for v in speakers.values() if isinstance(v, dict) and v.get("worldview")})}


@app.post("/api/videos")
async def upload(file: UploadFile = File(...), title: str = Form(""), num_speakers: Optional[int] = Form(None),
                 provider: Optional[str] = Form(None)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(400, f"Unsupported format ({ext or 'no extension'}).")
    opts = {"num_speakers": speakers_option(num_speakers)} if num_speakers is not None else {}
    if provider:
        opts["provider"] = provider  # elección para ESTE video; no cambia el proveedor por defecto
    vid = new_video(title or Path(file.filename).stem, {"type": "archivo", "filename": file.filename}, opts)
    with open(vdir(vid) / f"source{ext}", "wb") as f:
        shutil.copyfileobj(file.file, f, 1024 * 1024)
    runner().enqueue(Job(vid))
    return {"id": vid}


class UrlIn(BaseModel):
    url: str
    title: str = ""
    provider: Optional[str] = None
    num_speakers: Optional[int] = None


@app.post("/api/videos/url")
def from_url(body: UrlIn):
    if not body.url.startswith(("https://", "http://")):
        raise HTTPException(400, "The URL must start with https://")
    opts = {"provider": body.provider} if body.provider else {}
    if body.num_speakers is not None:
        opts["num_speakers"] = speakers_option(body.num_speakers)
    vid = new_video(body.title or body.url, {"type": "url", "url": body.url}, opts)
    runner().enqueue(Job(vid))
    return {"id": vid}


@app.get("/api/videos/{vid}")
def get_video(vid: str):
    d = _dir(vid)
    return {"meta": _meta(d), "status": read_json(d / "status.json")}


@app.delete("/api/videos/{vid}")
def delete_video(vid: str):
    _dir(vid)
    try:
        runner().delete(vid)  # si estaba en cola, sale de la cola
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {"ok": True}


@app.post("/api/videos/{vid}/cancel")
def cancel(vid: str):
    """Removes the video from the queue or stops its processing (kills the running subprocess).
    The AI analysis stage (an HTTP call) is not cut off midway: the job stops when it finishes."""
    _dir(vid)
    return {"ok": True, "was": runner().cancel(vid)}


@app.get("/api/videos/{vid}/events")
async def events(vid: str, request: Request):
    _dir(vid)
    q: asyncio.Queue = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def push(st):
        loop.call_soon_threadsafe(q.put_nowait, st)

    runner().subscribe(vid, push)

    async def gen():
        try:
            yield {"event": "status", "data": json.dumps(runner().status(vid))}
            while not await request.is_disconnected():
                try:
                    st = await asyncio.wait_for(q.get(), timeout=15)
                    yield {"event": "status", "data": json.dumps(st)}
                except asyncio.TimeoutError:
                    yield {"event": "ping", "data": "{}"}
        finally:
            runner().unsubscribe(vid, push)

    return EventSourceResponse(gen())


@app.get("/api/videos/{vid}/media")
def media(vid: str):
    p = _dir(vid) / "video.mp4"
    if not p.exists():
        raise HTTPException(404, "The video is not ready yet.")
    return FileResponse(p, media_type="video/mp4")  # Starlette atiende Range (seek)


@app.get("/api/videos/{vid}/frames/{name}")
def frame(vid: str, name: str):
    if "/" in name or not name.endswith(".jpg"):
        raise HTTPException(400)
    p = _dir(vid) / "frames" / name
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="image/jpeg")


@app.get("/api/videos/{vid}/report")
def report(vid: str, file: Optional[str] = None):
    d = _dir(vid)
    return {
        "meta": _meta(d),
        "status": read_json(d / "status.json"),
        "turns": read_json(d / "turns.json", []),
        "signals": {"audio": read_json(d / "signals_audio.json", {}),
                    "nonverbal": read_json(d / "signals_nonverbal.json", {})},
        "frames": read_json(d / "frames.json", []),
        "analyses": an.list_analyses(d),
        "analysis": an.load_analysis(d, file),
    }


class SpeakerPatch(BaseModel):
    name: Optional[str] = None
    worldview: Optional[str] = None


@app.patch("/api/videos/{vid}/speakers/{sid}")
def patch_speaker(vid: str, sid: str, body: SpeakerPatch):
    d = _dir(vid)
    meta = read_json(d / "meta.json")
    if sid not in meta.get("speakers", {}):
        raise HTTPException(404, "speaker does not exist")
    for k, v in body.model_dump(exclude_none=True).items():
        v = v.strip()[:80]
        meta["speakers"][sid][k] = normalize_legacy(v, "worldview") if k == "worldview" and v else v
    write_json(d / "meta.json", meta)
    return normalize_meta_speakers(meta["speakers"])


@app.put("/api/videos/{vid}/person_map")
async def person_map(vid: str, request: Request):
    """Manual mapping person (video) -> speaker (voice): {"S1": "P2", ...}. Redoes only the non-verbal stage."""
    d = _dir(vid)
    body = await request.json()
    meta = read_json(d / "meta.json")
    ok_s = set(meta.get("speakers", {}))
    pm = {str(k): str(v) for k, v in (body or {}).items() if k in ok_s and v}
    meta["person_map"] = pm
    if (d / "analysis" / "latest.json").exists():
        meta["analysis_outdated"] = True  # el análisis se hizo con otra asignación persona -> hablante
    write_json(d / "meta.json", meta)
    runner().enqueue(Job(vid, only=["nonverbal"], force=["nonverbal"]))
    return {"person_map": pm}


class AnalyzeIn(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None
    mode: Optional[str] = None


@app.post("/api/videos/{vid}/analyze")
def analyze(vid: str, body: AnalyzeIn):
    _dir(vid)
    runner().enqueue(Job(vid, only=["analysis"], provider=body.provider, model=body.model, mode=body.mode))
    return {"ok": True}


@app.post("/api/videos/{vid}/retry")
def retry(vid: str):
    _dir(vid)
    runner().enqueue(Job(vid))  # las etapas ya hechas salen de la caché
    return {"ok": True}


@app.get("/api/videos/{vid}/export.argdown", response_class=PlainTextResponse)
def export_argdown(vid: str, file: Optional[str] = None):
    d = _dir(vid)
    rep = an.load_analysis(d, file)
    if not rep:
        raise HTTPException(404, "There is no analysis yet.")
    meta = read_json(d / "meta.json")
    names = {k: (v.get("name") or v.get("label") or k) for k, v in meta.get("speakers", {}).items()}
    txt = to_argdown(rep, meta.get("title", vid), names)
    return PlainTextResponse(txt, headers={"Content-Disposition": f'attachment; filename="{vid}.argdown"'})


@app.get("/api/estimate")
def estimate_generic(provider: str, duration_s: float, mode: str = "transcript+frames"):
    """Before uploading: uses the file's duration (read in the browser)."""
    s = load_settings()
    n_frames = min(int(duration_s / float(s.get("frame_interval_s", 2.0))), int(s.get("max_frames_to_ai", 12)))
    chars = int(duration_s / 60 * 150 * 6)  # ~150 palabras/min × ~6 caracteres
    return _estimate(s, provider, mode, duration_s, chars, n_frames)


@app.get("/api/videos/{vid}/estimate")
def estimate(vid: str, provider: str, mode: str = "transcript+frames"):
    d = _dir(vid)
    s = load_settings()
    meta = read_json(d / "meta.json", {})
    turns = read_json(d / "turns.json", [])
    frames = read_json(d / "frames.json", [])
    chars = sum(len(t.get("text", "")) + 30 for t in turns)
    n_frames = min(len(frames), int(s.get("max_frames_to_ai", 12)))
    return _estimate(s, provider, mode, meta.get("duration_s", 0), chars, n_frames)


def _estimate(s: dict, provider: str, mode: str, duration_s: float, chars: int, n_frames: int):
    meta = {"duration_s": duration_s}
    user_prices = s["pricing"].get(provider, {})
    if provider not in ("mock", "ollama") and user_prices.get("in") is None:
        # precios con fuente y fecha del paquete de proveedores (prices.yaml); el usuario puede pisarlos en Ajustes
        try:
            from logos_providers import costs
            from logos_providers import PROVIDERS
            cls = PROVIDERS[provider]
            mod = __import__(cls.__module__, fromlist=["DEFAULT_MODEL"])
            model = s.get("models", {}).get(provider) or getattr(mod, "DEFAULT_MODEL", "")
            est = costs.estimate(provider, model, duration_s=meta.get("duration_s", 0), mode=mode, n_frames=n_frames)
            return {**est, "model": model, "prices_known": est.get("usd") is not None,
                    "source": "prices.yaml (logos-providers)", "note": "approximate, verify it"}
        except Exception as e:  # sin paquete o modelo sin precio: fórmula propia
            pass
    return an.estimate_cost(meta.get("duration_s", 0), chars, n_frames, user_prices, mode)


# ---------------------------------------------------------------- ajustes y proveedores
@app.get("/api/settings")
def get_settings():
    return public_settings(load_settings())


@app.put("/api/settings")
async def put_settings(request: Request):
    patch = await request.json()
    if not isinstance(patch, dict):
        raise HTTPException(400)
    return save_settings(patch)


@app.get("/api/providers")
def providers():
    s = load_settings()
    out = registry.describe(s)
    for p in out:
        if p["name"] == "ollama" and p["available"]:
            prov = registry.get("ollama", s)
            p["models"] = prov.models()
    return out


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    return JSONResponse({"detail": "Internal error: " + type(exc).__name__}, status_code=500)
