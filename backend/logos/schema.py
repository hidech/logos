"""Esquema del informe de análisis (salida de la capa de IA).

Todo proveedor devuelve un dict que se valida con `Analysis.model_validate`.
`analysis_json_schema()` es lo que se le pasa al modelo para restringir la salida.

Reglas de honestidad que el esquema hace explícitas:
- No hay campo de "ganador": la app nunca dictamina quién tiene la razón.
- Las observaciones no verbales llevan siempre la etiqueta fija `NONVERBAL_LABEL`.
- Las falacias llevan confianza (baja/media/alta): son interpretaciones, no hechos.

Los valores enum son IDs estables en inglés (los usa el frontend). Los análisis guardados con
la versión anterior traen valores en español: `normalize_legacy` / `normalize_analysis` los
traducen al leer (sin reescribir el archivo).
"""
from __future__ import annotations

import unicodedata
from typing import Literal, Optional, get_args

from pydantic import BaseModel, Field, field_validator, model_validator

NONVERBAL_LABEL = "model observation (not a fact)"
MODEL_OUTPUT_LABEL = "model output (interpretation, not a fact)"

Worldview = Literal["christianity", "atheism", "agnosticism", "judaism", "gnosticism", "islam", "other"]

# Lista corta y cerrada: el modelo elige una etiqueta; la UI la muestra como "posible falacia".
FallacyLabel = Literal[
    "ad hominem", "straw man", "ad populum", "appeal to authority", "false dilemma",
    "slippery slope", "begging the question", "hasty generalization", "false cause",
    "tu quoque", "appeal to ignorance", "red herring", "equivocation", "other",
]
AnswerVerdict = Literal["answers", "evades", "answers something else"]
EvidenceType = Literal[
    "scripture", "history", "science", "philosophy", "experience", "statistics", "authority", "other"
]
Role = Literal["debater", "moderator", "other"]

WORLDVIEWS: tuple[str, ...] = get_args(Worldview)
FALLACY_LABELS: tuple[str, ...] = get_args(FallacyLabel)
ANSWER_VERDICTS: tuple[str, ...] = get_args(AnswerVerdict)
EVIDENCE_TYPES: tuple[str, ...] = get_args(EvidenceType)
ROLES: tuple[str, ...] = get_args(Role)


# ---------------------------------------------------------------- valores legados (español) -> inglés

def _key(v: str) -> str:
    """minúsculas, sin acentos, espacios colapsados: 'Ateísmo ' == 'ateismo'."""
    s = unicodedata.normalize("NFKD", str(v).strip().lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def _legacy(pairs: dict[str, str]) -> dict[str, str]:
    return {_key(k): v for k, v in pairs.items()}


LEGACY: dict[str, dict[str, str]] = {
    "worldview": _legacy({
        "cristianismo": "christianity", "ateísmo": "atheism", "agnosticismo": "agnosticism",
        "judaísmo": "judaism", "gnosticismo": "gnosticism", "islam": "islam", "otro": "other", "otra": "other",
    }),
    "fallacy": _legacy({
        "ad hominem": "ad hominem", "hombre de paja": "straw man", "ad populum": "ad populum",
        "apelación a la autoridad": "appeal to authority", "falso dilema": "false dilemma",
        "pendiente resbaladiza": "slippery slope", "petición de principio": "begging the question",
        "generalización apresurada": "hasty generalization", "causa falsa": "false cause",
        "tu quoque": "tu quoque", "apelación a la ignorancia": "appeal to ignorance",
        "pista falsa": "red herring", "equívoco": "equivocation", "otra": "other", "otro": "other",
    }),
    "verdict": _legacy({"responde": "answers", "evade": "evades", "responde a otra cosa": "answers something else"}),
    "evidence": _legacy({
        "escritura": "scripture", "historia": "history", "ciencia": "science", "filosofía": "philosophy",
        "experiencia": "experience", "estadística": "statistics", "autoridad": "authority", "otro": "other",
        "otra": "other",
    }),
    "role": _legacy({"debatiente": "debater", "moderador": "moderator", "otro": "other", "otra": "other"}),
    "label": {
        "observación del modelo (no es un hecho)": NONVERBAL_LABEL,
        "salida del modelo (interpretación, no un hecho)": MODEL_OUTPUT_LABEL,
    },
}
_ALLOWED = {"worldview": WORLDVIEWS, "fallacy": FALLACY_LABELS, "verdict": ANSWER_VERDICTS,
            "evidence": EVIDENCE_TYPES, "role": ROLES}


def normalize_legacy(value, kind: str):
    """Valor del enum `kind` (worldview|fallacy|verdict|evidence|role|label) en su ID inglés.

    Acepta el ID inglés (con otras mayúsculas/espacios) o el valor español de versiones anteriores.
    Un valor desconocido se devuelve TAL CUAL (el validador decide si lo rechaza o lo pasa a "other");
    así un texto libre del usuario (cosmovisión escrita a mano) no se pierde."""
    if not isinstance(value, str):
        return value
    if kind == "label":
        return LEGACY["label"].get(value.strip(), value)
    k = _key(value)
    if k in _ALLOWED[kind]:
        return k
    return LEGACY[kind].get(k, value)


def normalize_analysis(analysis: dict) -> dict:
    """Traduce EN SITIO los enums legados de un análisis ya validado (dict guardado en disco).

    No revalida con `Analysis` (perdería campos agregados después, como quote_found)."""
    if not isinstance(analysis, dict):
        return analysis
    for sp in analysis.get("speakers") or []:
        if not isinstance(sp, dict):
            continue
        if "role" in sp:
            sp["role"] = normalize_legacy(sp["role"], "role")
        if isinstance(sp.get("worldview_tags"), list):
            sp["worldview_tags"] = [normalize_legacy(w, "worldview") for w in sp["worldview_tags"]]
        for e in sp.get("evidence") or []:
            if isinstance(e, dict) and "type" in e:
                e["type"] = normalize_legacy(e["type"], "evidence")
        for f in sp.get("fallacies") or []:
            if isinstance(f, dict) and "name" in f:
                f["name"] = normalize_legacy(f["name"], "fallacy")
        for o in sp.get("nonverbal_observations") or []:
            if isinstance(o, dict) and "label" in o:
                o["label"] = normalize_legacy(o["label"], "label")
    for q in analysis.get("questions") or []:
        if isinstance(q, dict):
            if "verdict" in q:
                q["verdict"] = normalize_legacy(q["verdict"], "verdict")
            if "label" in q:
                q["label"] = normalize_legacy(q["label"], "label")
    return analysis


def normalize_meta_speakers(speakers: dict) -> dict:
    """Copia de meta.speakers con worldview / worldview_suggested en su ID inglés (si es un valor conocido)."""
    out = {}
    for sid, v in (speakers or {}).items():
        if isinstance(v, dict):
            v = dict(v)
            for k in ("worldview", "worldview_suggested"):
                if v.get(k):
                    v[k] = normalize_legacy(v[k], "worldview")
        out[sid] = v
    return out


# ---------------------------------------------------------------- modelos

class Moment(BaseModel):
    t: float = Field(ge=0, description="second in the video")
    description: str


class Argument(BaseModel):
    claim: str
    support: str = ""
    quote: str = ""
    t_start: float = Field(ge=0)
    t_end: Optional[float] = None


class Evidence(BaseModel):
    type: EvidenceType = "other"
    description: str
    t: Optional[float] = None

    @field_validator("type", mode="before")
    @classmethod
    def _norm_type(cls, v):
        v = normalize_legacy(v, "evidence")
        return v if v in EVIDENCE_TYPES else "other"


class Tactic(BaseModel):
    name: str
    description: str = ""
    quote: str = ""
    t: Optional[float] = None


class Fallacy(BaseModel):
    """POSSIBLE fallacy: the model's interpretation, never a fact."""
    name: FallacyLabel
    explanation: str
    quote: str
    t: float = Field(ge=0)
    confidence: float = Field(ge=0, le=1, description="0-1; < 0.5 = doubtful")

    @field_validator("name", mode="before")
    @classmethod
    def _norm_name(cls, v):
        v = normalize_legacy(v, "fallacy")
        return v if v in FALLACY_LABELS else "other"


class CounterArgument(BaseModel):
    target_claim: str
    response: str
    sources_hint: str = ""


class NonVerbalObservation(BaseModel):
    observation: str
    related_signal: str = Field(description="measured signal it relies on (e.g. 'energia_movimiento')")
    t: Optional[float] = None
    label: str = NONVERBAL_LABEL

    @field_validator("label", mode="before")
    @classmethod
    def _force_label(cls, _v):  # el modelo no puede cambiar la etiqueta
        return NONVERBAL_LABEL


class Steelman(BaseModel):
    """The STRONGEST, most charitable version of a speaker's position."""
    thesis: str
    premises: list[str] = Field(default_factory=list, description="2 to 4 premises")
    moments: list[Moment] = Field(default_factory=list, description="moments in the video where they defend it best")


class Chapter(BaseModel):
    """Thematic block of the debate (for the timeline's 'Blocks' lane)."""
    title: str
    t_start: float = Field(ge=0)
    t_end: float = Field(ge=0)


class SpeakerAnalysis(BaseModel):
    speaker_id: str = Field(description="diarization id, e.g. 'S1'")
    display_name: str = ""
    role: Role = "debater"
    worldview_tags: list[Worldview] = Field(default_factory=list)
    thesis: str = ""
    key_arguments: list[Argument] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)
    tactics: list[Tactic] = Field(default_factory=list)
    fallacies: list[Fallacy] = Field(default_factory=list)
    strongest_moment: Optional[Moment] = None
    weakest_moment: Optional[Moment] = None
    steelman: Optional[Steelman] = None

    @field_validator("role", mode="before")
    @classmethod
    def _norm_role(cls, v):
        return normalize_legacy(v, "role")

    @field_validator("worldview_tags", mode="before")
    @classmethod
    def _norm_worldviews(cls, v):
        if not isinstance(v, list):
            return v
        out = []
        for w in v:
            w = normalize_legacy(w, "worldview")
            out.append(w if w in WORLDVIEWS else "other")
        return out

    @field_validator("steelman", mode="before")
    @classmethod
    def _steel_from_str(cls, v):  # compatibilidad: versiones anteriores lo guardaban como texto
        if isinstance(v, str):
            return {"thesis": v} if v.strip() else None
        return v
    counter_arguments: list[CounterArgument] = Field(default_factory=list)
    nonverbal_observations: list[NonVerbalObservation] = Field(default_factory=list)


class Lesson(BaseModel):
    title: str
    why: str
    drill: str = Field(description="concrete exercise to practice")
    t: Optional[float] = None


class QuestionAnswer(BaseModel):
    """Was the question answered? Model output, labeled as such."""
    question_speaker: str
    question_quote: str
    question_t: float = Field(ge=0)
    answer_speaker: str
    answer_quote: str = ""
    answer_t: Optional[float] = None
    verdict: AnswerVerdict
    tactic: str = Field("", description="if it evades: how (changes the subject, answers with another question, ...)")
    confidence: float = Field(ge=0, le=1)
    label: str = MODEL_OUTPUT_LABEL

    @field_validator("verdict", mode="before")
    @classmethod
    def _norm_verdict(cls, v):
        return normalize_legacy(v, "verdict")

    @field_validator("label", mode="before")
    @classmethod
    def _force_label(cls, _v):
        return MODEL_OUTPUT_LABEL


class Analysis(BaseModel):
    topic: str = ""
    summary: str = ""
    chapters: list[Chapter] = Field(default_factory=list)
    speakers: list[SpeakerAnalysis]
    questions: list[QuestionAnswer] = Field(default_factory=list)
    lessons: list[Lesson] = Field(default_factory=list)

    @model_validator(mode="after")
    def _not_empty(self):
        """Un análisis sin hablantes, o donde nadie tiene tesis ni argumentos, no es un análisis:
        el modelo devolvió un esqueleto vacío. Se rechaza para que el proveedor lo repare (1 reintento)
        en vez de guardarlo como "listo". Un moderador sin tesis sigue siendo válido mientras ALGÚN
        hablante tenga contenido."""
        if not self.speakers:
            raise ValueError("the analysis has no speakers")
        if not any(sp.thesis.strip() or sp.key_arguments for sp in self.speakers):
            raise ValueError("no speaker has a thesis or arguments (empty analysis)")
        return self


def analysis_json_schema() -> dict:
    """Esquema para el MODELO: todos los campos obligatorios (aunque sea lista vacía).

    Con campos opcionales, los modelos chicos (gemma4:12b) se saltaban argumentos y falacias
    enteros. La validación de la respuesta sigue siendo tolerante (`Analysis`)."""
    schema = Analysis.model_json_schema()

    def walk(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node["required"] = list(node["properties"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(schema)
    return schema
