"""Señales no verbales MEDIDAS (sin LLM, sin inferir emociones).

Funciones puras (numpy) para poder probarlas con datos sintéticos. Fórmulas en el README.
"""
from __future__ import annotations

import math

import numpy as np

# --- umbrales (documentados en el README) ---
VIS_MIN = 0.5                     # visibility y presence mínimas de un punto de pose
SMILE_THR = 0.4                   # media(mouthSmileLeft, mouthSmileRight) >= 0.4 -> sonrisa
GAZE_YAW_MAX = 20.0               # |yaw| <= 20° ...
GAZE_PITCH_RANGE = (-25.0, 20.0)  # ... pitch en este rango ...
GAZE_EYE_MAX = 0.7                # ... y ningún eyeLook* >= 0.7 -> "contacto visual aprox."
MIN_FPS_NODS = 5.0                # asentir/negar oscila a ~1-3 Hz: hace falta >= 5 fps
MIN_FPS_GESTURES = 4.0            # un golpe de gesto dura ~0.3-0.6 s
MIN_FPS_VELOCITY = 2.0            # por debajo, "velocidad" = desplazamiento entre muestras lejanas
NOD_AMP_DEG = 4.0                 # amplitud mínima de cada vaivén de cabeza
NOD_MAX_SWING_S = 0.8             # duración máxima de cada vaivén
GESTURE_SPEED_THR = 1.5           # anchos de hombro por segundo
GESTURE_MIN_SEP_S = 0.4

# Expresividad: se excluyen jawOpen/mouthOpen/parpadeo porque hablar y parpadear los
# mueven solos (se confundiría "expresividad" con "está hablando").
EXPR_BLENDS = [
    "browDownLeft", "browDownRight", "browInnerUp", "browOuterUpLeft", "browOuterUpRight",
    "cheekSquintLeft", "cheekSquintRight", "eyeSquintLeft", "eyeSquintRight",
    "eyeWideLeft", "eyeWideRight", "mouthSmileLeft", "mouthSmileRight",
    "mouthFrownLeft", "mouthFrownRight", "mouthPressLeft", "mouthPressRight",
    "noseSneerLeft", "noseSneerRight",
]
EYE_LOOK = ["eyeLookDownLeft", "eyeLookDownRight", "eyeLookUpLeft", "eyeLookUpRight",
            "eyeLookInLeft", "eyeLookInRight", "eyeLookOutLeft", "eyeLookOutRight"]

L_SH, R_SH, L_EL, R_EL, L_WR, R_WR = 11, 12, 13, 14, 15, 16
UPPER = [L_SH, R_SH, L_EL, R_EL, L_WR, R_WR]


# ---------------- por frame ----------------

def point_valid(row) -> bool:
    """Un punto de pose cuenta solo si el modelo lo ve (visibility, presence) y cae dentro
    del recorte: MediaPipe "inventa" muñecas fuera de cuadro con baja visibilidad."""
    inside = row[5] if len(row) > 5 else 1.0
    return bool(row[3] >= VIS_MIN and row[4] >= VIS_MIN and inside > 0.5
                and 0.0 <= row[0] <= 1.0 and 0.0 <= row[1] <= 1.0)


def pose_features(lm: np.ndarray | None, w: int, h: int) -> dict:
    """Rasgos de postura de UN frame, en píxeles para no deformar distancias."""
    out = {"sw": None, "hands_visible": None, "hands_active": None, "openness": None,
           "crossed": None, "pts": None, "valid": None}
    if lm is None:
        return out
    pts = lm[:, :2].astype(np.float64) * np.array([w, h])
    valid = np.array([point_valid(r) for r in lm])
    out["pts"], out["valid"] = pts, valid
    if not (valid[L_SH] and valid[R_SH]):
        return out
    sw = float(np.linalg.norm(pts[L_SH] - pts[R_SH]))
    if sw < 4:
        return out
    out["sw"] = sw
    mid_x = (pts[L_SH, 0] + pts[R_SH, 0]) / 2
    sh_y = (pts[L_SH, 1] + pts[R_SH, 1]) / 2
    wr_ok = [bool(valid[L_WR]), bool(valid[R_WR])]
    out["hands_visible"] = int(sum(wr_ok))
    # mano "en zona de gesto": muñeca visible por encima de hombros + 1.2 anchos de hombro
    out["hands_active"] = int(sum(1 for k, ok in zip((L_WR, R_WR), wr_ok) if ok and pts[k, 1] < sh_y + 1.2 * sw))
    if all(wr_ok):
        out["openness"] = float(abs(pts[L_WR, 0] - pts[R_WR, 0]) / sw)
        side = 1.0 if pts[L_SH, 0] > pts[R_SH, 0] else -1.0   # lado de imagen del hombro izq.
        l_cross = (pts[L_WR, 0] - mid_x) * side < -0.1 * sw
        r_cross = (pts[R_WR, 0] - mid_x) * side > 0.1 * sw
        in_torso = all(sh_y <= pts[k, 1] <= sh_y + 2.5 * sw for k in (L_WR, R_WR))
        out["crossed"] = bool(l_cross and r_cross and in_torso)
    return out


def smile_score(blend: dict) -> float:
    if not blend:
        return float("nan")
    return (blend.get("mouthSmileLeft", 0.0) + blend.get("mouthSmileRight", 0.0)) / 2


def expr_activation(blend: dict) -> float:
    return float(np.mean([blend.get(k, 0.0) for k in EXPR_BLENDS])) if blend else float("nan")


def eye_contact(yaw: float, pitch: float, blend: dict) -> bool:
    if not (math.isfinite(yaw) and math.isfinite(pitch)):
        return False
    eyes_away = max((blend.get(k, 0.0) for k in EYE_LOOK), default=0.0) >= GAZE_EYE_MAX
    return (abs(yaw) <= GAZE_YAW_MAX and GAZE_PITCH_RANGE[0] <= pitch <= GAZE_PITCH_RANGE[1]
            and not eyes_away)


# ---------------- temporales ----------------

def zigzag_turns(x, amp: float) -> list[int]:
    """Puntos de giro con histéresis: se registra un extremo cuando la serie retrocede
    >= amp desde él. Robusto al ruido pequeño."""
    x = np.asarray(x, float)
    turns: list[int] = []
    if len(x) < 2:
        return turns
    ext_i, direction, lo_i, hi_i = 0, 0, 0, 0
    for i in range(1, len(x)):
        if direction == 0:
            if x[i] < x[lo_i]:
                lo_i = i
            if x[i] > x[hi_i]:
                hi_i = i
            if x[i] - x[lo_i] >= amp:
                turns.append(lo_i); direction = 1; ext_i = i
            elif x[hi_i] - x[i] >= amp:
                turns.append(hi_i); direction = -1; ext_i = i
            continue
        if direction == 1:
            if x[i] > x[ext_i]:
                ext_i = i
            elif x[ext_i] - x[i] >= amp:
                turns.append(ext_i); direction = -1; ext_i = i
        else:
            if x[i] < x[ext_i]:
                ext_i = i
            elif x[i] - x[ext_i] >= amp:
                turns.append(ext_i); direction = 1; ext_i = i
    if direction != 0:
        turns.append(ext_i)
    return turns


def oscillation_events(t, primary, secondary, amp: float = NOD_AMP_DEG,
                       max_swing_s: float = NOD_MAX_SWING_S) -> list[float]:
    """Eventos de oscilación (asentir = pitch, negar = yaw) en un tramo CONTINUO de frames.

    Evento = >= 2 vaivenes seguidos de amplitud >= amp, cada uno en <= max_swing_s, con el
    eje primario moviéndose más que el secundario. Devuelve el tiempo de inicio de cada evento.
    """
    t = np.asarray(t, float); p = np.asarray(primary, float); s = np.asarray(secondary, float)
    ok = np.isfinite(p) & np.isfinite(s)
    t, p, s = t[ok], p[ok], s[ok]
    turns = zigzag_turns(p, amp)
    events: list[float] = []
    run: list[int] = []            # índices de giros del tramo bueno actual
    for a, b in zip(turns, turns[1:]):
        if (t[b] - t[a]) <= max_swing_s and abs(p[b] - p[a]) >= amp:
            run = run or [a]
            run.append(b)
        else:
            events += _close_run(run, t, p, s)
            run = []
    events += _close_run(run, t, p, s)
    return events


def _close_run(run, t, p, s) -> list[float]:
    if len(run) >= 3:                       # >= 2 vaivenes
        seg = slice(run[0], run[-1] + 1)
        if np.ptp(p[seg]) > np.ptp(s[seg]):
            return [float(t[run[0]])]
    return []


def speed_peaks(t, speed, thr: float = GESTURE_SPEED_THR, min_sep: float = GESTURE_MIN_SEP_S) -> list[float]:
    """Picos locales de velocidad de muñeca >= thr, separados >= min_sep (golpes de gesto)."""
    t = np.asarray(t, float); v = np.asarray(speed, float)
    peaks: list[float] = []
    for i in range(len(v)):
        if not math.isfinite(v[i]) or v[i] < thr:
            continue
        lo = v[i - 1] if i > 0 and math.isfinite(v[i - 1]) else -1
        hi = v[i + 1] if i + 1 < len(v) and math.isfinite(v[i + 1]) else -1
        if v[i] >= lo and v[i] >= hi and (not peaks or t[i] - peaks[-1] >= min_sep):
            peaks.append(float(t[i]))
    return peaks


# ---------------- hablantes ----------------

def normalize_turns(turns) -> list[tuple[float, float, str]]:
    """Acepta [(start, end, speaker)] o [{"start","end","speaker"}] (también inicio/fin/hablante)."""
    out = []
    for x in turns or []:
        if isinstance(x, dict):
            s = x.get("start", x.get("inicio")); e = x.get("end", x.get("fin"))
            spk = x.get("speaker", x.get("speaker_id", x.get("hablante")))
        else:
            s, e, spk = x[0], x[1], x[2]
        if s is None or e is None or spk is None:
            continue
        out.append((float(s), float(e), str(spk)))
    return sorted(out)


def active_speaker(turns, t: float) -> str | None:
    """Hablante activo en t; None si nadie habla o si se solapan hablantes distintos."""
    act = {spk for s, e, spk in turns if s <= t < e}
    return next(iter(act)) if len(act) == 1 else None


def map_speakers(turns, track_rows: dict, min_frames: int = 3) -> dict:
    """Heurística: asocia cada etiqueta de hablante a la persona cuya boca (jawOpen) está más
    abierta mientras esa etiqueta habla que mientras habla otra. Voraz por puntaje.
    NO es identificación: se reporta como heurística con su puntaje.

    track_rows: pid -> lista de (t, jawOpen).
    """
    speakers = sorted({spk for _, _, spk in turns})
    scores = []
    for spk in speakers:
        for pid, rows in sorted(track_rows.items()):
            on = [j for t, j in rows if math.isfinite(j) and active_speaker(turns, t) == spk]
            off = [j for t, j in rows if math.isfinite(j) and active_speaker(turns, t) not in (None, spk)]
            if len(on) >= min_frames and len(off) >= min_frames:
                scores.append((float(np.mean(on) - np.mean(off)), spk, pid, len(on), len(off)))
    scores.sort(key=lambda x: (-x[0], x[1], x[2]))
    used_s, used_p, out = set(), set(), {}
    for sc, spk, pid, n_on, n_off in scores:
        if spk in used_s or pid in used_p or sc <= 0.02:
            continue
        used_s.add(spk); used_p.add(pid)
        out[spk] = {"persona": pid, "puntaje": round(sc, 4), "frames_hablando": n_on,
                    "frames_otro_habla": n_off,
                    "metodo": "heuristic: mouth opening (jawOpen) while speaking vs while someone else speaks"}
    return out
