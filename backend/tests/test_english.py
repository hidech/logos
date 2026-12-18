"""Enums en inglés, normalizador de valores legados (español), idioma de salida y filtro corporal."""
import json

import pytest

from logos import analysis as an
from logos.config import resolve_analysis_language
from logos.providers.base import AnalysisRequest, build_system_prompt
from logos.schema import (MODEL_OUTPUT_LABEL, NONVERBAL_LABEL, Analysis, normalize_analysis, normalize_legacy,
                          normalize_meta_speakers)


@pytest.mark.parametrize("kind,old,new", [
    ("worldview", "cristianismo", "christianity"), ("worldview", "Ateísmo", "atheism"),
    ("worldview", "ateismo", "atheism"), ("worldview", "judaísmo", "judaism"), ("worldview", "otro", "other"),
    ("fallacy", "hombre de paja", "straw man"), ("fallacy", "apelación a la autoridad", "appeal to authority"),
    ("fallacy", "falso dilema", "false dilemma"), ("fallacy", "pendiente resbaladiza", "slippery slope"),
    ("fallacy", "petición de principio", "begging the question"),
    ("fallacy", "generalización apresurada", "hasty generalization"), ("fallacy", "causa falsa", "false cause"),
    ("fallacy", "apelación a la ignorancia", "appeal to ignorance"), ("fallacy", "pista falsa", "red herring"),
    ("fallacy", "equívoco", "equivocation"), ("fallacy", "otra", "other"), ("fallacy", "Ad Hominem", "ad hominem"),
    ("verdict", "responde", "answers"), ("verdict", "evade", "evades"),
    ("verdict", "responde a otra cosa", "answers something else"),
    ("evidence", "escritura", "scripture"), ("evidence", "filosofía", "philosophy"),
    ("evidence", "estadística", "statistics"), ("evidence", "autoridad", "authority"), ("evidence", "otro", "other"),
    ("role", "debatiente", "debater"), ("role", "moderador", "moderator"), ("role", "otro", "other"),
    ("label", "observación del modelo (no es un hecho)", NONVERBAL_LABEL),
    ("label", "salida del modelo (interpretación, no un hecho)", MODEL_OUTPUT_LABEL),
])
def test_normalize_legacy(kind, old, new):
    assert normalize_legacy(old, kind) == new
    assert normalize_legacy(new, kind) == new  # el ID inglés queda igual


def test_unknown_free_text_passes_through():
    assert normalize_legacy("Catolicismo romano", "worldview") == "Catolicismo romano"
    sp = normalize_meta_speakers({"S1": {"worldview": "cristianismo", "worldview_suggested": "ateísmo"},
                                  "S2": {"worldview": "Budismo", "name": "x"}})
    assert sp["S1"] == {"worldview": "christianity", "worldview_suggested": "atheism"}
    assert sp["S2"]["worldview"] == "Budismo"


LEGACY_ANALYSIS = {
    "topic": "t", "summary": "s",
    "speakers": [{
        "speaker_id": "S1", "role": "moderador", "worldview_tags": ["cristianismo"], "thesis": "tesis",
        "evidence": [{"type": "escritura", "description": "d"}],
        "fallacies": [{"name": "hombre de paja", "explanation": "e", "quote": "q", "t": 1, "confidence": 0.4,
                       "quote_found": True}],
        "nonverbal_observations": [{"observation": "o", "related_signal": "wpm",
                                    "label": "observación del modelo (no es un hecho)"}],
    }],
    "questions": [{"question_speaker": "S1", "question_quote": "¿?", "question_t": 1, "answer_speaker": "S1",
                   "verdict": "responde a otra cosa", "confidence": 0.5, "question_found": False,
                   "label": "salida del modelo (interpretación, no un hecho)"}],
}


def test_validators_accept_legacy_spanish_values():
    a = Analysis.model_validate(json.loads(json.dumps(LEGACY_ANALYSIS)))
    sp = a.speakers[0]
    assert sp.role == "moderator" and sp.worldview_tags == ["christianity"]
    assert sp.evidence[0].type == "scripture" and sp.fallacies[0].name == "straw man"
    assert a.questions[0].verdict == "answers something else"
    assert sp.nonverbal_observations[0].label == NONVERBAL_LABEL and a.questions[0].label == MODEL_OUTPUT_LABEL


def test_load_old_spanish_analysis_is_served_normalized(tmp_path):
    adir = tmp_path / "analysis"
    adir.mkdir()
    (adir / "mock__default.json").write_text(json.dumps({"provider": "mock", "analysis": LEGACY_ANALYSIS},
                                                        ensure_ascii=False))
    (adir / "latest.json").write_text(json.dumps({"file": "mock__default.json"}))
    rep = an.load_analysis(tmp_path)
    sp = rep["analysis"]["speakers"][0]
    assert sp["role"] == "moderator" and sp["worldview_tags"] == ["christianity"]
    assert sp["evidence"][0]["type"] == "scripture" and sp["fallacies"][0]["name"] == "straw man"
    assert sp["nonverbal_observations"][0]["label"] == NONVERBAL_LABEL
    q = rep["analysis"]["questions"][0]
    assert q["verdict"] == "answers something else" and q["label"] == MODEL_OUTPUT_LABEL
    # no revalida: los campos agregados por ground() sobreviven
    assert sp["fallacies"][0]["quote_found"] is True and q["question_found"] is False
    # el archivo en disco no se reescribe
    assert "hombre de paja" in (adir / "mock__default.json").read_text()


def test_normalize_analysis_tolerates_junk():
    assert normalize_analysis(None) is None
    assert normalize_analysis({"speakers": ["x", None], "questions": [1]}) == {"speakers": ["x", None], "questions": [1]}


@pytest.mark.parametrize("settings,expected", [
    ({}, "en"), ({"ui_language": "es"}, "es"), ({"ui_language": "es", "analysis_language": "en"}, "en"),
    ({"analysis_language": "auto"}, "auto"), ({"analysis_language": "es"}, "es"), ({"ui_language": "fr"}, "en"),
])
def test_resolve_analysis_language(settings, expected):
    assert resolve_analysis_language(settings) == expected


def _req(**kw):
    return AnalysisRequest(video_id="x", duration_s=1, language="es", speakers=[], turns=[], segments=[], signals={},
                           **kw)


def test_system_prompt_follows_output_language():
    assert "in English." in _req().system_prompt()
    assert "Spanish (neutral Latin American Spanish)" in _req(settings={"ui_language": "es"}).system_prompt()
    assert "the same language as the transcript" in _req(output_language="auto").system_prompt()
    assert _req(output_language="es", settings={"ui_language": "en"}).output_lang() == "es"
    p = build_system_prompt("es")
    assert "verbatim, in the original language of the transcript" in p and "in English" in p  # enums siempre en inglés
    assert "español" not in p.lower()


def test_body_words_filter_is_bilingual():
    drop = [{"observation": "Keeps an upright posture and leans forward", "related_signal": "wpm"},
            {"observation": "Avoids eye contact", "related_signal": "pauses"},
            {"observation": "Smiles while answering", "related_signal": "x"},
            {"observation": "Mantiene una postura erguida", "related_signal": "wpm"}]
    keep = [{"observation": "Nobody interrupts him; speaks ahead of the alarm with clean pauses",
             "related_signal": "interruptions"},
            {"observation": "Speaks at 150 words per minute", "related_signal": "wpm"}]
    assert all(an.is_body_observation(o) for o in drop)
    assert not any(an.is_body_observation(o) for o in keep)


def test_unsupported_english_posture_observation_is_dropped(tmp_path, monkeypatch):
    turns = [{"speaker": "S1", "start": 0, "end": 5, "text": "My thesis is that the evidence is strong."}]
    (tmp_path / "meta.json").write_text(json.dumps({"id": "v", "speakers": {"S1": {"label": "Speaker 1"}}}))
    (tmp_path / "turns.json").write_text(json.dumps(turns))
    from logos.providers.mock import MockProvider
    real = MockProvider.analyze

    def fake(self, req):
        out = real(self, req)
        out["speakers"][0]["nonverbal_observations"] = [
            {"observation": "He keeps a confident upright posture", "related_signal": "posture"},
            {"observation": "Speaks quickly with few pauses", "related_signal": "wpm"}]
        return out

    monkeypatch.setattr(MockProvider, "analyze", fake)
    an.run_analysis(tmp_path, {}, "mock")
    rep = an.load_analysis(tmp_path)
    obs = rep["analysis"]["speakers"][0]["nonverbal_observations"]
    assert [o["observation"] for o in obs] == ["Speaks quickly with few pauses"]
    assert rep["provider_meta"]["nonverbal_dropped_unsupported"] == 1
    assert rep["model"] == "rules"


def test_build_request_language_fallback_and_output_language(tmp_path):
    (tmp_path / "meta.json").write_text(json.dumps({"id": "v", "speakers": {}}))
    req = an.build_request(tmp_path, {"ui_language": "es"}, "mock", None, None)
    assert req.language == "" and req.output_language == "es"
    assert "Transcript language: unknown." in req.user_prompt()


def test_suggest_speakers_stores_english_worldview(tmp_path):
    (tmp_path / "meta.json").write_text(json.dumps({"speakers": {"S1": {"label": "Speaker 1", "name": ""}}}))
    an._suggest_speakers(tmp_path, {"speakers": [{"speaker_id": "S1", "display_name": "Speaker 1",
                                                  "worldview_tags": ["ateísmo"]}]})
    meta = json.loads((tmp_path / "meta.json").read_text())
    assert meta["speakers"]["S1"]["worldview_suggested"] == "atheism" and not meta["speakers"]["S1"]["name"]


def test_mock_detects_fallacies_in_both_languages():
    from logos.providers.mock import MockProvider
    turns = [{"speaker": "S1", "start": 0, "end": 5, "text": "Everyone knows that scientists say this is settled."},
             {"speaker": "S2", "start": 6, "end": 9, "text": "La mayoría de la gente cree otra cosa, sin duda alguna."}]
    req = AnalysisRequest(video_id="x", duration_s=9, language="en",
                          speakers=[{"id": "S1", "label": "Speaker 1", "worldview": "cristianismo"},
                                    {"id": "S2", "label": "Speaker 2"}],
                          turns=turns, segments=turns, signals={})
    a = Analysis.model_validate(MockProvider().analyze(req))
    names = {s.speaker_id: {f.name for f in s.fallacies} for s in a.speakers}
    assert {"ad populum", "appeal to authority"} <= names["S1"] and "ad populum" in names["S2"]
    assert a.speakers[0].worldview_tags == ["christianity"]
