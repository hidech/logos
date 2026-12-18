"""Rutas y ajustes. Las claves de API viven en .env o settings.local.json y NUNCA se devuelven
en claro por la API (ver `public_settings`)."""
from __future__ import annotations

import json
import os
import threading
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("LOGOS_DATA_DIR", ROOT / "data"))
SETTINGS_FILE = Path(os.environ.get("LOGOS_SETTINGS", ROOT / "settings.local.json"))
VENV_PY = Path(os.environ.get("LOGOS_PY", ROOT / ".venv" / "bin" / "python"))

SECRET_KEYS = {"anthropic_api_key", "openai_api_key", "gemini_api_key"}
ENV_KEYS = {"anthropic_api_key": "ANTHROPIC_API_KEY", "openai_api_key": "OPENAI_API_KEY",
            "gemini_api_key": "GEMINI_API_KEY"}

DEFAULTS: dict = {
    "provider": "ollama",                  # local por defecto; "mock" = ejemplo sin IA
    "models": {"ollama": "gemma4:12b", "claude-cli": "", "anthropic": "", "openai": "", "gemini": ""},
    "mode": "transcript+frames",           # o "video" si el proveedor lo soporta
    "whisper_model": "large-v3",           # tiny|base|small|medium|large-v3 (4-bit en MLX)
    "language": "auto",                    # auto | es | en ... (idioma de la TRANSCRIPCIÓN)
    "ui_language": "en",                   # en | es: idioma de la interfaz
    "analysis_language": "ui",             # ui (= ui_language) | auto (= idioma del video) | en | es
    "num_speakers": 0,                     # 0 = auto (pyannote estima entre 2 y 6); 1..6 = forzar
    "frame_interval_s": 2.0,               # 1 fotograma cada N s (para la IA y la UI)
    "nonverbal_fps": 5.0,                  # muestreo para medir gestos (solo si el paquete no verbal está)
    "max_frames_to_ai": 12,
    "ollama_url": "http://127.0.0.1:11434",
    # Precios EDITABLES (USD por millón de tokens). Vacíos = desconocidos: el usuario los llena.
    # No son verdad: los precios cambian. La UI los muestra como "approximate, verify it".
    "pricing": {
        "mock": {"in": 0, "out": 0, "tokens_per_image": 0, "tokens_per_video_s": 0},
        "ollama": {"in": 0, "out": 0, "tokens_per_image": 0, "tokens_per_video_s": 0},
        "claude-cli": {"in": None, "out": None, "tokens_per_image": None, "tokens_per_video_s": None},
        "anthropic": {"in": None, "out": None, "tokens_per_image": None, "tokens_per_video_s": None},
        "openai": {"in": None, "out": None, "tokens_per_image": None, "tokens_per_video_s": None},
        "gemini": {"in": None, "out": None, "tokens_per_image": None, "tokens_per_video_s": None},
    },
}

_lock = threading.Lock()


def _load_dotenv() -> dict:
    env = {}
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def _merge(base: dict, over: dict) -> dict:
    out = deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_settings() -> dict:
    """Ajustes completos (CON secretos). Solo para uso interno del backend."""
    with _lock:
        stored = json.loads(SETTINGS_FILE.read_text()) if SETTINGS_FILE.exists() else {}
    s = _merge(DEFAULTS, stored)
    dotenv = _load_dotenv()
    for key, env in ENV_KEYS.items():
        if not s.get(key):
            s[key] = os.environ.get(env) or dotenv.get(env) or ""
    return s


def save_settings(patch: dict) -> dict:
    with _lock:
        stored = json.loads(SETTINGS_FILE.read_text()) if SETTINGS_FILE.exists() else {}
        for k in list(patch):
            if k in SECRET_KEYS and patch[k] is None:  # null = borrar la clave guardada
                stored.pop(k, None)
                patch.pop(k)
            # una clave enmascarada o vacía que vuelve del front no pisa la guardada
            elif k in SECRET_KEYS and (not patch[k] or "•" in str(patch[k])):
                patch.pop(k)
        stored = _merge(stored, patch)
        SETTINGS_FILE.write_text(json.dumps(stored, ensure_ascii=False, indent=2))
        try:
            os.chmod(SETTINGS_FILE, 0o600)
        except OSError:
            pass
    return public_settings(load_settings())


OUTPUT_LANGUAGES = ("en", "es")


def resolve_analysis_language(settings: dict | None) -> str:
    """Idioma en que el modelo escribe los textos libres del análisis: "en", "es" o "auto"
    (= el idioma del transcript). analysis_language "ui" sigue a ui_language."""
    s = settings or {}
    al = str(s.get("analysis_language") or "ui").strip().lower()
    if al == "ui":
        ui = str(s.get("ui_language") or "en").strip().lower()
        return ui if ui in OUTPUT_LANGUAGES else "en"
    return al if al in (*OUTPUT_LANGUAGES, "auto") else "en"


def mask(v: str) -> str:
    if not v:
        return ""
    return "•" * 8 + v[-4:] if len(v) > 8 else "•" * 8


def public_settings(s: dict) -> dict:
    out = deepcopy(s)
    for k in SECRET_KEYS:
        out[k] = mask(out.get(k, ""))
        out[k + "_set"] = bool(s.get(k))
    return out
