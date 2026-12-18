"""logos_nonverbal: señales no verbales MEDIDAS (sin LLM) a partir de frames de video.

Contrato estable para la app principal:
    logos_nonverbal.analyze_frames(frames_dir, fps) -> dict serializable a JSON
"""
from .analyze import VERSION as __version__
from .analyze import analyze_frames, analyze_video, build_result

__all__ = ["analyze_frames", "analyze_video", "build_result", "__version__"]
