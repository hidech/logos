"""Orquestación: frames -> detección -> pistas -> señales por persona -> dict JSON."""
from __future__ import annotations

import math
import re
import shutil
import subprocess
import tempfile
import time
import warnings
from pathlib import Path

import numpy as np

from . import signals as S
from .tracking import detect_cuts, track_faces

VERSION = "0.1.0"
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
MIN_TRACK_FRAC = 0.05      # pistas con < 5 % de los frames (y < 3 frames) se descartan como ruido

DEFINICIONES = {
    "energia_movimiento": "median speed of visible shoulders/elbows/wrists, in shoulder widths per second",
    "movimiento_cabeza": "median angular speed of the head (yaw+pitch), degrees per second",
    "manos_visibles_pct": "% of frames with at least one visible wrist (out of frames with visible shoulders)",
    "manos_en_zona_de_gesto_pct": "% of frames with a wrist above shoulder height + 1.2 shoulder widths",
    "gestos_por_min": "wrist speed peaks >= 1.5 shoulder widths/s, per minute (requires fps >= 4)",
    "asentimientos_por_min": "vertical head oscillations (>=2 swings of >=4°) per minute (requires fps >= 5)",
    "negaciones_por_min": "horizontal head oscillations (>=2 swings of >=4°) per minute (requires fps >= 5)",
    "contacto_visual_aprox_pct": "% of frames with the head facing forward (|yaw|<=20°, pitch -25..20°) and eyes not averted; NOT true gaze",
    "apertura_postural": "median horizontal distance between wrists / shoulder width (only with both wrists visible)",
    "brazos_cruzados_pct": "% of frames (with both wrists visible) with wrists crossed at torso height",
    "expresividad_facial": "mean temporal standard deviation of 19 non-mouth blendshapes (brows, cheeks, smile...)",
    "activacion_facial_media": "per-frame mean of those 19 blendshapes",
    "sonrisa_pct": "% of frames with mean(mouthSmileLeft, mouthSmileRight) >= 0.4",
    "boca_abierta_media": "mean jawOpen (rises while speaking; NOT an emotion)",
}


def _natural_key(p: Path):
    return [int(s) if s.isdigit() else s.lower() for s in re.split(r"(\d+)", p.name)]


def list_frames(frames_dir: str) -> list[Path]:
    d = Path(frames_dir)
    if not d.is_dir():
        raise NotADirectoryError(frames_dir)
    return sorted((p for p in d.iterdir() if p.suffix.lower() in IMG_EXT and p.is_file()), key=_natural_key)


def _clean(x):
    """Convierte a tipos JSON puros; NaN/inf -> None; floats redondeados."""
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        x = float(x)
        return round(x, 4) if math.isfinite(x) else None
    return x


def _med(v):
    v = [x for x in v if x is not None and math.isfinite(x)]
    return float(np.median(v)) if v else None


def _mean(v):
    v = [x for x in v if x is not None and math.isfinite(x)]
    return float(np.mean(v)) if v else None


def _pct(flags):
    flags = [f for f in flags if f is not None]
    return 100.0 * sum(bool(f) for f in flags) / len(flags) if flags else None


# ---------------------------------------------------------------- análisis

def run_detection(paths: list[Path], detector) -> tuple[list, float]:
    import cv2
    dets = []
    t0 = time.perf_counter()
    for p in paths:
        bgr = cv2.imread(str(p))
        if bgr is None:
            dets.append(None)
            continue
        dets.append(detector.detect(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)))
    return dets, time.perf_counter() - t0


def build_result(dets: list, fps: float, speakers_turns=None, speaker_map: dict | None = None,
                 elapsed: float | None = None, config: dict | None = None) -> dict:
    """Parte pura del análisis (sin MediaPipe): recibe las detecciones por frame."""
    fps = float(fps)
    if fps <= 0:
        raise ValueError("fps must be > 0")
    dt = 1.0 / fps
    n = len(dets)
    times = [i * dt for i in range(n)]
    warnings: list[str] = []

    cuts = detect_cuts([d.hist if d is not None else None for d in dets])
    faces_per_frame = [d.faces if d is not None else [] for d in dets]
    w = next((d.width for d in dets if d is not None), 16)
    h = next((d.height for d in dets if d is not None), 9)
    ids, tracks = track_faces(faces_per_frame, cuts, aspect=w / h if h else 16 / 9)

    # filas por pista: (i, face)
    rows: dict[int, list] = {}
    for i, (faces, row_ids) in enumerate(zip(faces_per_frame, ids)):
        for f, tid in zip(faces, row_ids):
            rows.setdefault(tid, []).append((i, f))
    min_frames = max(3, int(math.ceil(MIN_TRACK_FRAC * n)))
    kept = {tid: r for tid, r in rows.items() if len(r) >= min_frames}
    dropped = len(rows) - len(kept)
    if dropped:
        warnings.append(f"{dropped} face track(s) dropped for appearing in < {min_frames} frames "
                        "(audience, thumbnails, false positives)")

    # nombres estables: P1, P2... por posición media (izq->der, arriba->abajo)
    def _pos(r):
        return (round(float(np.mean([f.center[0] for _, f in r])), 3), round(float(np.mean([f.center[1] for _, f in r])), 3))

    def _order_key(tid):   # celdas gruesas (10 % del frame) para que el orden no salte por centésimas
        x, y = _pos(kept[tid])
        return (round(x * 10), round(y * 10), x, y)
    order = sorted(kept, key=_order_key)
    pfs = {tid: _per_frame(kept[tid], times, cuts, dt, w, h) for tid in order}
    static_tids = [tid for tid in order if _static_suspect(pfs[tid])]
    live = [tid for tid in order if tid not in static_tids]
    names = {tid: f"P{k + 1}" for k, tid in enumerate(live)}
    static = {f"E{k + 1}": {"frames": len(pfs[tid]), "posicion_media": list(_pos(kept[tid])),
                            "motivo": "the face barely moves (photo, thumbnail or poster); excluded from personas",
                            "resumen": _summary(pfs[tid], _events(pfs[tid], fps), fps, dt)}
              for k, tid in enumerate(static_tids)}

    unavailable = {}
    if fps < S.MIN_FPS_NODS:
        msg = f"requires fps >= {S.MIN_FPS_NODS:g} (got {fps:g}); use analyze_video(..., fps=10) or --video"
        unavailable["asentimientos_por_min"] = msg
        unavailable["negaciones_por_min"] = msg
    if fps < S.MIN_FPS_GESTURES:
        unavailable["gestos_por_min"] = f"requires fps >= {S.MIN_FPS_GESTURES:g} (got {fps:g})"
    if fps < S.MIN_FPS_VELOCITY:
        warnings.append(f"at fps {fps:g}, energia_movimiento and movimiento_cabeza measure displacement between "
                        f"samples {dt:g} s apart, not the true speed of the gesture")

    persons = {}
    per_frame_all = {}
    for tid in live:
        pid = names[tid]
        pf = pfs[tid]
        events = _events(pf, fps)
        p = {
            "frames": len(pf),
            "presencia_pct": 100.0 * len(pf) / n if n else 0.0,
            "posicion_media": list(_pos(kept[tid])),
            "re_enlaces_tras_corte": tracks[tid]["relinks"],
            "resumen": _summary(pf, events, fps, dt),
            "cobertura": _coverage(pf),
            "serie": _series(pf),
        }
        if p["resumen"].get("temblor_deteccion_grados") and p["resumen"]["temblor_deteccion_grados"] > MAX_JITTER_DEG:
            warnings.append(f"{pid}: unstable face detection (jitter {p['resumen']['temblor_deteccion_grados']:.1f}°); "
                            "nods/head shakes voided and movimiento_cabeza/expresividad unreliable")
        if tracks[tid]["relinks"]:
            warnings.append(f"{pid}: re-linked {tracks[tid]['relinks']} time(s) after a shot cut by position only; "
                            "if the show alternates camera angles, identities may be mixed up")
        persons[pid] = p
        per_frame_all[pid] = pf

    hablantes = {}
    turns = S.normalize_turns(speakers_turns)
    if turns:
        if speaker_map:
            hablantes = {str(k): {"persona": v, "metodo": "given by the user"} for k, v in speaker_map.items()}
        else:
            hablantes = S.map_speakers(turns, {pid: [(r["t"], r["jaw"]) for r in pf]
                                               for pid, pf in per_frame_all.items()})
            if not hablantes:
                warnings.append("could not match any speaker to a person (too few frames or weak mouth signal)")
        spk_of = {v["persona"]: k for k, v in hablantes.items()}
        for pid, pf in per_frame_all.items():
            spk = spk_of.get(pid)
            if spk is None:
                continue
            talk = [r for r in pf if S.active_speaker(turns, r["t"]) == spk]
            listen = [r for r in pf if S.active_speaker(turns, r["t"]) not in (None, spk)]
            ev = _events(per_frame_all[pid], fps)
            persons[pid]["hablante"] = spk
            persons[pid]["al_hablar"] = _summary(talk, ev, fps, dt)
            persons[pid]["al_escuchar"] = _summary(listen, ev, fps, dt)

    cut_times = [times[i] for i, c in enumerate(cuts) if c and i > 0]
    out = {
        "version": VERSION,
        "fps": fps,
        "n_frames": n,
        "duracion_s": n * dt,
        "frames_ilegibles": sum(1 for d in dets if d is None),
        "tomas": {"n_cortes": len(cut_times), "cortes_t": cut_times},
        "personas": persons,
        "imagenes_estaticas": static,
        "hablantes": hablantes,
        "senales_no_disponibles": unavailable,
        "advertencias": warnings,
        "definiciones": DEFINICIONES,
        "aviso": "Measured physical signals, not emotions or intentions. Inferring inner states from "
                 "body language has weak scientific support.",
    }
    if elapsed is not None:
        out["rendimiento"] = {"segundos": elapsed, "frames_por_segundo": (n / elapsed) if elapsed > 0 else None,
                              "config": config or {}}
    return _clean(out)


MAX_JITTER_DEG = 1.0   # temblor mediano por encima del cual asentir/negar se anulan (calibrado en 1 clip)
SMOOTH_MIN_FPS = 4.0   # a partir de aquí se filtra el temblor del detector (mediana de 3 frames)


def _med3(arr: np.ndarray) -> np.ndarray:
    """Mediana móvil de 3 a lo largo del eje 0 (los extremos quedan igual). Ignora NaN."""
    out = arr.copy()
    if len(arr) >= 3:
        stack = np.stack([arr[:-2], arr[1:-1], arr[2:]])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)   # columnas todo-NaN (punto no visible)
            m = np.nanmedian(stack, axis=0)
        out[1:-1] = np.where(np.isfinite(m), m, arr[1:-1])
    return out


def _per_frame(rows, times, cuts, dt, w, h) -> list[dict]:
    """Una fila por frame donde aparece la persona. Las velocidades se calculan respecto del
    frame previo SOLO si ese previo es el inmediato anterior y no hubo corte de toma; a
    fps >= 4 se suaviza antes con mediana de 3 frames (el detector tiembla 1-3° por frame)."""
    out, prev_i = [], None
    for i, f in rows:
        pose = S.pose_features(f.pose.lm if f.pose is not None else None, w, h)
        r = {"i": i, "t": times[i], "yaw": f.yaw, "pitch": f.pitch, "blend": f.blend,
             "jaw": f.blend.get("jawOpen", float("nan")) if f.blend else float("nan"),
             "smile": S.smile_score(f.blend), "expr": S.expr_activation(f.blend),
             "gaze": S.eye_contact(f.yaw, f.pitch, f.blend) if f.blend else None,
             "center": f.center, "fw": f.width,
             "sw": pose["sw"], "hands_visible": pose["hands_visible"], "hands_active": pose["hands_active"],
             "openness": pose["openness"], "crossed": pose["crossed"],
             "body_speed": None, "head_speed": None, "wrist_speed": None,
             "contig": prev_i == i - 1 and not cuts[i],
             "_pts": pose["pts"], "_valid": pose["valid"]}
        if f.hands is not None:
            r["hands_detected"] = f.hands
        out.append(r)
        prev_i = i
    smooth = (1.0 / dt) >= SMOOTH_MIN_FPS
    for seg in _segments(out):
        yaw = np.array([r["yaw"] for r in seg], float)
        pitch = np.array([r["pitch"] for r in seg], float)
        pts = np.array([r["_pts"] if r["_pts"] is not None else np.full((33, 2), np.nan) for r in seg])
        val = np.array([r["_valid"] if r["_valid"] is not None else np.zeros(33, bool) for r in seg])
        pts = np.where(val[..., None], pts, np.nan)
        if smooth:
            yaw, pitch, pts = _med3(yaw), _med3(pitch), _med3(pts)
        for k in range(1, len(seg)):
            r = seg[k]
            d_ang = math.hypot(yaw[k] - yaw[k - 1], pitch[k] - pitch[k - 1])
            r["head_speed"] = d_ang / dt if math.isfinite(d_ang) else None
            if r["sw"]:
                both = val[k] & val[k - 1]
                idx = [j for j in S.UPPER if both[j]]
                if idx:
                    disp = np.linalg.norm(pts[k, idx] - pts[k - 1, idx], axis=1)
                    if np.isfinite(disp).all():
                        r["body_speed"] = float(disp.mean() / r["sw"] / dt)
                widx = [j for j in (S.L_WR, S.R_WR) if both[j]]
                if widx:
                    wd = np.linalg.norm(pts[k, widx] - pts[k - 1, widx], axis=1)
                    if np.isfinite(wd).all():
                        r["wrist_speed"] = float(wd.max() / r["sw"] / dt)
        if smooth:
            for k, r in enumerate(seg):
                r["yaw_s"], r["pitch_s"] = float(yaw[k]), float(pitch[k])
                if 0 < k < len(seg) - 1:   # temblor = lo que quitó la mediana (ruido del detector)
                    r["jitter"] = math.hypot(r["yaw"] - yaw[k], r["pitch"] - pitch[k])
    return out


def _segments(pf):
    """Tramos continuos (frames consecutivos sin corte)."""
    seg = []
    for r in pf:
        if seg and not r["contig"]:
            yield seg
            seg = []
        seg.append(r)
    if seg:
        yield seg


def _events(pf, fps) -> dict:
    ev = {"nods": [], "shakes": [], "gestures": []}
    for seg in _segments(pf):
        t = [r["t"] for r in seg]
        if fps >= S.MIN_FPS_NODS and len(seg) >= 4:
            pitch = [r.get("pitch_s", r["pitch"]) for r in seg]
            yaw = [r.get("yaw_s", r["yaw"]) for r in seg]
            ev["nods"] += S.oscillation_events(t, pitch, yaw)
            ev["shakes"] += S.oscillation_events(t, yaw, pitch)
        if fps >= S.MIN_FPS_GESTURES and len(seg) >= 3:
            v = [r["wrist_speed"] if r["wrist_speed"] is not None else float("nan") for r in seg]
            ev["gestures"] += S.speed_peaks(t, v)
    return ev


def _summary(pf, ev, fps, dt) -> dict:
    if not pf:
        return {"frames": 0}
    tset = {round(r["t"], 6) for r in pf}
    observed_min = sum(1 for r in pf if r["contig"]) * dt / 60.0

    def rate(key, min_fps):
        if fps < min_fps or observed_min <= 0:
            return None
        return sum(1 for e in ev[key] if round(e, 6) in tset) / observed_min

    jitter = _med([r.get("jitter") for r in pf])
    if jitter is not None and jitter > MAX_JITTER_DEG:
        # detección inestable: el temblor del detector basta para fabricar "asentimientos"
        ev = {**ev, "nods": [], "shakes": []}
        unstable = True
    else:
        unstable = False
    with_sh = [r for r in pf if r["sw"]]
    both = [r for r in with_sh if r["openness"] is not None]
    blends = [r["blend"] for r in pf if r["blend"]]
    expr = None
    if len(blends) >= 3:
        mat = np.array([[b.get(k, 0.0) for k in S.EXPR_BLENDS] for b in blends])
        expr = float(mat.std(axis=0).mean())
    return {
        "frames": len(pf),
        "energia_movimiento": _med([r["body_speed"] for r in pf]),
        "movimiento_cabeza": _med([r["head_speed"] for r in pf]),
        "manos_visibles_pct": _pct([(r["hands_visible"] or 0) > 0 for r in with_sh]),
        "manos_en_zona_de_gesto_pct": _pct([(r["hands_active"] or 0) > 0 for r in with_sh]),
        "gestos_por_min": rate("gestures", S.MIN_FPS_GESTURES),
        "asentimientos_por_min": None if unstable else rate("nods", S.MIN_FPS_NODS),
        "negaciones_por_min": None if unstable else rate("shakes", S.MIN_FPS_NODS),
        "contacto_visual_aprox_pct": _pct([r["gaze"] for r in pf]),
        "apertura_postural": _med([r["openness"] for r in both]),
        "brazos_cruzados_pct": _pct([r["crossed"] for r in both]),
        "expresividad_facial": expr,
        "activacion_facial_media": _mean([r["expr"] for r in pf]),
        "sonrisa_pct": _pct([r["smile"] >= S.SMILE_THR if math.isfinite(r["smile"]) else None for r in pf]),
        "boca_abierta_media": _mean([r["jaw"] for r in pf]),
        "temblor_deteccion_grados": _med([r.get("jitter") for r in pf]),
        "yaw_mediana": _med([r["yaw"] for r in pf]),
        "pitch_mediana": _med([r["pitch"] for r in pf]),
    }


def _coverage(pf) -> dict:
    n = len(pf) or 1
    return {
        "pose_hombros_pct": 100.0 * sum(1 for r in pf if r["sw"]) / n,
        "ambas_munecas_pct": 100.0 * sum(1 for r in pf if r["openness"] is not None) / n,
        "velocidad_pct": 100.0 * sum(1 for r in pf if r["contig"]) / n,
        "nota": "if pose_hombros_pct is low (face-only shot), body/hand signals are null or unreliable",
    }


STATIC_MAX_REL_STD = 0.06   # desv. estándar del centro de la cara / ancho de cara


def _static_suspect(pf) -> bool:
    """Cara que casi no se desplaza en todo el tramo: foto, miniatura o cartel (p. ej. el
    anuncio del próximo debate). Una persona en vivo se mueve >= 0.1 anchos de cara."""
    if len(pf) < 5:
        return False
    c = np.array([r["center"] for r in pf], float)
    fw = float(np.mean([r["fw"] for r in pf])) or 1e-6
    return bool(c.std(axis=0).max() / fw < STATIC_MAX_REL_STD)


def _series(pf) -> dict:
    """Serie por segundo (promedio de los frames que caen en cada segundo)."""
    bins: dict[int, list] = {}
    for r in pf:
        bins.setdefault(int(math.floor(r["t"] + 1e-9)), []).append(r)
    keys = sorted(bins)

    def col(fn):
        return [_mean([fn(r) for r in bins[k]]) for k in keys]
    return {
        "t": keys,
        "energia_movimiento": col(lambda r: r["body_speed"]),
        "movimiento_cabeza": col(lambda r: r["head_speed"]),
        "yaw": col(lambda r: r["yaw"]),
        "pitch": col(lambda r: r["pitch"]),
        "contacto_visual_aprox": col(lambda r: None if r["gaze"] is None else float(r["gaze"])),
        "sonrisa": col(lambda r: r["smile"]),
        "activacion_facial": col(lambda r: r["expr"]),
        "boca_abierta": col(lambda r: r["jaw"]),
        "manos_visibles": col(lambda r: r["hands_visible"]),
        "apertura_postural": col(lambda r: r["openness"]),
    }


# ---------------------------------------------------------------- API pública

def analyze_frames(frames_dir: str, fps: float, speakers_turns: list | None = None, *,
                   speaker_map: dict | None = None, use_hands: bool = False,
                   pose_model: str = "pose_lite") -> dict:
    """Analiza una carpeta de frames muestreados a `fps` (frame k -> t = k / fps).

    speakers_turns: opcional, [(start, end, speaker)] o [{"start","end","speaker"}] en segundos.
    speaker_map: opcional, {speaker: "P1"} para no depender de la heurística de boca.
    Devuelve un dict serializable a JSON (NaN -> None).
    """
    from .detect import Detector
    paths = list_frames(frames_dir)
    with Detector(pose_model=pose_model, use_hands=use_hands) as det:
        dets, elapsed = run_detection(paths, det)
        config = dict(det.config)
    return build_result(dets, fps, speakers_turns, speaker_map, elapsed, config)


def analyze_video(video_path: str, fps: float = 10.0, speakers_turns: list | None = None, *,
                  max_width: int = 960, **kw) -> dict:
    """Extrae frames con ffmpeg a `fps` (por defecto 10: habilita asentir/negar y gestos) y
    llama a analyze_frames. Los frames van a una carpeta temporal que se borra al final."""
    if shutil.which("ffmpeg") is None:
        raise RuntimeError("ffmpeg is not on the PATH")
    tmp = tempfile.mkdtemp(prefix="logos_nv_")
    try:
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(video_path),
                        "-vf", f"fps={fps},scale='min({max_width},iw)':-2", "-q:v", "3",
                        str(Path(tmp) / "f_%06d.jpg")], check=True)
        return analyze_frames(tmp, fps, speakers_turns, **kw)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
