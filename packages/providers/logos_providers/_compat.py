"""Importa la interfaz real de Logos (`logos.providers.base`).

Busca el paquete `logos` en este orden:
1. Ya importable (PYTHONPATH incluye backend/).
2. Variable de entorno LOGOS_BACKEND (ruta a la carpeta `backend`).
3. backend/ del monorepo (../../backend desde este paquete).

Si no lo encuentra, define un respaldo compatible (mismos nombres y firmas) para
que el paquete se pueda importar y probar solo. El respaldo NO valida con el
esquema real: en ese caso `HAS_LOGOS` es False.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path


def _try_add(path: Path) -> None:
    if path.is_dir() and str(path) not in sys.path:
        sys.path.insert(0, str(path))


try:  # 1
    import logos.providers.base  # noqa: F401
except ImportError:
    for cand in (os.environ.get("LOGOS_BACKEND"), str(Path(__file__).resolve().parents[3] / "backend")):
        if cand:
            _try_add(Path(cand).expanduser())

try:
    from logos.providers.base import (  # type: ignore
        CAPABILITIES,
        AnalysisRequest,
        Frame,
        Provider,
        ProviderError,
    )
    from logos.schema import NONVERBAL_LABEL, Analysis  # type: ignore

    HAS_LOGOS = True
except ImportError:  # pragma: no cover - solo si el repo principal no está
    HAS_LOGOS = False
    from dataclasses import dataclass, field
    from typing import Any, ClassVar, Optional

    CAPABILITIES = frozenset({"text", "image", "video"})
    NONVERBAL_LABEL = "model observation (not a fact)"
    Analysis = None  # sin esquema real

    class ProviderError(RuntimeError):
        """Error with a user-facing message."""

    @dataclass
    class Frame:
        t: float
        path: Path

    @dataclass
    class AnalysisRequest:
        video_id: str
        duration_s: float
        language: str
        speakers: list
        turns: list
        segments: list
        signals: dict
        frames: list = field(default_factory=list)
        video_path: Optional[Path] = None
        mode: str = "transcript+frames"
        model: str = ""
        settings: dict = field(default_factory=dict)
        max_frames: int = 12
        title: str = ""

        def json_schema(self) -> dict:
            return {"type": "object"}

        def system_prompt(self) -> str:
            return "Reply with valid JSON ONLY."

        def user_prompt(self, include_frames_note: bool = False) -> str:
            return "\n".join(f"[t={t['start']:.1f}] {t['speaker']}: {t['text']}" for t in self.turns)

        def selected_frames(self) -> list:
            if len(self.frames) <= self.max_frames:
                return list(self.frames)
            step = len(self.frames) / self.max_frames
            return [self.frames[int(i * step)] for i in range(self.max_frames)]

    class Provider:
        name: ClassVar[str] = "base"
        capabilities: ClassVar[frozenset] = frozenset({"text"})

        def __init__(self, settings: Optional[dict[str, Any]] = None):
            self.settings = settings or {}

        def available(self) -> tuple[bool, str]:
            return True, ""

        def analyze(self, request: AnalysisRequest) -> dict:
            raise NotImplementedError


__all__ = [
    "AnalysisRequest", "Frame", "Provider", "ProviderError", "Analysis",
    "NONVERBAL_LABEL", "CAPABILITIES", "HAS_LOGOS",
]
