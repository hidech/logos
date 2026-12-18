"""Gancho para las señales no verbales (paquete hermano `logos_nonverbal`, packages/nonverbal).

Si el paquete no está instalado, la etapa devuelve status "no_disponible" y la app sigue.
Instalar: uv pip install --python .venv/bin/python -e packages/nonverbal  (+ packages/nonverbal/scripts/fetch_models.sh)
"""
from __future__ import annotations

import importlib.util


def available() -> bool:
    return importlib.util.find_spec("logos_nonverbal") is not None


def empty(reason: str) -> dict:
    return {"kind": "medido", "status": "no_disponible", "reason": reason, "personas": {}}
