import json
import struct
import zlib
from pathlib import Path

import pytest

import logos_providers.common as common
from logos_providers import AnalysisRequest, Frame

FIX = Path(__file__).parent / "fixtures"
SECRET = "sk-test-NO-REAL-KEY-123"


def _png(path: Path, w: int = 64, h: int = 36) -> Path:
    raw = b"".join(b"\x00" + b"\x80\x80\x80" * w for _ in range(h))

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)

    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    path.write_bytes(data)
    return path


@pytest.fixture(autouse=True)
def no_real_keys(monkeypatch):
    """Nunca usar claves reales en tests ni cargar el .env del usuario."""
    for k in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(common, "_DOTENV_LOADED", True)


@pytest.fixture
def analysis_ok() -> dict:
    return json.loads((FIX / "analysis_ok.json").read_text(encoding="utf-8"))


@pytest.fixture
def analysis_text(analysis_ok) -> str:
    return json.dumps(analysis_ok, ensure_ascii=False)


@pytest.fixture
def request_obj(tmp_path) -> AnalysisRequest:
    frames = [Frame(t=float(t), path=_png(tmp_path / f"f{t:04d}.png")) for t in (5, 20, 55)]
    video = tmp_path / "proxy.mp4"
    video.write_bytes(b"\x00\x00\x00\x18ftypmp42")
    return AnalysisRequest(
        video_id="vid1",
        duration_s=90.0,
        language="es",
        speakers=[{"id": "S1", "label": "Speaker 1", "name": ""}, {"id": "S2", "label": "Speaker 2", "name": ""}],
        turns=[
            {"speaker": "S1", "start": 12.0, "end": 30.5, "text": "Paul quotes a very early creed."},
            {"speaker": "S2", "start": 61.0, "end": 80.0, "text": "you people believe in magic"},
        ],
        segments=[],
        signals={"S1": {"energia_movimiento": 0.4}, "serie": list(range(50))},
        frames=frames,
        video_path=video,
    )
