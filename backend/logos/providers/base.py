"""Interfaz común de proveedores de IA.

Contrato (estable; los adaptadores externos de packages/providers lo implementan igual):

    class MiProveedor(Provider):
        name = "mi-proveedor"
        capabilities = {"text", "image"}          # subconjunto de CAPABILITIES
        def analyze(self, request: AnalysisRequest) -> dict: ...

- `analyze` devuelve un dict CRUDO con la forma de `logos.schema.Analysis`.
  Quien llama lo valida con `Analysis.model_validate` (no hace falta validar adentro,
  pero sí conviene reintentar una vez si el modelo devolvió JSON inválido).
- `request.mode == "video"` solo llega si "video" está en `capabilities` y el usuario
  eligió "enviar video completo"; si no, llega "transcript+frames".
- Nunca registrar (log/print) claves ni el contenido de `settings` de secretos.
- Errores esperables (falta clave, modelo no instalado, cuota) -> `ProviderError` con
  mensaje en inglés apto para mostrar en la UI.
- Idioma de salida: `request.system_prompt()` ya le dice al modelo en qué idioma escribir
  (ajustes ui_language / analysis_language); los adaptadores no tienen que hacer nada más.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar, Literal, Optional

from ..config import resolve_analysis_language
from ..schema import ANSWER_VERDICTS, NONVERBAL_LABEL, ROLES, analysis_json_schema

CAPABILITIES = frozenset({"text", "image", "video"})
Mode = Literal["transcript+frames", "video"]


class ProviderError(RuntimeError):
    """Error con mensaje para el usuario (en inglés)."""


@dataclass
class Frame:
    t: float            # segundo del video
    path: Path          # jpg en disco (data/<id>/frames/...)


@dataclass
class AnalysisRequest:
    video_id: str
    duration_s: float
    language: str                               # idioma del transcript: "es", "en", ... ("" = desconocido)
    speakers: list[dict[str, Any]]              # [{"id":"S1","label":"Speaker 1","name":""}]
    turns: list[dict[str, Any]]                 # [{"speaker":"S1","start":..,"end":..,"text":..}]
    segments: list[dict[str, Any]]              # transcript con palabras: {"start","end","text","speaker","words":[{"w","start","end"}]}
    signals: dict[str, Any]                     # señales medidas (audio + no verbal), ver pipeline/signals.py
    frames: list[Frame] = field(default_factory=list)
    video_path: Optional[Path] = None           # proxy mp4 H.264/AAC
    mode: Mode = "transcript+frames"
    model: str = ""
    settings: dict[str, Any] = field(default_factory=dict)   # opciones del proveedor (claves incluidas: NO loguear)
    max_frames: int = 12                        # tope de imágenes a enviar en modo transcript+frames
    title: str = ""                             # título del video: pista de nombres propios (puede ir vacío)
    output_language: str = ""                   # "en" | "es" | "auto" (= idioma del transcript); "" = según settings

    # --- helpers compartidos para que todos los proveedores pidan lo mismo ---
    def json_schema(self) -> dict:
        """Esquema con los ids reales: obliga a analizar a TODOS los hablantes (gemma4:12b
        devolvía solo uno) y a usar ids válidos."""
        schema = analysis_json_schema()
        ids = [s["id"] for s in self.speakers]
        if ids:
            sp = schema["properties"]["speakers"]
            sp["minItems"] = sp["maxItems"] = len(ids)
            schema["$defs"]["SpeakerAnalysis"]["properties"]["speaker_id"]["enum"] = ids
            for k in ("question_speaker", "answer_speaker"):
                schema["$defs"]["QuestionAnswer"]["properties"][k]["enum"] = ids
        return schema

    def nonverbal_available(self) -> bool:
        return (self.signals or {}).get("nonverbal", {}).get("status") == "ok"

    def output_lang(self) -> str:
        """Idioma de los textos libres del análisis: "en", "es" o "auto" (el del transcript)."""
        ol = (self.output_language or "").strip().lower()
        return ol if ol in ("en", "es", "auto") else resolve_analysis_language(self.settings)

    def system_prompt(self) -> str:
        return build_system_prompt(self.output_lang())

    def user_prompt(self, include_frames_note: bool = False) -> str:
        return build_user_prompt(self, include_frames_note)

    def selected_frames(self) -> list[Frame]:
        if len(self.frames) <= self.max_frames:
            return list(self.frames)
        step = len(self.frames) / self.max_frames
        return [self.frames[int(i * step)] for i in range(self.max_frames)]


class Provider:
    name: ClassVar[str] = "base"
    capabilities: ClassVar[frozenset[str] | set[str]] = frozenset({"text"})

    def __init__(self, settings: Optional[dict[str, Any]] = None):
        self.settings = settings or {}

    def available(self) -> tuple[bool, str]:
        """(disponible, motivo). Barato: no debe llamar al modelo."""
        return True, ""

    def analyze(self, request: AnalysisRequest) -> dict:  # pragma: no cover - abstracto
        raise NotImplementedError


LANGUAGE_NAMES = {"en": "English", "es": "Spanish (neutral Latin American Spanish)"}


def _q(values) -> str:
    return " | ".join(f'"{v}"' for v in values)


def output_language_rule(lang: str) -> str:
    """Regla de idioma de salida para el prompt. lang: "en" | "es" | "auto"."""
    target = LANGUAGE_NAMES.get(lang) or "the same language as the transcript"
    return (f"- Write every free-text field (summary, topic, thesis, claims, explanations, descriptions, "
            f"lessons, chapter titles, etc.) in {target}. Quotes (quote, question_quote, answer_quote) are "
            "ALWAYS verbatim, in the original language of the transcript: never translate them. Enum values "
            "from the schema (role, worldview_tags, evidence type, fallacy name, verdict) are always written "
            "exactly as the schema lists them, in English.")


def build_system_prompt(lang: str = "en") -> str:
    return f"""You are a debate analyst and public-speaking coach. You analyze debates about \
Christianity / Jesus versus other worldviews (atheism, agnosticism, Judaism, Islam, etc.) \
so that a student can learn to debate better.

Strict rules:
{output_language_rule(lang)}
- Do NOT declare who "is right" or who "won". Analyze structure, evidence and technique.
- Be fair to both sides: identify the strengths and fallacies of ALL speakers with the same rigor.
- Every argument, fallacy or moment must carry the exact second (t) taken from the transcript.
- Quotes (quote) must be verbatim from the transcript; if there is no exact quote, leave quote empty.
- Do not state emotions or intentions as facts. Non-verbal observations must rely on the measured \
signals you are given (name the signal in related_signal) and carry the label \
"{NONVERBAL_LABEL}". The science on inferring emotions from body language is weak.
- Fallacies: use ONLY the labels allowed by the schema; each one with a verbatim quote, t and a \
confidence between 0 and 1 (below 0.5 if doubtful). They are POSSIBLE fallacies, not verdicts.
- steelman: for EVERY speaker, the strongest and most charitable version of their position, as \
its best advocate would defend it: thesis, 2 to 4 premises and the moments (t) where they defend \
it best. Same effort for everyone.
- role: "{ROLES[1]}" if the speaker only introduces, gives the floor or moderates; "{ROLES[0]}" if \
they defend a position. Do NOT invent a thesis, fallacies or a steelman for a moderator: leave them empty.
- chapters: split the debate into 3 to 8 consecutive thematic blocks (short title, t_start, t_end).
- questions: pair every real question addressed to the opponent with what the opponent answered; \
verdict = {_q(ANSWER_VERDICTS)}; if they evade, describe the tactic; \
include both quotes, both t values and a confidence from 0 to 1.
- In counter_arguments, propose honest responses the student could use, without inventing \
sources; in sources_hint, suggest TYPES of sources to verify, not made-up citations.
- Be thorough: for EVERY speaker extract 2 to 5 key_arguments, the evidence they use, their \
tactics and ALL the possible fallacies you see (check each turn against the schema's list of labels). \
Go through each turn one by one before answering.
- lessons: concrete lessons for the student, each with a practicable exercise (drill).
- Reply ONLY with valid JSON that follows the schema."""


# Compatibilidad: constante con el prompt por defecto (salida en inglés).
SYSTEM_PROMPT = build_system_prompt("en")


def _fmt_t(t: float) -> str:
    m, s = divmod(int(t), 60)
    return f"{m:02d}:{s:02d}"


def build_user_prompt(req: AnalysisRequest, include_frames_note: bool = False, max_chars: int = 60000) -> str:
    names = {s["id"]: (s.get("name") or s.get("label") or s["id"]) for s in req.speakers}
    lines = []
    for turn in req.turns:
        who = names.get(turn["speaker"], turn["speaker"])
        lines.append(f"[t={turn['start']:.1f} {_fmt_t(turn['start'])}] {turn['speaker']} ({who}): {turn['text'].strip()}")
    transcript = "\n".join(lines)
    if len(transcript) > max_chars:
        transcript = transcript[:max_chars] + "\n[... transcript truncated for length ...]"

    import json
    signals = json.dumps(_compact_signals(req.signals), ensure_ascii=False)
    parts = [
        f"Video duration: {req.duration_s:.0f} s. Transcript language: {req.language or 'unknown'}.",
        "Speakers (diarization ids): " + ", ".join(f"{k} = {v}" for k, v in names.items()),
    ]
    if (req.title or "").strip():
        parts.append(
            f'Video title: "{req.title.strip()[:200]}". ' f"If the title contains proper names and the transcript "
            "misspells them (a speech-recognition error, e.g. 'Arun Ra' for 'Aron Ra'), use the title's spelling in "
            "display_name and in your texts. Do NOT invent names that appear neither in the title nor in the "
            "transcript, and do NOT assign a name to a speaker unless there is evidence of who they are. Quotes "
            "(quote) are copied exactly as they appear in the transcript, without corrections."
        )
    parts += [
        "MEASURED signals (deterministic, not interpretation):",
        signals,
        "Transcript by turns:",
        transcript,
    ]
    if not req.nonverbal_available():
        parts.append(
            "There are NO measured non-verbal signals for this video (module unavailable or no people detected). "
            "In nonverbal_observations use ONLY measured voice signals (pace, pauses, filler words, "
            "interruptions, speaking time). Do not describe posture, gestures or gaze."
        )
    if include_frames_note:
        parts.append(
            "Sampled frames are attached in order; each one states its second t. "
            "Use them only for cautious non-verbal observations."
        )
    parts.append("Return the analysis as JSON following the schema.")
    return "\n\n".join(parts)


def _compact_signals(signals: dict) -> dict:
    """Quita series largas (por segundo) para no inflar el prompt; deja resúmenes."""
    out: dict = {}
    for k, v in (signals or {}).items():
        if isinstance(v, dict):
            out[k] = _compact_signals(v)
        elif isinstance(v, list) and len(v) > 20:
            out[k] = f"<series of {len(v)} values omitted>"
        else:
            out[k] = v
    return out
