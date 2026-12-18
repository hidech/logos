"""Proveedor `mock`: análisis de EJEMPLO construido con reglas simples sobre el transcript real.

No usa IA. Sirve para probar la app de punta a punta sin clave ni modelo. La UI lo marca como
"datos de ejemplo": las falacias que "detecta" son coincidencias de palabras clave, no análisis.
"""
from __future__ import annotations

import re

from .base import AnalysisRequest, Provider

# patrón (español + inglés: detecta en ambos idiomas) -> (nombre de falacia, explicación)
KEYWORD_FALLACIES = [
    (r"\bla mayor[ií]a\b|\btodo el mundo sabe\b|\beveryone knows\b|\bmost people\b|\bthe majority\b",
     "ad populum", "Many people believing something does not make it true."),
    (r"\bporque su iglesia\b|\busted es\b|\bustedes los\b|\bignorante\b|\byou people\b"
     r"|\bignorant\b|\bbecause your church\b",
     "ad hominem", "Attacks the person making the argument instead of the argument."),
    (r"\bsiempre\b.*\bnunca\b|\bo es .* o es\b|\beither\b.*\bor\b|\balways\b.*\bnever\b",
     "false dilemma", "Presents only two options when there may be more."),
    (r"\bciencia ha demostrado\b|\blos expertos dicen\b|\bscientists say\b|\bscience has (?:shown|proven)\b"
     r"|\bexperts say\b",
     "appeal to authority", "Cites an authority without specifying who or what evidence."),
]


def _first_sentence(text: str, max_len: int = 180) -> str:
    m = re.split(r"(?<=[.!?])\s+", text.strip())
    s = m[0] if m else text
    return s if len(s) <= max_len else s[:max_len].rsplit(" ", 1)[0] + "…"


class MockProvider(Provider):
    name = "mock"
    capabilities = frozenset({"text", "image"})

    def analyze(self, request: AnalysisRequest) -> dict:
        speakers = []
        sig = (request.signals or {}).get("audio", {}).get("speakers", {})
        for sp in request.speakers:
            sid = sp["id"]
            turns = [t for t in request.turns if t["speaker"] == sid]
            if not turns:
                continue
            longest = sorted(turns, key=lambda t: len(t["text"]), reverse=True)
            args = [{"claim": _first_sentence(t["text"]), "support": "", "quote": _first_sentence(t["text"], 120),
                     "t_start": t["start"], "t_end": t["end"]} for t in sorted(longest[:3], key=lambda t: t["start"])]
            fallacies = []
            for t in turns:
                for pat, name, why in KEYWORD_FALLACIES:
                    m = re.search(pat, t["text"], re.I)
                    if m:
                        fallacies.append({"name": name, "explanation": why + " (keyword detection)",
                                          "quote": _first_sentence(t["text"][max(0, m.start() - 40):], 140),
                                          "t": t["start"], "confidence": 0.3})
            s = sig.get(sid, {})
            nv = []
            if s:
                nv.append({"observation": f"Speaks at {s.get('wpm', 0):.0f} words per minute with "
                                          f"{s.get('pauses', {}).get('count', 0)} pauses within their turns.",
                           "related_signal": "wpm, pauses"})
            speakers.append({
                "speaker_id": sid,
                "display_name": sp.get("name") or sp.get("label") or sid,
                "worldview_tags": [sp["worldview"]] if sp.get("worldview") else [],
                "thesis": _first_sentence(turns[0]["text"]) if len(turns[0]["text"]) > 40 else _first_sentence(longest[0]["text"]),
                "key_arguments": args,
                "evidence": [],
                "tactics": [{"name": "Direct question", "description": "Asks the opponent a question.",
                             "quote": _first_sentence(t["text"], 120), "t": t["start"]}
                            for t in turns if "?" in t["text"]][:2],
                "fallacies": fallacies,
                "strongest_moment": {"t": longest[0]["start"], "description": "Their longest turn (example)."},
                "weakest_moment": {"t": min(turns, key=lambda t: len(t["text"]))["start"],
                                   "description": "Their shortest turn (example)."},
                "steelman": {"thesis": "Example (mock): " + _first_sentence(longest[0]["text"]),
                             "premises": [a["claim"] for a in args[:3]],
                             "moments": [{"t": longest[0]["start"], "description": "longest turn"}]},
                "counter_arguments": [{"target_claim": a["claim"], "response": "Example: ask for the specific source and "
                                       "separate the data from the interpretation.", "sources_hint": ""} for a in args[:1]],
                "nonverbal_observations": nv,
            })
        # preguntas: turno con "?" seguido de un turno de otro hablante
        questions = []
        for a, b in zip(request.turns, request.turns[1:]):
            if "?" in a["text"] and a["speaker"] != b["speaker"]:
                q = a["text"][: a["text"].rfind("?") + 1]
                q = q[max(q.rfind(".", 0, len(q) - 1), q.rfind("¿") - 1, -1) + 1:].strip()
                questions.append({"question_speaker": a["speaker"], "question_quote": q, "question_t": a["start"],
                                  "answer_speaker": b["speaker"], "answer_quote": _first_sentence(b["text"], 120),
                                  "answer_t": b["start"], "verdict": "answers", "tactic": "", "confidence": 0.2})
        # bloques: el video partido en tercios (ejemplo)
        dur = max((t["end"] for t in request.turns), default=0.0)
        chapters = [{"title": f"Block {i + 1} (example)", "t_start": round(dur * i / 3, 1), "t_end": round(dur * (i + 1) / 3, 1)}
                    for i in range(3)] if dur else []
        return {
            "chapters": chapters,
            "questions": questions,
            "topic": "Example data (mock provider, no AI)",
            "summary": "This analysis is an EXAMPLE generated with simple rules over the real transcript, "
                       "to try the app without AI. Choose a real provider in Settings for a real analysis.",
            "speakers": speakers,
            "lessons": [
                {"title": "Answer the argument, not the person",
                 "why": "Personal attacks cost you credibility with a neutral audience.",
                 "drill": "Take 3 of your opponent's sentences and restate each one as 'If I understand you correctly, "
                          "your argument is…' before you respond."},
                {"title": "Control your filler words",
                 "why": "Filler words make a solid argument sound unsure.",
                 "drill": "Record yourself answering an objection for 2 minutes and replace every 'um' with a "
                          "1-second silence."},
            ],
        }
