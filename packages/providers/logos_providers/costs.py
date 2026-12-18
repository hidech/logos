"""Estimador de costo por proveedor. Precios en prices.yaml (editable, aproximados).

- `cost_from_usage(usage)`: costo de una corrida real con los tokens que reportó la API.
- `estimate(...)`: costo previsto ANTES de correr, con la aritmética escrita paso a paso.
"""
from __future__ import annotations

import datetime as _dt
import math
import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

import yaml

PRICES_PATH = Path(os.environ.get("LOGOS_PRICES", Path(__file__).with_name("prices.yaml")))


@lru_cache(maxsize=4)
def _load(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def prices() -> dict:
    return _load(str(PRICES_PATH))


def model_prices(provider: str, model: str, on: Optional[_dt.date] = None) -> dict:
    """Precios del modelo (resuelve periodos con fecha)."""
    p = prices().get(provider) or {}
    models = p.get("models") or {}
    if model not in models:
        raise KeyError(f"{provider}/{model} is not in prices.yaml")
    m = dict(models[model])
    periods = m.pop("periods", None)
    if periods:
        on = on or _dt.date.today()
        chosen = None
        for per in periods:
            start, end = per.get("from"), per.get("until")
            if (start is None or on >= start) and (end is None or on <= end):
                chosen = per
        m.update({k: v for k, v in (chosen or periods[-1]).items() if k not in ("from", "until")})
    return m


def _tier(m: dict, prompt_tokens: int) -> tuple[dict, str]:
    thr = m.get("long_threshold")
    if thr and prompt_tokens > thr and m.get("long"):
        return {**m, **m["long"]}, f" (long-context tier: prompt > {thr:,} tokens)"
    return m, ""


def cost_from_usage(usage) -> tuple[Optional[float], str]:
    if usage.provider == "claude-cli":
        return None, prices()["claude-cli"]["note"]
    m = model_prices(usage.provider, usage.model)
    prompt = usage.input_tokens + usage.cached_input_tokens + usage.cache_write_tokens
    m, tier_note = _tier(m, prompt)
    inp, out = m["input"], m["output"]
    cr = m.get("cache_read", inp)
    cw = m.get("cache_write", inp)
    cost = (
        usage.input_tokens * inp
        + usage.cached_input_tokens * cr
        + usage.cache_write_tokens * cw
        + usage.output_tokens * out
    ) / 1_000_000
    note = (
        f"{usage.input_tokens:,}×${inp} + {usage.cached_input_tokens:,}×${cr} (cache read) + "
        f"{usage.cache_write_tokens:,}×${cw} (cache write) + {usage.output_tokens:,}×${out} (output), "
        f"per 1M tokens{tier_note}. Approximate: verify it at {prices()[usage.provider]['source']}"
    )
    return round(cost, 6), note


# ---------------------------------------------------------------- estimación previa
# Supuestos por defecto para un debate (editables por parámetro):
DEFAULT_PROMPT_TOKENS = 4_000      # system prompt + esquema JSON + señales medidas
TRANSCRIPT_TOKENS_PER_MIN = 350    # ~150 palabras/min habladas × ~1.6 tokens/palabra + marcas de tiempo
DEFAULT_OUTPUT_TOKENS = 8_000      # JSON del análisis (~5k) + razonamiento (~3k)


def anthropic_image_tokens(w: int, h: int) -> int:
    cfg = prices()["anthropic"]["image_tokens"]
    patch, max_edge, max_tok = cfg["patch_px"], cfg["max_long_edge"], cfg["max_tokens"]
    scale = min(1.0, max_edge / max(w, h))
    w2, h2 = w * scale, h * scale
    tok = math.ceil(w2 / patch) * math.ceil(h2 / patch)
    while tok > max_tok:  # baja hasta caber en el tope
        w2, h2 = w2 * 0.98, h2 * 0.98
        tok = math.ceil(w2 / patch) * math.ceil(h2 / patch)
    return tok


def openai_image_tokens(w: int, h: int) -> int:
    """Aproximación: escala por área desde el ejemplo oficial (768x432 ~ 404 tokens)."""
    ref = prices()["openai"]["image_tokens"]["tokens_per_768x432_frame"]
    return math.ceil(ref * (w * h) / (768 * 432))


def estimate(
    provider: str,
    model: str,
    duration_s: float = 600,
    mode: str = "transcript+frames",
    n_frames: int = 12,
    frame_size: tuple[int, int] = (1280, 720),
    output_tokens: int = DEFAULT_OUTPUT_TOKENS,
    prompt_tokens: int = DEFAULT_PROMPT_TOKENS,
    video_fraction_read: float = 1.0,
    gemini_low_res: bool = True,
    on: Optional[_dt.date] = None,
) -> dict:
    """Costo previsto con aritmética. Devuelve {usd, input_tokens, output_tokens, steps:[...]}."""
    if provider == "claude-cli":
        return {"usd": None, "input_tokens": None, "output_tokens": None,
                "steps": [prices()["claude-cli"]["note"]]}
    steps: list[str] = []
    minutes = duration_s / 60
    transcript = math.ceil(minutes * TRANSCRIPT_TOKENS_PER_MIN)
    steps.append(f"transcript: {minutes:g} min × {TRANSCRIPT_TOKENS_PER_MIN} tokens/min = {transcript:,}")
    steps.append(f"fixed prompt (system + schema + signals): {prompt_tokens:,}")
    media = 0
    if mode == "video":
        if provider == "gemini":
            vt = prices()["gemini"]["video_tokens"]
            per_frame = vt["tokens_per_frame_low"] if gemini_low_res else vt["tokens_per_frame_default"]
            per_s = per_frame * vt["fps"] + vt["audio_tokens_per_second"]
            media = math.ceil(duration_s * per_s)
            steps.append(
                f"native video: {duration_s:g} s × ({per_frame} tokens/frame × {vt['fps']} fps + "
                f"{vt['audio_tokens_per_second']} audio) = {duration_s:g} × {per_s} = {media:,}"
            )
        elif provider == "openai":
            o = prices()["openai"]
            per_frame = o["image_tokens"]["tokens_per_768x432_frame"]
            secs = duration_s * video_fraction_read
            media = math.ceil(secs * (per_frame + o["audio_tokens_per_second"]))
            steps.append(
                f"video_read (the model decides how much it reads; assuming {video_fraction_read:.0%} at 1 fps, 768x432): "
                f"{secs:g} s × ({per_frame} image + {o['audio_tokens_per_second']} audio) = {media:,}"
            )
        else:
            raise ValueError(f"{provider} does not accept full video")
    elif n_frames:
        w, h = frame_size
        if provider == "anthropic":
            per = anthropic_image_tokens(w, h)
            rule = f"ceil({w}/28)×ceil({h}/28)"
        elif provider == "openai":
            per = openai_image_tokens(w, h)
            rule = f"404 × ({w}×{h})/(768×432), approx."
        else:  # gemini: supuesto 258 por imagen
            per = prices()["gemini"]["video_tokens"]["tokens_per_frame_default"]
            rule = "258 per image, assumed"
        media = n_frames * per
        steps.append(f"frames: {n_frames} × {per:,} ({rule}) = {media:,}")
    input_tokens = prompt_tokens + transcript + media
    steps.append(f"total input: {prompt_tokens:,} + {transcript:,} + {media:,} = {input_tokens:,}")
    m, tier_note = _tier(model_prices(provider, model, on), input_tokens)
    usd = (input_tokens * m["input"] + output_tokens * m["output"]) / 1_000_000
    steps.append(
        f"cost: {input_tokens:,} × ${m['input']}/1M + {output_tokens:,} × ${m['output']}/1M"
        f" = ${input_tokens * m['input'] / 1e6:.4f} + ${output_tokens * m['output'] / 1e6:.4f}"
        f" = ${usd:.4f}{tier_note}"
    )
    steps.append("APPROXIMATE: verify it against the source in prices.yaml and the actual usage the API reports.")
    return {"usd": round(usd, 4), "input_tokens": input_tokens, "output_tokens": output_tokens, "steps": steps}
