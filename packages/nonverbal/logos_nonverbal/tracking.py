"""Cortes de toma y seguimiento de personas (IDs estables) sin reconocimiento facial.

- Dentro de una toma: se emparejan caras por posición y tamaño (en un debate la gente
  se mueve poco: lado a lado o pantalla dividida).
- Tras un corte de toma: se re-enlaza SOLO por posición+tamaño de la cara (no hay
  embedding de identidad). Puede equivocarse en programas con planos alternos donde
  ambos oradores aparecen centrados; por eso cada re-enlace se cuenta y se reporta.
"""
from __future__ import annotations

import numpy as np

CUT_THRESHOLD = 0.35      # distancia de Bhattacharyya entre histogramas HSV para marcar corte
MAX_DIST_SAME_SHOT = 0.12  # fracción del ancho del frame
MAX_DIST_AFTER_CUT = 0.08
SIZE_RATIO = (0.6, 1.67)


def hist_distance(a: np.ndarray, b: np.ndarray) -> float:
    """Distancia de Bhattacharyya entre histogramas normalizados (0 = iguales, 1 = disjuntos)."""
    bc = float(np.sum(np.sqrt(np.clip(a, 0, None) * np.clip(b, 0, None))))
    return float(np.sqrt(max(0.0, 1.0 - min(bc, 1.0))))


def detect_cuts(hists: list, threshold: float = CUT_THRESHOLD) -> list[bool]:
    """cut[i] = True si el frame i empieza una toma nueva respecto del i-1."""
    cuts = [False] * len(hists)
    for i in range(1, len(hists)):
        if hists[i] is None or hists[i - 1] is None:
            cuts[i] = True
        else:
            cuts[i] = hist_distance(hists[i - 1], hists[i]) > threshold
    return cuts


def _dist(c1, c2, aspect: float) -> float:
    return float(np.hypot(c1[0] - c2[0], (c1[1] - c2[1]) / aspect))


def track_faces(frames: list, cuts: list[bool], aspect: float = 16 / 9) -> tuple[list[list[int]], dict]:
    """Asigna un id de pista a cada cara de cada frame.

    frames: lista (por frame) de listas de caras con .center y .width.
    Devuelve (ids[i][j] = id de la cara j del frame i, info_por_pista).
    Emparejamiento voraz por costo creciente (determinista).
    """
    tracks: dict[int, dict] = {}
    next_id = 0
    ids_per_frame: list[list[int]] = []
    shot = 0
    for i, faces in enumerate(frames):
        if i > 0 and i < len(cuts) and cuts[i]:
            shot += 1
        cands = []
        for j, f in enumerate(faces):
            for tid, t in tracks.items():
                r = f.width / max(t["width"], 1e-6)
                if not (SIZE_RATIO[0] <= r <= SIZE_RATIO[1]):
                    continue
                # si la pista viene de otra toma (aunque el corte haya sido frames atrás),
                # se exige más cercanía y se cuenta como re-enlace
                maxd = MAX_DIST_SAME_SHOT if t["shot"] == shot else MAX_DIST_AFTER_CUT
                d = _dist(f.center, t["center"], aspect)
                if d <= maxd:
                    gap = i - t["last_frame"]          # prefiere pistas vistas hace poco
                    cands.append((d + 0.002 * min(gap, 50), j, tid))
        cands.sort()
        assigned: dict[int, int] = {}
        used: set[int] = set()
        for _, j, tid in cands:
            if j in assigned or tid in used:
                continue
            assigned[j] = tid
            used.add(tid)
        row = []
        for j, f in enumerate(faces):
            tid = assigned.get(j)
            if tid is None:
                tid = next_id
                next_id += 1
                tracks[tid] = {"center": f.center, "width": f.width, "last_frame": i, "relinks": 0, "shot": shot}
            else:
                t = tracks[tid]
                if t["shot"] != shot:
                    t["relinks"] += 1
                    t["shot"] = shot
                t["center"] = (0.7 * t["center"][0] + 0.3 * f.center[0], 0.7 * t["center"][1] + 0.3 * f.center[1])
                t["width"] = 0.7 * t["width"] + 0.3 * f.width
                t["last_frame"] = i
            row.append(tid)
        ids_per_frame.append(row)
    return ids_per_frame, tracks
