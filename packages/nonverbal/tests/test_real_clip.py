"""Prueba con un clip real CC BY 3.0 (Modern-Day Debate, Wikimedia Commons).

Se salta si faltan el clip o los modelos (ambos están en .gitignore): ver
scripts/fetch_models.sh y scripts/fetch_sample.sh.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CLIP = ROOT / "samples" / "mdd_100_30s.mp4"
MODELS = ROOT / "models"

pytestmark = pytest.mark.skipif(
    not CLIP.exists() or not (MODELS / "face_landmarker.task").exists()
    or not (MODELS / "pose_landmarker_lite.task").exists() or shutil.which("ffmpeg") is None,
    reason="falta samples/mdd_100_30s.mp4, los modelos o ffmpeg")


@pytest.fixture(scope="module")
def frames(tmp_path_factory):
    d = tmp_path_factory.mktemp("frames")
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(CLIP), "-t", "12", "-vf", "fps=10",
                    "-q:v", "3", str(d / "f_%04d.jpg")], check=True)
    return d


def test_contract_two_positional_args(frames):
    import logos_nonverbal
    res = logos_nonverbal.analyze_frames(str(frames), 10.0)
    json.dumps(res, allow_nan=False)
    # pantalla dividida 2x2: 3 personas en vivo + un anuncio con 2 caras fijas
    assert 2 <= len(res["personas"]) <= 4
    assert len(res["imagenes_estaticas"]) >= 1
    assert res["tomas"]["n_cortes"] == 0
    # el moderador (abajo-izq.) y Aron Ra (arriba-der.) están casi todo el clip con un solo ID
    big = [p for p in res["personas"].values() if p["presencia_pct"] >= 80]
    assert len(big) >= 2
    fps_measured = res["rendimiento"]["frames_por_segundo"]
    print(f"\nmeasured speed: {fps_measured:.1f} frames/s")
    assert fps_measured >= 3      # el objetivo es >= 10 (medido ~19); margen por Mac compartida


def test_low_fps_same_people(frames, tmp_path):
    import logos_nonverbal
    for k, f in enumerate(sorted(frames.iterdir())[::20]):     # 10 fps -> 0.5 fps
        shutil.copy(f, tmp_path / f"g_{k:04d}.jpg")
    res = logos_nonverbal.analyze_frames(str(tmp_path), 0.5)
    json.dumps(res, allow_nan=False)
    assert "asentimientos_por_min" in res["senales_no_disponibles"]
    assert len(res["personas"]) >= 1
