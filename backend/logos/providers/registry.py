"""Registro de proveedores. `mock` y `ollama` viven aquí; los de nube (claude-cli, anthropic,
openai, gemini) llegan del paquete externo `logos_providers` (packages/providers) si está
importable: debe exponer `PROVIDERS: dict[str, type[Provider]]`.
"""
from __future__ import annotations

import importlib
import os
import sys

from .base import Provider
from .mock import MockProvider
from .ollama import OllamaProvider

BUILTIN: dict[str, type[Provider]] = {"mock": MockProvider, "ollama": OllamaProvider}
CLOUD_PLACEHOLDERS = {
    "claude-cli": "Claude (CLI with your subscription, personal use only)",
    "anthropic": "Anthropic API",
    "openai": "OpenAI API",
    "gemini": "Google Gemini API",
}
LABELS = {"mock": "Example (no AI)", "ollama": "Ollama (local)", **CLOUD_PLACEHOLDERS}
LOCAL = {"mock", "ollama", "claude-cli"}  # claude-cli corre local pero envía datos a Anthropic


EXTERNAL_ERROR: str = ""  # "" = cargó bien o no está instalado; si no, por qué falló el import


def _external() -> dict[str, type[Provider]]:
    """Proveedores de nube. Distingue "paquete no instalado" (normal) de "instalado pero roto"
    (falta una dependencia, error de sintaxis): lo segundo se muestra en la UI con el error real."""
    global EXTERNAL_ERROR
    extra = os.environ.get("LOGOS_PROVIDERS_PATH")
    if extra and extra not in sys.path:
        sys.path.insert(0, extra)
    try:
        mod = importlib.import_module("logos_providers")
    except ModuleNotFoundError as e:
        if e.name == "logos_providers":
            EXTERNAL_ERROR = ""
        else:
            EXTERNAL_ERROR = f"logos_providers is installed but module '{e.name}' is missing ({e})."
        return {}
    except Exception as e:
        EXTERNAL_ERROR = f"logos_providers is installed but fails to import: {type(e).__name__}: {e}"[:400]
        return {}
    EXTERNAL_ERROR = ""
    return dict(getattr(mod, "PROVIDERS", {}))


def all_providers() -> dict[str, type[Provider]]:
    return {**_external(), **BUILTIN}


def get(name: str, settings: dict) -> Provider:
    cls = all_providers().get(name)
    if cls is None:
        raise KeyError(name)
    return cls(settings)


def describe(settings: dict) -> list[dict]:
    provs = all_providers()
    out = []
    for name in ["mock", "ollama", *CLOUD_PLACEHOLDERS]:
        cls = provs.get(name)
        if cls is None:
            reason = EXTERNAL_ERROR or ("Adapter not installed: uv pip install --python .venv/bin/python "
                                        "-e 'packages/providers[all]'")
            out.append({"name": name, "label": LABELS[name], "capabilities": [], "available": False,
                        "reason": reason, "sends_data_out": name != "mock" and name != "ollama"})
            continue
        try:
            ok, why = cls(settings).available()
        except Exception as e:
            ok, why = False, str(e)
        out.append({"name": name, "label": LABELS.get(name, name), "capabilities": sorted(cls.capabilities),
                    "available": ok, "reason": why, "sends_data_out": name not in ("mock", "ollama")})
    for name, cls in provs.items():  # extras no previstos
        if name not in LABELS:
            out.append({"name": name, "label": name, "capabilities": sorted(cls.capabilities), "available": True,
                        "reason": "", "sends_data_out": True})
    return out
