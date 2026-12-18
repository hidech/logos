"""Orquesta la etapa de análisis: arma el AnalysisRequest, llama al proveedor, valida y guarda.

Salida: data/<id>/analysis/<proveedor>__<modelo>.json  y  data/<id>/analysis/latest.json
"""
from __future__ import annotations

import json
import re
import time
import unicodedata
from pathlib import Path

from .providers import registry
from .pipeline.runner import title_hint
from .providers.base import AnalysisRequest, Frame, ProviderError
from .config import resolve_analysis_language
from .schema import Analysis, normalize_analysis, normalize_legacy

EXAMPLE_PROVIDERS = {"mock"}


def _read(p: Path, default=None):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):  # ausente, no es carpeta, JSON roto
        return default


def build_request(d: Path, settings: dict, provider: str, model: str | None, mode: str | None) -> AnalysisRequest:
    meta = _read(d / "meta.json", {})
    turns = _read(d / "turns.json", [])
    tr = _read(d / "transcript.json", {})
    frames = [Frame(t=f["t"], path=d / "frames" / f["file"]) for f in _read(d / "frames.json", [])]
    speakers = [{"id": k, **v} for k, v in sorted((meta.get("speakers") or {}).items())]
    return AnalysisRequest(
        video_id=meta.get("id", d.name),
        duration_s=meta.get("duration_s", 0.0),
        language=tr.get("language") or "",
        speakers=speakers,
        turns=[{k: v for k, v in t.items() if k != "words"} for t in turns],
        segments=turns,
        signals={"audio": _read(d / "signals_audio.json", {}), "nonverbal": _read(d / "signals_nonverbal.json", {})},
        frames=frames,
        video_path=d / "video.mp4",
        mode=mode or settings.get("mode", "transcript+frames"),
        model=model or settings.get("models", {}).get(provider, ""),
        settings=settings,
        max_frames=int(settings.get("max_frames_to_ai", 12)),
        title=title_hint(meta),
        output_language=resolve_analysis_language(settings),
    )


def run_analysis(d: Path, settings: dict, provider: str, model: str | None = None, mode: str | None = None) -> dict:
    try:
        prov = registry.get(provider, settings)
    except KeyError:
        raise ProviderError(registry.EXTERNAL_ERROR or f"Provider '{provider}' is not installed.") from None
    req = build_request(d, settings, provider, model, mode)
    if not any((t.get("text") or "").strip() for t in req.turns):
        raise ProviderError("The transcript is empty: there is nothing to analyze. Does the video have speech? Check "
                            "that the audio is audible and the language in Settings, then transcribe again.")
    if req.mode == "video" and "video" not in prov.capabilities:
        req.mode = "transcript+frames"
    t0 = time.time()
    raw = prov.analyze(req)
    meta_extra = raw.pop("_meta", {}) if isinstance(raw, dict) else {}
    parsed = Analysis.model_validate(raw).model_dump()
    grounding = ground(parsed, req.segments)
    dropped = 0
    if not req.nonverbal_available():
        # sin señales corporales medidas, una observación de postura/gesto/mirada no tiene base: fuera
        for sp in parsed["speakers"]:
            keep = [o for o in sp["nonverbal_observations"] if not is_body_observation(o)]
            dropped += len(sp["nonverbal_observations"]) - len(keep)
            sp["nonverbal_observations"] = keep
    meta_extra["nonverbal_dropped_unsupported"] = dropped
    meta_extra["grounding"] = grounding
    out = {
        "provider": provider,
        "model": req.model or ("rules" if provider == "mock" else ""),
        "mode": req.mode,
        "is_example": provider in EXAMPLE_PROVIDERS,
        "created": time.time(),
        "seconds": round(time.time() - t0, 1),
        "provider_meta": meta_extra,
        "analysis": parsed,
    }
    _suggest_speakers(d, parsed)
    adir = d / "analysis"
    adir.mkdir(exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", f"{provider}__{req.model or 'default'}")
    (adir / f"{slug}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    (adir / "latest.json").write_text(json.dumps({"file": f"{slug}.json"}))
    return {"proveedor": provider, "modelo": out["model"], "segundos": out["seconds"]}


# Observaciones corporales (postura/gesto/mirada). Español: subcadena (como antes). Inglés: inicio de
# palabra (\b), para que "body" no calce en "nobody" ni "arm" en "alarm"; "smil"/"lean" siguen siendo prefijos.
BODY_WORDS_ES = ("postura", "gesto", "mirada", "contacto visual", "cabeza", "mano", "brazo", "sonr",
                 "ceño", "cuerpo", "inclin", "erguid", "ojos")
BODY_WORDS_EN = re.compile(r"\b(posture|gestur|gaze|eye contact|eyes?\b|head\b|hands?\b|arms?\b|smil|frown|"
                           r"body\b|lean|upright)", re.I)


def is_body_observation(o: dict) -> bool:
    """¿Habla de cuerpo (postura, gestos, mirada)? Sin señales no verbales medidas no tiene base."""
    txt = f"{o.get('observation', '')} {o.get('related_signal', '')}".lower()
    return any(w in txt for w in BODY_WORDS_ES) or bool(BODY_WORDS_EN.search(txt))


def _norm(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", (s or "").lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.findall(r"\w+", s)


def _find_quote(quote: str, turns: list[dict], speaker: str | None, near: float | None):
    """Busca la cita en los turnos (del hablante si se sabe). Devuelve el segundo de la palabra donde
    empieza el tramo que calza, o None. Tolerante: basta con k=min(4, largo) palabras seguidas."""
    q = _norm(quote)
    if not q:
        return None
    k = min(4, len(q))
    seq = []  # (token, segundo) de todos los turnos candidatos
    for t in turns:
        if speaker and t.get("speaker") != speaker:
            continue
        for w in t.get("words") or []:
            for tok in _norm(w["w"]):
                seq.append((tok, w["start"]))
        seq.append(("\u241f", None))  # separador de turno
    toks = [x[0] for x in seq]
    for off in range(0, len(q) - k + 1):  # prueba ventanas de la cita hasta que una calce
        probe = q[off:off + k]
        hits = [seq[i][1] for i in range(len(toks) - k + 1) if toks[i:i + k] == probe]
        if hits:
            return min(hits, key=lambda c: abs(c - near)) if near is not None else hits[0]
    return None


def ground(parsed: dict, turns: list[dict]) -> dict:
    """Ancla lo que dice el modelo al transcript (determinista):
    - si la cita existe, el segundo pasa a ser el de la cita (el modelo suele errar el t);
    - si la cita no existe, se marca quote_found=False (la UI lo avisa);
    - preguntas: la respuesta debe venir DESPUÉS de la pregunta; si no, se busca el primer turno
      del que responde tras la pregunta, o se deja sin tiempo."""
    stats = {"citas": 0, "encontradas": 0, "t_corregidos": 0, "respuestas_reordenadas": 0}

    def fix(item, tkey, speaker):
        if not item.get("quote"):
            return
        stats["citas"] += 1
        t = _find_quote(item["quote"], turns, speaker, item.get(tkey))
        if t is None:
            t = _find_quote(item["quote"], turns, None, item.get(tkey))
        item["quote_found"] = t is not None
        if t is not None:
            stats["encontradas"] += 1
            if item.get(tkey) is None or abs(item[tkey] - t) > 3:
                stats["t_corregidos"] += 1
                item[tkey] = round(t, 2)

    for sp in parsed.get("speakers", []):
        sid = sp["speaker_id"]
        for a in sp.get("key_arguments", []):
            fix(a, "t_start", sid)
        for f in sp.get("fallacies", []):
            fix(f, "t", sid)
        for x in sp.get("tactics", []):
            fix(x, "t", sid)
    for q in parsed.get("questions", []):
        qq = {"quote": q.get("question_quote"), "t": q.get("question_t")}
        fix(qq, "t", q.get("question_speaker"))
        q["question_t"], q["question_found"] = qq["t"], qq.get("quote_found", False)
        aa = {"quote": q.get("answer_quote"), "t": q.get("answer_t")}
        fix(aa, "t", q.get("answer_speaker"))
        q["answer_t"], q["answer_found"] = aa["t"], aa.get("quote_found", False)
        if q.get("answer_t") is not None and q["answer_t"] < q["question_t"]:
            stats["respuestas_reordenadas"] += 1
            nxt = next((t for t in turns if t["speaker"] == q["answer_speaker"] and t["start"] >= q["question_t"]), None)
            q["answer_t"] = round(nxt["start"], 2) if nxt else None
            q["answer_found"] = False
    return stats


def _suggest_speakers(d: Path, parsed: dict) -> None:
    """Si el usuario no puso nombre/cosmovisión, usar lo que propuso el modelo (editable en la UI)."""
    mp = d / "meta.json"
    meta = _read(mp, {})
    changed = False
    for sp in parsed.get("speakers", []):
        m = meta.get("speakers", {}).get(sp["speaker_id"])
        if not m:
            continue
        dn = (sp.get("display_name") or "").strip()
        if not m.get("name") and dn and dn not in (sp["speaker_id"], m.get("label")) and not dn.lower().startswith(("hablante", "speaker", "s1", "s2")):
            m["name"], m["name_source"], changed = dn[:60], "modelo", True
        # la cosmovisión NO se guarda como dato del usuario: queda solo como sugerencia del modelo
        wv = normalize_legacy(sp["worldview_tags"][0], "worldview") if sp.get("worldview_tags") else None
        if wv and m.get("worldview_suggested") != wv:
            m["worldview_suggested"], changed = wv, True
    if meta.pop("analysis_outdated", None):
        changed = True
    if changed:
        mp.write_text(json.dumps(meta, ensure_ascii=False, indent=1))


def list_analyses(d: Path) -> list[dict]:
    adir = d / "analysis"
    res = []
    for f in sorted(adir.glob("*.json")) if adir.exists() else []:
        if f.name == "latest.json":
            continue
        a = _read(f, {})
        res.append({"file": f.name, "provider": a.get("provider"), "model": a.get("model"),
                    "created": a.get("created"), "is_example": a.get("is_example")})
    return res


def load_analysis(d: Path, file: str | None = None) -> dict | None:
    adir = d / "analysis"
    if file is None:
        latest = _read(adir / "latest.json")
        file = latest.get("file") if isinstance(latest, dict) else None
        if not isinstance(file, str):
            return None
    if "/" in file or ".." in file:
        return None
    rep = _read(adir / file)
    if isinstance(rep, dict) and isinstance(rep.get("analysis"), dict):
        normalize_analysis(rep["analysis"])  # análisis viejos (enums en español) se sirven en inglés
    return rep


def estimate_cost(duration_s: float, transcript_chars: int, n_frames: int, pricing: dict, mode: str) -> dict:
    """Costo aproximado (USD). Fórmula visible en la UI. Precios = los que el usuario configuró."""
    p_in, p_out = pricing.get("in"), pricing.get("out")
    tpi, tpv = pricing.get("tokens_per_image"), pricing.get("tokens_per_video_s")
    text_tokens = transcript_chars / 3.5 + 2500          # transcript + instrucciones + esquema
    if mode == "video":
        media_tokens = (tpv or 0) * duration_s
    else:
        media_tokens = (tpi or 0) * n_frames
    out_tokens = 4000
    known = p_in is not None and p_out is not None and (tpi is not None or mode == "video") and (tpv is not None or mode != "video")
    usd = ((text_tokens + media_tokens) * (p_in or 0) + out_tokens * (p_out or 0)) / 1_000_000 if known else None
    return {"input_tokens": int(text_tokens + media_tokens), "output_tokens": out_tokens,
            "usd": None if usd is None else round(usd, 4), "prices_known": known,
            "formula": "(text_tokens + media_tokens) × input_price + output_tokens × output_price",
            "note": "approximate, verify it"}
