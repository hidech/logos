"""Pruebas con datos sintéticos (no necesitan modelos ni video)."""
import json
import math

import numpy as np

from logos_nonverbal import build_result
from logos_nonverbal import signals as S
from logos_nonverbal.detect import Face, FrameDet, Pose, _nms, head_angles
from logos_nonverbal.tracking import detect_cuts, hist_distance, track_faces


# ---------------- oscilaciones de cabeza ----------------

def test_nod_detected_on_2hz_pitch_oscillation():
    fps = 10
    t = np.arange(0, 3, 1 / fps)
    pitch = np.where((t >= 1) & (t < 2), 8 * np.sin(2 * np.pi * 2 * (t - 1)), 0.0)
    yaw = np.zeros_like(t)
    assert len(S.oscillation_events(t, pitch, yaw)) == 1      # asentir
    assert S.oscillation_events(t, yaw, pitch) == []           # no es negar


def test_shake_detected_on_yaw_not_pitch():
    t = np.arange(0, 2, 0.1)
    yaw = 10 * np.sin(2 * np.pi * 1.5 * t)
    pitch = 0.5 * np.sin(2 * np.pi * 3 * t)
    assert len(S.oscillation_events(t, yaw, pitch)) >= 1
    assert S.oscillation_events(t, pitch, yaw) == []


def test_jitter_and_slow_turn_are_not_nods():
    rng = np.random.default_rng(0)
    t = np.arange(0, 5, 0.1)
    jitter = rng.normal(0, 1.0, len(t))                 # temblor del detector (~1°)
    assert S.oscillation_events(t, jitter, np.zeros_like(t)) == []
    slow = 20 * np.sin(2 * np.pi * 0.2 * t)             # mirar hacia abajo despacio y volver
    assert S.oscillation_events(t, slow, np.zeros_like(t)) == []


def test_zigzag_turns_hysteresis():
    x = [0, 1, 0.5, 5, 4.8, 0, 0.3, 6]
    assert S.zigzag_turns(x, 3) == [0, 3, 5, 7]


def test_speed_peaks_min_separation():
    t = np.arange(0, 2, 0.1)
    v = np.zeros_like(t)
    v[[3, 5, 15]] = [2.0, 2.5, 3.0]                     # 3 y 5 están a 0.2 s: un solo golpe
    peaks = S.speed_peaks(t, v)
    assert len(peaks) == 2 and math.isclose(peaks[1], 1.5)


# ---------------- postura ----------------

def _pose(points: dict, vis=0.9) -> np.ndarray:
    lm = np.zeros((33, 6), np.float32)
    lm[:, 3:5] = 0.0
    for k, (x, y) in points.items():
        lm[k] = [x, y, 0, vis, vis, 1.0]
    return lm


SH = {S.L_SH: (0.6, 0.4), S.R_SH: (0.4, 0.4)}   # persona de frente: hombro izq. a la derecha de la imagen


def test_open_arms():
    f = S.pose_features(_pose({**SH, S.L_WR: (0.8, 0.5), S.R_WR: (0.2, 0.5)}), 100, 100)
    assert math.isclose(f["openness"], 3.0, rel_tol=1e-5) and f["crossed"] is False and f["hands_visible"] == 2


def test_crossed_arms():
    f = S.pose_features(_pose({**SH, S.L_WR: (0.45, 0.55), S.R_WR: (0.55, 0.55)}), 100, 100)
    assert f["crossed"] is True


def test_invisible_wrists_give_null_not_zero():
    lm = _pose({**SH, S.L_WR: (0.8, 0.5), S.R_WR: (0.2, 0.5)})
    lm[[S.L_WR, S.R_WR], 3] = 0.1                           # visibility baja (muñeca inventada)
    f = S.pose_features(lm, 100, 100)
    assert f["openness"] is None and f["crossed"] is None and f["hands_visible"] == 0


def test_no_shoulders_no_posture():
    f = S.pose_features(_pose({S.L_WR: (0.8, 0.5)}), 100, 100)
    assert f["sw"] is None and f["openness"] is None


# ---------------- cara ----------------

def test_smile_and_eye_contact():
    assert S.smile_score({"mouthSmileLeft": 0.6, "mouthSmileRight": 0.4}) == 0.5
    assert S.eye_contact(5, -5, {"eyeLookDownLeft": 0.1})
    assert not S.eye_contact(35, 0, {})
    assert not S.eye_contact(0, 0, {"eyeLookDownLeft": 0.9})
    assert not S.eye_contact(float("nan"), 0, {})


def test_head_angles_frontal_and_turned():
    lm = np.zeros((478, 3), np.float32)
    lm[33] = [0.4, 0.4, 0]; lm[263] = [0.6, 0.4, 0]; lm[10] = [0.5, 0.3, 0]; lm[152] = [0.5, 0.6, 0]
    yaw, pitch, roll = head_angles(lm, 100, 100)
    assert abs(yaw) < 1e-6 and abs(pitch) < 1e-6 and abs(roll) < 1e-6
    lm2 = lm.copy(); lm2[263, 2] = 0.1                      # ojo izq. de imagen más lejos -> giro
    assert abs(head_angles(lm2, 100, 100)[0]) > 10


def test_nms_removes_duplicate_face():
    a = _face(0.2, 0.2, 0.10)
    b = _face(0.205, 0.2, 0.09)
    c = _face(0.7, 0.2, 0.10)
    assert len(_nms([a, b, c])) == 2


# ---------------- tracking ----------------

def _face(cx, cy, w, yaw=0.0, pitch=0.0, blend=None, pose=None):
    return Face(bbox=(cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2), center=(cx, cy), width=w,
                yaw=yaw, pitch=pitch, roll=0.0, blend=blend or {}, pose=pose)


def test_tracking_keeps_ids_with_jitter_and_missed_frames():
    rng = np.random.default_rng(1)
    frames = []
    for i in range(30):
        fs = [_face(0.25 + rng.normal(0, 0.01), 0.5, 0.12)]
        if i % 4:                                           # la persona de la derecha a veces no se detecta
            fs.append(_face(0.75 + rng.normal(0, 0.01), 0.5, 0.12))
        frames.append(fs)
    ids, tracks = track_faces(frames, [False] * 30)
    assert len(tracks) == 2
    left = {row[0] for row in ids}
    assert len(left) == 1


def test_cut_detection():
    a = np.zeros(128, np.float32); a[3] = 1
    b = np.zeros(128, np.float32); b[90] = 1
    assert hist_distance(a, a) == 0.0
    assert detect_cuts([a, a, b, b]) == [False, False, True, False]


# ---------------- resultado completo (sin MediaPipe) ----------------

def _hist(k):
    h = np.zeros(128, np.float32); h[k] = 1
    return h


def _synthetic_dets(n=40, fps=10.0):
    """2 personas reales (A habla en [0,2) s, B en [2,4) s) + una foto fija."""
    rng = np.random.default_rng(2)
    dets = []
    for i in range(n):
        t = i / fps
        a_talks = t < 2.0
        fa = _face(0.25 + rng.normal(0, 0.02), 0.5 + rng.normal(0, 0.02), 0.12,
                   yaw=rng.normal(0, 3), pitch=rng.normal(0, 3),
                   blend={"jawOpen": 0.5 if a_talks else 0.05, "mouthSmileLeft": 0.6, "mouthSmileRight": 0.6,
                          "browInnerUp": rng.uniform(0, 0.5)})
        fb = _face(0.75 + rng.normal(0, 0.02), 0.5 + rng.normal(0, 0.02), 0.12,
                   yaw=40.0, pitch=0.0,
                   blend={"jawOpen": 0.05 if a_talks else 0.5, "browInnerUp": rng.uniform(0, 0.5)})
        photo = _face(0.5, 0.85, 0.08, yaw=0.0, pitch=0.0, blend={"jawOpen": 0.0})
        dets.append(FrameDet(faces=[fa, fb, photo], hist=_hist(5), width=1280, height=720))
    return dets


def test_build_result_full_and_strict_json():
    turns = [(0.0, 2.0, "S_A"), (2.0, 4.0, "S_B")]
    res = build_result(_synthetic_dets(), 10.0, turns)
    json.dumps(res, allow_nan=False)                         # nada de NaN en la salida
    assert set(res["personas"]) == {"P1", "P2"}
    assert len(res["imagenes_estaticas"]) == 1
    assert res["hablantes"]["S_A"]["persona"] == "P1"
    assert res["hablantes"]["S_B"]["persona"] == "P2"
    p1, p2 = res["personas"]["P1"], res["personas"]["P2"]
    assert p1["resumen"]["sonrisa_pct"] == 100.0
    assert p1["resumen"]["contacto_visual_aprox_pct"] > 80
    assert p2["resumen"]["contacto_visual_aprox_pct"] == 0.0
    assert p1["al_hablar"]["boca_abierta_media"] > p1["al_escuchar"]["boca_abierta_media"]
    assert p1["resumen"]["apertura_postural"] is None         # sin pose -> null, no 0
    assert len(p1["serie"]["t"]) == 4                         # 4 segundos
    assert res["senales_no_disponibles"] == {}


def test_low_fps_gates_temporal_signals():
    res = build_result(_synthetic_dets(n=10), 0.5)
    for k in ("asentimientos_por_min", "negaciones_por_min", "gestos_por_min"):
        assert k in res["senales_no_disponibles"]
        assert res["personas"]["P1"]["resumen"][k] is None
    assert any("displacement" in w for w in res["advertencias"])


def test_explicit_speaker_map_overrides_heuristic():
    res = build_result(_synthetic_dets(), 10.0, [{"start": 0, "end": 2, "speaker": "X"}], speaker_map={"X": "P2"})
    assert res["hablantes"]["X"]["persona"] == "P2"
    assert res["personas"]["P2"]["hablante"] == "X"


def test_cut_resets_velocity_and_counts_relink():
    dets = _synthetic_dets(n=20)
    for d in dets[10:]:
        d.hist = _hist(100)                                   # corte de toma en el frame 10
    res = build_result(dets, 10.0)
    assert res["tomas"]["n_cortes"] == 1
    assert res["personas"]["P1"]["re_enlaces_tras_corte"] == 1
    assert any("re-linked" in w for w in res["advertencias"])


def test_empty_input():
    res = build_result([], 1.0)
    assert res["personas"] == {} and res["n_frames"] == 0
    json.dumps(res, allow_nan=False)


def test_movement_energy_from_pose():
    """Muñeca que se mueve 0.5 anchos de hombro por frame a 10 fps -> ~5 anchos/s en muñecas."""
    dets = []
    for i in range(20):
        x = 0.2 if i % 2 else 0.3
        lm = _pose({**SH, S.L_WR: (0.8, 0.5), S.R_WR: (x, 0.5), S.L_EL: (0.7, 0.5), S.R_EL: (0.3, 0.5)})
        f = _face(0.5, 0.2, 0.1, blend={"jawOpen": 0.1}, pose=Pose(lm=lm))
        f.center = (0.5 + 0.02 * (i % 3), 0.2)                # se mueve: no es foto
        dets.append(FrameDet(faces=[f], hist=_hist(5), width=1000, height=1000))
    res = build_result(dets, 10.0)
    r = res["personas"]["P1"]["resumen"]
    assert r["energia_movimiento"] is not None and r["energia_movimiento"] > 0
    assert r["gestos_por_min"] is not None and r["gestos_por_min"] > 0
    assert math.isclose(r["apertura_postural"], 2.5, abs_tol=0.6)


def test_relink_flagged_when_face_reappears_frames_after_cut():
    """El corte es en el frame 10 pero la cara recién vuelve a detectarse en el 12."""
    a = _hist(5); b = _hist(100)
    frames = [[_face(0.3, 0.5, 0.1)] for _ in range(10)] + [[], []] + [[_face(0.3, 0.5, 0.1)] for _ in range(5)]
    cuts = detect_cuts([a] * 10 + [b] * 7)
    ids, tracks = track_faces(frames, cuts)
    assert len(tracks) == 1 and tracks[0]["relinks"] == 1


def test_static_tracks_keep_summary():
    res = build_result(_synthetic_dets(), 10.0)
    e = next(iter(res["imagenes_estaticas"].values()))
    assert e["resumen"]["frames"] == 40
