"""Pipeline por etapas con caché en disco: data/<id>/.

Cada etapa escribe su archivo y, si ya existe, se salta (re-ejecutar = borrar el archivo o
`force`). Las etapas pesadas (Whisper, pyannote) corren en un subproceso que termina y libera
la RAM. Una sola cola con un solo trabajador: nunca dos cosas pesadas a la vez (Mac de 16 GB).
"""
from __future__ import annotations

import json
import os
import queue
import re
import shutil
import signal
import subprocess
import threading
import time
import traceback
import uuid
from pathlib import Path
from typing import Callable, Optional

from .. import signals as sig
from ..config import DATA_DIR, ROOT, VENV_PY, load_settings
from . import nonverbal

STAGES = [
    ("ingest", "Import video"),
    ("proxy", "Prepare video for the browser"),
    ("audio", "Extract audio"),
    ("transcript", "Transcribe (Whisper)"),
    ("diarize", "Separate speakers"),
    ("turns", "Turns and measured signals"),
    ("frames", "Sample frames"),
    ("nonverbal", "Non-verbal signals"),
    ("analysis", "AI analysis"),
]
STAGE_IDS = [s for s, _ in STAGES]
MEDIA_EXT = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".mp3", ".m4a", ".wav", ".ogg", ".flac", ".aac"}
_SOURCE_RE = re.compile(r"^source\.[A-Za-z0-9]+$")  # source.mp4 sí; source.f137.mp4, source.mp4.part no
CANCELLED_MSG = "Cancelled by the user."


class Cancelled(Exception):
    pass


def find_source(d: Path) -> Optional[Path]:
    """El archivo de origen ya completo. Excluye restos de yt-dlp (.part, .ytdl, .fNNN.ext, .temp)."""
    for f in sorted(d.glob("source.*")):
        if f.is_file() and _SOURCE_RE.match(f.name) and f.suffix.lower() in MEDIA_EXT:
            return f
    return None


def _tail(err: str, n: int = 3) -> str:
    lines = [ln.strip() for ln in (err or "").splitlines() if ln.strip()]
    return " | ".join(lines[-n:])[:400]


_YTDLP_HINTS = [
    ("unsupported url", "that page is not a supported video"),
    ("video unavailable", "the video is unavailable (deleted or blocked)"),
    ("private video", "the video is private"),
    ("sign in to confirm your age", "the video requires signing in (age restriction)"),
    ("sign in to confirm", "YouTube requires signing in (anti-bot check); try again later or upload the file"),
    ("members-only", "the video is members-only"),
    ("http error 403", "the server refused the download (403)"),
    ("http error 404", "not found (404)"),
    ("unable to download webpage", "could not open the page (no internet?)"),
    ("getaddrinfo failed", "no internet connection"),
    ("nodename nor servname", "no internet connection"),
    ("is live", "it is a live stream; wait until it ends"),
]
_FFMPEG_HINTS = [
    ("invalid data found when processing input", "the file is not a valid video/audio file or it is corrupted"),
    ("no such file or directory", "the file was not found"),
    ("does not contain any stream", "the file has no audio or video tracks"),
    ("matches no streams", "the file lacks the required track (no audio?)"),
    ("moov atom not found", "the file is incomplete (the upload or download was cut off)"),
    ("no space left on device", "the disk is full"),
]


def friendly_error(tool: str, err: str, rc: Optional[int] = None) -> str:
    """Mensaje en inglés para la UI, con la causa original al final (recortada)."""
    low = (err or "").lower()
    hints = _YTDLP_HINTS if tool == "yt-dlp" else _FFMPEG_HINTS if tool in ("ffmpeg", "ffprobe") else []
    hint = next((h for k, h in hints if k in low), "")
    if tool == "yt-dlp":
        errs = [ln.strip() for ln in (err or "").splitlines() if ln.strip().startswith("ERROR")]
        detail = (errs[-1] if errs else _tail(err))[:300]
    else:
        detail = _tail(err)
    head = {"yt-dlp": "Could not download the video", "ffmpeg": "ffmpeg could not process the file",
            "ffprobe": "Could not read the file"}.get(tool, f"{tool} failed")
    msg = head + (f": {hint}" if hint else "")
    if detail:
        msg += f". Details: {detail}"
    elif rc is not None:
        msg += f" (exit code {rc})"
    return msg

def vdir(vid: str) -> Path:
    if not vid or not all(c.isalnum() or c in "-_" for c in vid):
        raise ValueError("invalid id")
    return DATA_DIR / vid


def read_json(p: Path, default=None):
    """Lee JSON; ante archivo ausente, ruta que no es carpeta (.DS_Store) o JSON roto devuelve `default`."""
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def write_json(p: Path, data) -> None:
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1))
    tmp.replace(p)


def new_video(title: str, source: dict, options: Optional[dict] = None) -> str:
    vid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
    d = vdir(vid)
    d.mkdir(parents=True)
    write_json(d / "meta.json", {"id": vid, "title": title, "source": source, "created": time.time(),
                                 "speakers": {}, "options": options or {}})
    write_json(d / "status.json", {"state": "en_cola", "stages": {s: {"state": "pendiente"} for s in STAGE_IDS}})
    return vid


def ffprobe_duration(path: Path) -> float:
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise RuntimeError(friendly_error("ffprobe", r.stderr, r.returncode)) from None


def has_video_stream(path: Path) -> bool:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=codec_type",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout
    return "video" in out


class Job:
    def __init__(self, vid: str, only: Optional[list[str]] = None, force: Optional[list[str]] = None,
                 provider: Optional[str] = None, model: Optional[str] = None, mode: Optional[str] = None):
        self.vid, self.only, self.force = vid, only, set(force or [])
        self.provider, self.model, self.mode = provider, model, mode
        self.cancelled = False
        self.dropped = False  # sacado de la cola (cancelado/borrado): se descarta al llegar su turno


class Runner:
    SUB_TIMEOUT = 6 * 3600  # tope por subproceso pesado; al vencer se mata TODO su grupo

    def __init__(self, start: bool = True):
        self.q: "queue.Queue[Job]" = queue.Queue()
        self.listeners: dict[str, list[Callable[[dict], None]]] = {}
        self.lock = threading.Lock()       # status.json
        self.qlock = threading.Lock()      # cola + current (borrar/cancelar vs. tomar el siguiente)
        self.current: Optional[str] = None
        self.job: Optional[Job] = None
        self.proc: Optional[subprocess.Popen] = None
        if start:
            threading.Thread(target=self._loop, daemon=True, name="logos-runner").start()

    # ---------- estado / eventos
    def status(self, vid: str) -> dict:
        return read_json(vdir(vid) / "status.json", {})

    def _set(self, vid: str, stage: Optional[str] = None, **kw) -> None:
        with self.lock:
            p = vdir(vid) / "status.json"
            if not p.parent.is_dir():  # el video se borró: no hay dónde escribir
                return
            st = read_json(p, {"stages": {}})
            st.setdefault("stages", {})
            if stage:
                st["stages"].setdefault(stage, {}).update(kw)
                if kw.get("state") == "en_curso":
                    st["current"] = stage
            else:
                st.update(kw)
            st["updated"] = time.time()
            write_json(p, st)
        for fn in list(self.listeners.get(vid, [])):
            try:
                fn(st)
            except Exception:
                pass

    def subscribe(self, vid: str, fn) -> None:
        self.listeners.setdefault(vid, []).append(fn)

    def unsubscribe(self, vid: str, fn) -> None:
        if fn in self.listeners.get(vid, []):
            self.listeners[vid].remove(fn)

    def enqueue(self, job: Job) -> None:
        with self.qlock:
            self._set(job.vid, state="en_cola", error=None, cancelled=None)
            self.q.put(job)

    def queued(self, vid: str) -> int:
        with self.q.mutex:
            return sum(1 for j in self.q.queue if j.vid == vid and not j.dropped)

    def dequeue(self, vid: str) -> int:
        """Saca de la cola los jobs pendientes de `vid` (se descartan al llegar su turno). Llamar con qlock."""
        n = 0
        with self.q.mutex:
            for j in self.q.queue:
                if j.vid == vid and not j.dropped:
                    j.dropped, n = True, n + 1
        return n

    def cancel(self, vid: Optional[str] = None) -> Optional[str]:
        """Cancela `vid` (o lo que esté corriendo si vid es None). Devuelve 'en_cola', 'procesando' o None."""
        with self.qlock:
            was = None
            if vid is None or self.current == vid:
                if self.job is not None:
                    self.job.cancelled = True
                    self._kill_proc()
                    was = "procesando"
                vid = vid or (self.job.vid if self.job else None)
            if vid and self.dequeue(vid):
                was = was or "en_cola"
                if self.current != vid:
                    self._set(vid, state="error", error=CANCELLED_MSG, cancelled=True, current=None)
            return was

    def delete(self, vid: str) -> None:
        """Borra el video. Si está en cola lo saca; si se está procesando, ValueError (cancelar primero)."""
        with self.qlock:
            if self.current == vid:
                raise ValueError("It is being processed: cancel it first.")
            self.dequeue(vid)
            with self.lock:
                shutil.rmtree(vdir(vid), ignore_errors=True)
            self.listeners.pop(vid, None)

    # ---------- bucle
    def _next(self) -> Optional[Job]:
        job = self.q.get()
        with self.qlock:
            if job.dropped:
                return None
            try:
                exists = vdir(job.vid).is_dir()
            except ValueError:
                exists = False
            if not exists:  # se borró mientras esperaba
                return None
            self.current, self.job = job.vid, job
            return job

    def _loop(self):
        while True:
            try:
                job = self._next()
                if job is None:
                    continue
                try:
                    self._run(job)
                except Cancelled:
                    self._safe_set(job.vid, state="error", error=CANCELLED_MSG, cancelled=True, current=None)
                except Exception as e:  # el error queda visible en la UI
                    traceback.print_exc()
                    self._safe_set(job.vid, state="error", error=str(e)[:500])
                finally:
                    with self.qlock:
                        self.current, self.job = None, None
            except Exception:  # nada debe matar el hilo de la cola
                traceback.print_exc()
                time.sleep(0.5)

    def _safe_set(self, vid: str, stage: Optional[str] = None, **kw) -> None:
        try:
            self._set(vid, stage, **kw)
        except Exception:
            traceback.print_exc()

    @staticmethod
    def _clean_tmp(d: Path) -> None:
        """Restos de una corrida cortada (worker muerto, API apagada): *.tmp.json, video.tmp.mp4, ..."""
        for f in d.glob("*.tmp.*"):
            try:
                f.unlink()
            except OSError:
                pass

    def _run(self, job: Job):
        d = vdir(job.vid)
        settings = load_settings()
        self._clean_tmp(d)
        self._set(job.vid, state="procesando", error=None, cancelled=None)
        for stage in STAGE_IDS:
            if job.only and stage not in job.only:
                continue
            if job.cancelled:
                raise Cancelled()
            fn = getattr(self, f"stage_{stage}")
            if stage in job.force:
                self._clear(d, stage)
            self._set(job.vid, stage, state="en_curso", started=time.time(), detail=None)
            t0 = time.time()
            try:
                detail = fn(d, settings, job) or None
                if job.cancelled:
                    raise Cancelled()
            except Cancelled:
                self._set(job.vid, stage, state="error", error=CANCELLED_MSG, seconds=round(time.time() - t0, 1))
                raise
            except Exception as e:
                if job.cancelled:
                    self._set(job.vid, stage, state="error", error=CANCELLED_MSG, seconds=round(time.time() - t0, 1))
                    raise Cancelled() from e
                self._set(job.vid, stage, state="error", error=str(e)[:500], seconds=round(time.time() - t0, 1))
                raise
            self._set(job.vid, stage, state="hecho", seconds=round(time.time() - t0, 1), detail=detail)
        self._set(job.vid, state="listo", current=None)

    CACHE_FILES = {
        "proxy": ["video.mp4"], "audio": ["audio.wav"], "transcript": ["transcript.json"],
        "diarize": ["diarization.json"], "turns": ["turns.json", "signals_audio.json"],
        "frames": ["frames.json"], "nonverbal": ["signals_nonverbal.json"], "analysis": [],
    }

    @staticmethod
    def _opt(d: Path, s: dict, key: str, default=None):
        """Opción por video (meta.options) con prioridad sobre el ajuste global."""
        opts = (read_json(d / "meta.json", {}) or {}).get("options") or {}
        return opts.get(key, s.get(key, default))

    def _clear(self, d: Path, stage: str):
        for f in self.CACHE_FILES.get(stage, []):
            (d / f).unlink(missing_ok=True)
        if stage == "frames":
            shutil.rmtree(d / "frames", ignore_errors=True)

    # ---------- subprocesos
    def _kill_proc(self, sig_: int = signal.SIGTERM) -> None:
        p = self.proc
        if p is None or p.poll() is not None:
            return
        try:
            os.killpg(p.pid, sig_)  # el grupo entero: worker + sus hijos (ffmpeg, etc.)
        except (ProcessLookupError, PermissionError):
            pass
        if sig_ != signal.SIGKILL:
            def _hard():
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError):
                        pass
            threading.Thread(target=_hard, daemon=True).start()

    def _exec(self, cmd: list[str], tool: str, timeout: Optional[float] = None, cwd=None, env=None,
              guard: bool = False, job: Optional[Job] = None) -> subprocess.CompletedProcess:
        """Corre un subproceso en su PROPIO grupo (start_new_session) para poder matar el árbol entero
        al cancelar o al vencer el timeout. Con guard=True le pasa un pipe: si la API muere, el worker
        lo nota (EOF) y se mata solo (ver workers/_guard.py)."""
        if job is not None and job.cancelled:
            raise Cancelled()
        timeout = timeout or self.SUB_TIMEOUT
        env = dict(env or os.environ)
        fds: tuple = ()
        r = w = None
        if guard:
            r, w = os.pipe()
            env["LOGOS_PARENT_FD"], env["LOGOS_PARENT_PID"] = str(r), str(os.getpid())
            fds = (r,)
        try:
            p = subprocess.Popen(cmd, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 text=True, errors="replace", start_new_session=True, pass_fds=fds)
        except FileNotFoundError:
            if w is not None:
                os.close(w)
                w = None
            raise RuntimeError(f"Program '{cmd[0]}' was not found. Is it installed? (see the README)") from None
        finally:
            if r is not None:
                os.close(r)  # el hijo tiene su copia; el padre solo guarda el extremo de escritura
                r = None
        self.proc = p
        try:
            try:
                out, err = p.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                self._kill_proc(signal.SIGKILL)
                p.communicate()
                raise RuntimeError(f"{tool}: exceeded the time limit ({timeout / 3600:.1f} h); it was stopped.") from None
        finally:
            self.proc = None
            if w is not None:
                os.close(w)
        if job is not None and job.cancelled:
            raise Cancelled()
        if p.returncode != 0:
            if p.returncode < 0 and not err.strip():
                raise RuntimeError(f"{tool}: the process was terminated by signal {-p.returncode}.")
            raise RuntimeError(friendly_error(tool, err, p.returncode))
        return subprocess.CompletedProcess(cmd, p.returncode, out, err)

    def _sub(self, args: list[str], timeout: Optional[float] = None, job: Optional[Job] = None):
        # PYTHONPATH: backend + el entorno heredado (paquetes hermanos instalados fuera del venv)
        pp = os.pathsep.join(x for x in (str(ROOT / "backend"), os.environ.get("PYTHONPATH", "")) if x)
        env = {**os.environ, "PYTHONPATH": pp, "HF_HUB_OFFLINE": "1"}
        worker = args[0].rsplit(".", 1)[-1]
        self._exec([str(VENV_PY), "-m", *args], f"worker {worker}", timeout=timeout, cwd=ROOT / "backend",
                   env=env, guard=True, job=job)

    @staticmethod
    def _hint_args(d: Path) -> list[str]:
        """Título del video como pista de vocabulario para Whisper (nombres propios: "Arun Ra" -> "Aron Ra").
        No si el título es todavía la URL."""
        t = title_hint(read_json(d / "meta.json", {}) or {})
        return [f"--hint={t}"] if t else []  # un solo argumento: un título que empieza con "-" no rompe argparse

    def _ff(self, cmd: list[str], job: Optional[Job] = None, timeout: float = 3 * 3600):
        return self._exec(cmd, "ffmpeg", timeout=timeout, job=job)

    # ---------- etapas
    def stage_ingest(self, d: Path, s: dict, job: Job):
        src = find_source(d)
        if src:
            return {"archivo": src.name}
        meta = read_json(d / "meta.json")
        url = meta["source"].get("url")
        if not url:
            raise RuntimeError("there is no source file")
        if not url.startswith(("https://", "http://")):
            raise RuntimeError("invalid URL")
        ytdlp = VENV_PY.parent / "yt-dlp"
        self._exec([str(ytdlp), "-f", "bv*[height<=720]+ba/b[height<=720]/b", "--no-playlist",
                    "--merge-output-format", "mp4",
                    "-o", str(d / "source.%(ext)s"), "--print-to-file", "%(title)s", str(d / "yt_title.txt"),
                    "--", url], "yt-dlp", timeout=3600, job=job)
        t = (d / "yt_title.txt").read_text().strip() if (d / "yt_title.txt").exists() else ""
        if t:
            meta["title"] = t
            write_json(d / "meta.json", meta)
        src = find_source(d)
        if not src:
            raise RuntimeError("yt-dlp finished but left no complete video file (only parts). Retry.")
        return {"archivo": src.name}

    def stage_proxy(self, d: Path, s: dict, job: Job):
        out = d / "video.mp4"
        src = find_source(d)
        if src is None:
            raise RuntimeError("There is no complete source file. Upload the video again.")
        if not out.exists():
            tmp = d / "video.tmp.mp4"
            if has_video_stream(src):
                cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?",
                       "-vf", "scale='min(1280,iw)':-2", "-c:v", "h264_videotoolbox", "-b:v", "2500k",
                       "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(tmp)]
                try:
                    self._ff(cmd, job)
                except Cancelled:
                    raise
                except RuntimeError:  # sin VideoToolbox (Linux): libx264
                    cmd[cmd.index("h264_videotoolbox")] = "libx264"
                    cmd[cmd.index("-b:v"):cmd.index("-b:v") + 2] = ["-crf", "23", "-preset", "veryfast"]
                    self._ff(cmd, job)
            else:  # solo audio: video negro para que el reproductor funcione igual
                self._ff(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x0d1017:s=640x360:r=5",
                          "-i", str(src), "-shortest", "-c:v", "libx264", "-c:a", "aac",
                          "-movflags", "+faststart", str(tmp)], job)
            tmp.replace(out)
        dur = ffprobe_duration(out)
        meta = read_json(d / "meta.json")
        meta["duration_s"] = round(dur, 2)
        meta["has_video"] = has_video_stream(src)
        write_json(d / "meta.json", meta)
        return {"duración_s": round(dur, 1)}

    def stage_audio(self, d: Path, s: dict, job: Job):
        out = d / "audio.wav"
        if not out.exists():
            self._ff(["ffmpeg", "-y", "-v", "error", "-i", str(d / "video.mp4"), "-vn", "-ac", "1", "-ar", "16000",
                      "-c:a", "pcm_s16le", str(d / "audio.tmp.wav")], job)
            (d / "audio.tmp.wav").replace(out)
        return None

    def stage_transcript(self, d: Path, s: dict, job: Job):
        out = d / "transcript.json"
        if not out.exists():
            self._sub(["logos.workers.transcribe", str(d / "audio.wav"), str(d / "transcript.tmp.json"),
                       "--model", s.get("whisper_model", "large-v3"), "--lang", s.get("language", "auto"),
                       *self._hint_args(d)], job=job)
            (d / "transcript.tmp.json").replace(out)
        tr = read_json(out)
        return {"idioma": tr.get("language"), "segmentos": len(tr.get("segments", [])), "motor": tr.get("engine")}

    def stage_diarize(self, d: Path, s: dict, job: Job):
        out = d / "diarization.json"
        if not out.exists():
            self._sub(["logos.workers.diarize", str(d / "audio.wav"), str(d / "diarization.tmp.json"),
                       "--speakers", str(speakers_option(self._opt(d, s, "num_speakers", 0)))], job=job)
            (d / "diarization.tmp.json").replace(out)
        di = read_json(out)
        return {"hablantes": len({x["label"] for x in di["segments"]})}

    def stage_turns(self, d: Path, s: dict, job: Job):
        tr = read_json(d / "transcript.json")
        di = read_json(d / "diarization.json")
        meta = read_json(d / "meta.json")
        words = [w for seg in tr["segments"] for w in seg["words"]]
        audio, turns = sig.audio_signals(words, di["segments"], tr.get("language") or "es", meta.get("duration_s", 0))
        write_json(d / "turns.json", turns)
        write_json(d / "signals_audio.json", audio)
        # hablantes: conservar nombres que el usuario ya puso
        spk = meta.get("speakers") or {}
        for i, sid in enumerate(audio["speakers"]):
            spk.setdefault(sid, {"label": f"Speaker {i + 1}", "name": "", "worldview": "", "color": i})
        meta["speakers"] = spk
        meta["language"] = tr.get("language")
        write_json(d / "meta.json", meta)
        return {"turnos": len(turns), "interrupciones": len(audio["interruptions"])}

    def stage_frames(self, d: Path, s: dict, job: Job):
        out = d / "frames.json"
        if out.exists():
            return {"fotogramas": len(read_json(out, []))}
        meta = read_json(d / "meta.json")
        fdir = d / "frames"
        fdir.mkdir(exist_ok=True)
        if meta.get("has_video", True):
            iv = float(s.get("frame_interval_s", 2.0))
            self._ff(["ffmpeg", "-y", "-v", "error", "-i", str(d / "video.mp4"), "-vf",
                      f"fps=1/{iv},scale=640:-2", "-q:v", "4", str(fdir / "f_%05d.jpg")], job)
            files = sorted(fdir.glob("f_*.jpg"))
            # filtro fps (round=near): el fotograma n de salida tiene pts n*iv
            frames = [{"t": round(i * iv, 2), "file": f.name} for i, f in enumerate(files)]
        else:
            frames = []
        write_json(out, frames)
        return {"fotogramas": len(frames)}

    def stage_nonverbal(self, d: Path, s: dict, job: Job):
        out = d / "signals_nonverbal.json"
        if not out.exists():
            meta = read_json(d / "meta.json")
            if not nonverbal.available():
                res = nonverbal.empty("The non-verbal module (logos_nonverbal) is not installed.")
            elif not meta.get("has_video", True):
                res = nonverbal.empty("The file has no video track.")
            else:
                pm = meta.get("person_map") or {}
                args = ["logos.workers.nonverbal", str(d / "video.mp4"), str(d / "turns.json"), str(d / "nv.tmp.json"),
                        "--fps", str(float(s.get("nonverbal_fps", 5.0)))]
                if pm:
                    args += ["--map", json.dumps(pm)]
                self._sub(args, job=job)
                (d / "nv.tmp.json").replace(out)
                res = None
            if res is not None:
                write_json(out, res)
        r = read_json(out, {})
        return {"estado": r.get("status"), "personas": len(r.get("personas") or {})}

    def stage_analysis(self, d: Path, s: dict, job: Job):
        from ..analysis import run_analysis
        provider = job.provider or self._opt(d, s, "provider", "ollama")
        return run_analysis(d, s, provider, job.model, job.mode)



def title_hint(meta: dict) -> str:
    """Título útil como pista de nombres propios, o "" (vacío, URL o nombre de archivo genérico)."""
    t = " ".join(str(meta.get("title") or "").split())
    if not t or re.match(r"^(https?://|www\.)", t, re.I) or not re.search(r"[A-Za-zÀ-ÿ]{3,}", t):
        return ""
    return t[:200]


def speakers_option(v) -> int:
    """num_speakers: 0/None/'auto' = que pyannote estime (entre 2 y 6); 1..6 = forzar ese número."""
    try:
        n = int(v or 0)
    except (TypeError, ValueError):
        return 0
    return max(0, min(6, n))


RUNNER: Optional[Runner] = None


def runner() -> Runner:
    global RUNNER
    if RUNNER is None:
        RUNNER = Runner()
    return RUNNER
