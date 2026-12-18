"""Piezas compartidas: claves, uso/costo, JSON + validación + 1 reintento de reparación."""
from __future__ import annotations

import base64
import copy
import json
import os
import re
import struct
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from ._compat import HAS_LOGOS, Analysis, AnalysisRequest, Provider, ProviderError

_DOTENV_LOADED = False


def load_dotenv_once() -> None:
    """Carga .env (cwd y carpeta del paquete) SIN pisar variables ya definidas."""
    global _DOTENV_LOADED
    if _DOTENV_LOADED:
        return
    _DOTENV_LOADED = True
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover
        return
    for p in (Path.cwd() / ".env", Path(__file__).resolve().parent.parent / ".env"):
        if p.is_file():
            load_dotenv(p, override=False)


def get_key(*env_names: str, settings: Optional[dict] = None, settings_key: str = "") -> Optional[str]:
    """Clave desde `settings[settings_key]` (así la entrega la app Logos: settings.local.json,
    .env del repo principal o entorno) y si no, desde el entorno/.env de este paquete.
    Nunca se imprime, registra ni incluye en mensajes de error."""
    if settings and settings_key:
        v = settings.get(settings_key)
        if isinstance(v, str) and v.strip() and "•" not in v:  # "•" = valor enmascarado de la UI
            return v.strip()
    load_dotenv_once()
    for n in env_names:
        v = os.environ.get(n)
        if v:
            return v
    return None


def api_error_message(prefix: str, e: Exception, secrets: tuple = ()) -> str:
    """Mensaje para la UI con la causa que da la API (recortada), sin claves."""
    cls = type(e).__name__
    status = getattr(e, "status_code", None) or getattr(e, "code", None)
    detail = str(getattr(e, "message", "") or e)
    for sec in secrets:
        if sec:
            detail = detail.replace(sec, "[key]")
    detail = re.sub(r"(sk-[A-Za-z0-9_\-]{6,}|AIza[0-9A-Za-z_\-]{10,})", "[key]", detail)
    return f"{prefix}: {cls} error" + (f" ({status})" if status else "") + (f": {detail[:300]}" if detail else "")


# ---------------------------------------------------------------- uso y costo
@dataclass
class Usage:
    provider: str = ""
    model: str = ""
    calls: int = 0
    input_tokens: int = 0            # entrada NO cacheada (texto+imagen+audio+video)
    cached_input_tokens: int = 0     # lecturas de caché
    cache_write_tokens: int = 0      # escrituras de caché (Anthropic)
    output_tokens: int = 0           # incluye razonamiento/thinking
    reasoning_tokens: int = 0        # informativo (ya sumado en output_tokens)
    repaired: bool = False
    cost_usd: Optional[float] = None  # estimado con prices.yaml (aproximado)
    cost_note: str = ""

    def add(self, other: "Usage") -> None:
        self.calls += other.calls
        self.input_tokens += other.input_tokens
        self.cached_input_tokens += other.cached_input_tokens
        self.cache_write_tokens += other.cache_write_tokens
        self.output_tokens += other.output_tokens
        self.reasoning_tokens += other.reasoning_tokens

    def to_dict(self) -> dict:
        return asdict(self)


# ---------------------------------------------------------------- JSON
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


class InvalidOutput(Exception):
    def __init__(self, msg: str, raw: str = ""):
        super().__init__(msg)
        self.raw = raw


def extract_json(text: str) -> dict:
    """Saca el objeto JSON de la respuesta (tolera ```json ...``` y texto alrededor)."""
    if not text:
        raise InvalidOutput("empty response", "")
    s = text.strip()
    m = _FENCE.search(s)
    if m:
        s = m.group(1).strip()
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        i, j = s.find("{"), s.rfind("}")
        if i == -1 or j <= i:
            raise InvalidOutput("no JSON object in the response", text)
        try:
            obj = json.loads(s[i : j + 1])
        except json.JSONDecodeError as e:
            raise InvalidOutput(f"invalid JSON: {e}", text)
    if not isinstance(obj, dict):
        raise InvalidOutput("the JSON is not an object", text)
    return obj


def strip_nulls(obj: Any) -> Any:
    """Quita claves con valor None (todo campo opcional del esquema ya tiene default).
    Evita gastar la única reparación en un `"quote": null`."""
    if isinstance(obj, dict):
        return {k: strip_nulls(v) for k, v in obj.items() if v is not None}
    if isinstance(obj, list):
        return [strip_nulls(x) for x in obj]
    return obj


def validate_analysis(obj: dict) -> dict:
    """Valida contra logos.schema.Analysis. Devuelve el dict normalizado."""
    obj = strip_nulls(obj)
    if not HAS_LOGOS or Analysis is None:
        if "speakers" not in obj:
            raise InvalidOutput("missing 'speakers'", json.dumps(obj, ensure_ascii=False)[:2000])
        return obj
    try:
        return Analysis.model_validate(obj).model_dump(mode="json")
    except Exception as e:  # pydantic.ValidationError
        raise InvalidOutput(f"does not match the schema: {e}", json.dumps(obj, ensure_ascii=False)[:4000])


def parse_and_validate(text: str) -> dict:
    return validate_analysis(extract_json(text))


REPAIR_PROMPT = (
    "Your previous response could not be used: {error}\n\n"
    "Fix it and return ONLY the complete JSON object that matches the schema, with no extra text "
    "and no code fences. Previous response (may be truncated):\n{raw}"
)


def repair_message(raw: str, error: str) -> str:
    return REPAIR_PROMPT.format(error=str(error)[:1500], raw=(raw or "")[:12000])


CallFn = Callable[[Optional[str]], "tuple[str, Usage]"]


def run_with_repair(call: CallFn, usage: Usage) -> dict:
    """Llama al modelo; si el JSON no sirve, UN reintento con el error. Suma el uso."""
    text, u = call(None)
    usage.add(u)
    try:
        return parse_and_validate(text)
    except InvalidOutput as e:
        usage.repaired = True
        text2, u2 = call(repair_message(e.raw or text, str(e)))
        usage.add(u2)
        try:
            return parse_and_validate(text2)
        except InvalidOutput as e2:
            raise ProviderError(
                f"The model returned an invalid analysis twice ({str(e2)[:200]})."
            ) from None


def finish(provider: Provider, data: dict, usage: Usage) -> dict:
    """Agrega costo estimado, guarda `last_usage` y adjunta `_meta` (Analysis lo ignora)."""
    from .costs import cost_from_usage

    try:
        usage.cost_usd, usage.cost_note = cost_from_usage(usage)
    except Exception as e:  # precio no listado: no romper el análisis
        usage.cost_usd, usage.cost_note = None, f"no price: {e}"
    provider.last_usage = usage
    out = dict(data)
    out["_meta"] = {"provider": usage.provider, "model": usage.model, "usage": usage.to_dict()}
    return out


# ---------------------------------------------------------------- esquema
def inline_refs(schema: dict) -> dict:
    """Resuelve $ref/$defs (algunas APIs no los aceptan)."""
    schema = copy.deepcopy(schema)
    defs = schema.pop("$defs", None) or schema.pop("definitions", None) or {}

    def res(node: Any, stack: tuple = ()) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                name = node["$ref"].split("/")[-1]
                if name in stack:
                    return {"type": "object"}
                base = res(defs[name], stack + (name,))
                extra = {k: res(v, stack) for k, v in node.items() if k != "$ref"}
                return {**base, **extra}
            return {k: res(v, stack) for k, v in node.items()}
        if isinstance(node, list):
            return [res(x, stack) for x in node]
        return node

    return res(schema)


def strict_schema(schema: dict) -> dict:
    """Variante 'strict' (OpenAI): refs resueltas, additionalProperties false, todo required,
    opcionales como nullable, sin 'default'/'minimum'. Solo se usa si settings['strict_schema']."""
    s = inline_refs(schema)
    drop = {"default", "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "title"}

    def walk(n: Any) -> Any:
        if isinstance(n, dict):
            n = {k: walk(v) for k, v in n.items() if k not in drop}
            if n.get("type") == "object" and "properties" in n:
                req = set(n.get("required", []))
                for k, v in n["properties"].items():
                    if k not in req and "anyOf" not in v:
                        n["properties"][k] = {"anyOf": [v, {"type": "null"}]}
                n["required"] = list(n["properties"].keys())
                n["additionalProperties"] = False
            return n
        if isinstance(n, list):
            return [walk(x) for x in n]
        return n

    return walk(s)


def schema_text(request: AnalysisRequest) -> str:
    return json.dumps(request.json_schema(), ensure_ascii=False)


# ---------------------------------------------------------------- fotogramas
def frame_label(t: float) -> str:
    m, s = divmod(int(t), 60)
    return f"Frame t={t:.1f} s ({m:02d}:{s:02d})"


def b64_file(path: Path) -> str:
    return base64.standard_b64encode(Path(path).read_bytes()).decode("ascii")


def mime_for(path: Path) -> str:
    ext = Path(path).suffix.lower()
    return {".png": "image/png", ".webp": "image/webp", ".gif": "image/gif"}.get(ext, "image/jpeg")


def image_size(path: Path) -> Optional[tuple[int, int]]:
    """(ancho, alto) de JPEG/PNG sin dependencias. None si no se puede leer."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return None
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        return w, h
    if data[:2] == b"\xff\xd8":
        i = 2
        while i < len(data) - 9:
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                h, w = struct.unpack(">HH", data[i + 5 : i + 9])
                return w, h
            seg = struct.unpack(">H", data[i + 2 : i + 4])[0]
            i += 2 + seg
    return None


def setting(provider: Provider, request: AnalysisRequest, key: str, default: Any) -> Any:
    """Opción del proveedor. Orden: settings[<nombre_proveedor>][key] (request y luego proveedor),
    después la clave plana en request.settings / provider.settings, y al final el default.
    La app Logos pasa sus ajustes completos como settings: usa el sub-dict por proveedor
    (p. ej. settings["openai"] = {"reasoning_effort": "medium"}) para no chocar con otras claves."""
    sources = (request.settings or {}, provider.settings or {})
    for src in sources:
        sub = src.get(provider.name)
        if isinstance(sub, dict) and key in sub:
            return sub[key]
    for src in sources:
        if key in src:
            return src[key]
    return default
