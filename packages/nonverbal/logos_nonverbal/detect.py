"""Detección por frame con MediaPipe Tasks (modo IMAGE: sin estado, determinista).

Cada frame produce caras (landmarks + blendshapes) y, por cada cara, una pose calculada
en un recorte alrededor de esa cara. El modo IMAGE trata cada frame por separado, que es
lo correcto cuando los frames están muestreados de forma dispersa (p. ej. 0.5 fps).
"""
from __future__ import annotations

import hashlib
import os
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

_BASE = "https://storage.googleapis.com/mediapipe-models/"
# sha256 medidos el 2026-12-14 (las URLs son 'latest': Google puede publicar otra versión)
MODELS = {
    "face": ("face_landmarker.task", _BASE + "face_landmarker/face_landmarker/float16/latest/face_landmarker.task",
             "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"),
    "pose_lite": ("pose_landmarker_lite.task", _BASE + "pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task",
                  "59929e1d1ee95287735ddd833b19cf4ac46d29bc7afddbbf6753c459690d574a"),
    "pose_full": ("pose_landmarker_full.task", _BASE + "pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task",
                  "4eaa5eb7a98365221087693fcc286334cf0858e2eb6e15b506aa4a7ecdcec4ad"),
    "hand": ("hand_landmarker.task", _BASE + "hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task",
             "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"),
}


def models_dir() -> Path:
    env = os.environ.get("LOGOS_NONVERBAL_MODELS")
    if env:
        return Path(env)
    return Path(__file__).resolve().parent.parent / "models"


def ensure_model(key: str, download: bool = True) -> Path:
    """Ruta del modelo; lo descarga si falta."""
    name, url, _sha = MODELS[key]
    path = models_dir() / name
    if not path.exists():
        if not download:
            raise FileNotFoundError(f"model {path} is missing; run scripts/fetch_models.sh")
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(url, tmp)
        tmp.rename(path)
    return path


def model_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# Índices de la malla facial de MediaPipe
F_EYE_R_OUT, F_EYE_L_OUT, F_FOREHEAD, F_CHIN = 33, 263, 10, 152


@dataclass
class Pose:
    lm: np.ndarray                        # (33, 6): x, y, z, visibility, presence, dentro_del_recorte
    crop: tuple = (0.0, 0.0, 1.0, 1.0)    # recorte usado (x0, y0, x1, y1 normalizados)


@dataclass
class Face:
    bbox: tuple            # x0, y0, x1, y1 normalizados [0,1]
    center: tuple          # cx, cy normalizados
    width: float           # ancho normalizado (fracción del ancho de imagen)
    yaw: float             # grados
    pitch: float           # grados, + = mira hacia arriba
    roll: float
    blend: dict            # nombre de blendshape -> score [0,1]
    pose: Pose | None = None      # pose del recorte alrededor de ESTA cara (coords del frame)
    hands: int | None = None      # manos detectadas en el recorte (solo si use_hands)


@dataclass
class FrameDet:
    faces: list = field(default_factory=list)
    hist: np.ndarray | None = None   # histograma HSV del frame (para detectar cortes)
    width: int = 0
    height: int = 0


def head_angles(lm: np.ndarray, w: int, h: int) -> tuple[float, float, float]:
    """Yaw/pitch/roll a partir de la normal del plano de la cara (proyección débil).

    No se usa la matriz de transformación facial de MediaPipe porque asume una cámara
    perspectiva centrada en el frame completo: en pantalla dividida, una cara en una
    esquina que mira a SU webcam saldría girada. La normal calculada con puntos de la
    propia malla no depende de dónde está la cara en el frame.
    """
    p = lm[:, :3].astype(np.float64) * np.array([w, h, w], dtype=np.float64)
    xaxis = p[F_EYE_L_OUT] - p[F_EYE_R_OUT]
    yaxis = p[F_CHIN] - p[F_FOREHEAD]
    n = np.cross(xaxis, yaxis)            # x a la derecha, y hacia abajo -> +z (lejos de la cámara)
    norm = np.linalg.norm(n)
    if norm == 0:
        return float("nan"), float("nan"), float("nan")
    f = -n / norm                         # dirección a la que apunta la cara
    yaw = float(np.degrees(np.arctan2(f[0], -f[2])))
    pitch = float(np.degrees(np.arctan2(-f[1], -f[2])))
    roll = float(np.degrees(np.arctan2(xaxis[1], xaxis[0])))
    return yaw, pitch, roll


def crop_box(fc: "Face", others: list) -> tuple:
    """Recorte (normalizado) para la pose de `fc`: 2.2 anchos de cara a cada lado, desde 0.6
    altos de cara arriba hasta 4.5 abajo, recortado a mitad de camino de las otras caras.
    others: bbox (x0, y0, x1, y1) de las otras caras."""
    x0, y0, x1, y1 = fc.bbox
    fw, fh = x1 - x0, y1 - y0
    cx = (x0 + x1) / 2
    cx0, cx1 = max(0.0, cx - 2.2 * fw), min(1.0, cx + 2.2 * fw)
    cy0, cy1 = max(0.0, y0 - 0.6 * fh), min(1.0, y1 + 4.5 * fh)
    # vecinas en la misma fila (se solapan en altura con la cara): limitan a los lados
    for gb in others:
        gx0, gy0, gx1, gy1 = gb
        if gy0 < y1 and gy1 > y0:
            if (gx0 + gx1) / 2 > cx:
                cx1 = min(cx1, (x1 + gx0) / 2)
            else:
                cx0 = max(cx0, (gx1 + x0) / 2)
    # vecinas arriba/abajo que caen dentro del ancho del recorte
    for gb in others:
        gx0, gy0, gx1, gy1 = gb
        if gx1 > cx0 and gx0 < cx1 and not (gy0 < y1 and gy1 > y0):
            if gy0 >= y1:
                cy1 = min(cy1, (y1 + gy0) / 2)
            elif gy1 <= y0:
                cy0 = max(cy0, (gy1 + y0) / 2)
    return cx0, cy0, cx1, cy1


def _iou(a, b) -> float:
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def _nms(faces: list, thr: float = 0.3) -> list:
    """FaceLandmarker a veces devuelve la misma cara dos veces: se queda la más grande."""
    keep: list = []
    for f in sorted(faces, key=lambda f: -f.width):
        if all(_iou(f.bbox, k.bbox) <= thr for k in keep):
            keep.append(f)
    return keep


class Detector:
    def __init__(self, pose_model: str = "pose_lite", use_hands: bool = False,
                 max_people: int = 6, min_face_conf: float = 0.4, min_face_width: float = 0.03):
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions, vision

        self._mp = mp
        self.min_face_width = min_face_width
        from collections import deque
        self._recent: deque = deque(maxlen=30)
        self._prev_hist = None
        RM = vision.RunningMode.IMAGE
        cpu = BaseOptions.Delegate.CPU
        self.face = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(ensure_model("face")), delegate=cpu),
            running_mode=RM, num_faces=max_people, output_face_blendshapes=True,
            min_face_detection_confidence=min_face_conf, min_face_presence_confidence=min_face_conf))
        self.pose = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(ensure_model(pose_model)), delegate=cpu),
            running_mode=RM, num_poses=1))
        self.hand = None
        if use_hands:
            self.hand = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=str(ensure_model("hand")), delegate=cpu),
                running_mode=RM, num_hands=2))
        self.config = {"pose_model": pose_model, "use_hands": use_hands, "max_people": max_people,
                       "min_face_conf": min_face_conf, "min_face_width": min_face_width,
                       "pose": "1 pose per crop around each face, bounded by neighboring faces (30-frame memory)",
                       "delegate": "CPU", "running_mode": "IMAGE"}

    def close(self):
        for t in (self.face, self.pose, self.hand):
            if t is not None:
                t.close()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()

    def detect(self, rgb: np.ndarray) -> FrameDet:
        import cv2
        h, w = rgb.shape[:2]
        img = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        out = FrameDet(width=w, height=h)

        small = cv2.resize(rgb, (64, 36), interpolation=cv2.INTER_AREA)
        hsv = cv2.cvtColor(small, cv2.COLOR_RGB2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [16, 8], [0, 180, 0, 256]).astype(np.float32)
        out.hist = (hist / max(float(hist.sum()), 1.0)).flatten()

        fr = self.face.detect(img)
        for i, lms in enumerate(fr.face_landmarks):
            lm = np.array([[p.x, p.y, p.z] for p in lms], dtype=np.float32)
            x0, y0 = float(lm[:, 0].min()), float(lm[:, 1].min())
            x1, y1 = float(lm[:, 0].max()), float(lm[:, 1].max())
            yaw, pitch, roll = head_angles(lm, w, h)
            blend = {}
            if fr.face_blendshapes and i < len(fr.face_blendshapes):
                blend = {c.category_name: float(c.score) for c in fr.face_blendshapes[i]}
            out.faces.append(Face(bbox=(x0, y0, x1, y1), center=((x0 + x1) / 2, (y0 + y1) / 2),
                                  width=x1 - x0, yaw=yaw, pitch=pitch, roll=roll, blend=blend))
        out.faces = _nms(out.faces)
        out.faces.sort(key=lambda f: (round(f.center[0], 3), round(f.center[1], 3)))  # orden determinista

        # memoria corta de dónde hubo caras (para recortar la pose aunque la vecina no se
        # detecte en este frame); se borra en cada corte de toma
        from .tracking import CUT_THRESHOLD, hist_distance
        if self._prev_hist is None or hist_distance(self._prev_hist, out.hist) > CUT_THRESHOLD:
            self._recent.clear()
        self._prev_hist = out.hist
        self._recent.append([f.bbox for f in out.faces])
        remembered = [b for frame in self._recent for b in frame]
        for fc in out.faces:
            if fc.width >= self.min_face_width:
                others = [g.bbox for g in out.faces if g is not fc]
                others += [b for b in remembered if _iou(b, fc.bbox) < 0.3]
                self._pose_for_face(rgb, fc, others)
        return out

    def _pose_for_face(self, rgb: np.ndarray, fc: Face, others: list | None = None) -> None:
        """Pose en un recorte centrado en la cara: asocia pose<->cara por construcción. El
        recorte se corta a mitad de camino hacia cualquier otra cara (vecina de lado, arriba o
        abajo) para que, en pantalla dividida, no tome brazos de la celda de al lado."""
        h, w = rgb.shape[:2]
        cx0, cy0, cx1, cy1 = crop_box(fc, others or [])
        px0, px1, py0, py1 = int(cx0 * w), int(cx1 * w), int(cy0 * h), int(cy1 * h)
        if px1 - px0 < 32 or py1 - py0 < 32:
            return
        crop = np.ascontiguousarray(rgb[py0:py1, px0:px1])
        img = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=crop)
        pr = self.pose.detect(img)
        if pr.pose_landmarks:
            sx, sy = (px1 - px0) / w, (py1 - py0) / h
            lm = np.array([[px0 / w + p.x * sx, py0 / h + p.y * sy, p.z * sx,
                            p.visibility or 0.0, p.presence or 0.0,
                            1.0 if (0.0 <= p.x <= 1.0 and 0.0 <= p.y <= 1.0) else 0.0]
                           for p in pr.pose_landmarks[0]], dtype=np.float32)
            fc.pose = Pose(lm=lm, crop=(cx0, cy0, cx1, cy1))
        if self.hand is not None:
            fc.hands = len(self.hand.detect(img).hand_landmarks)
