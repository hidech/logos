import json
from pathlib import Path

import httpx
import pytest

from logos.export import to_argdown
from logos.providers import registry
from logos.providers.base import AnalysisRequest, build_user_prompt
from logos.providers.mock import MockProvider
from logos.providers.ollama import OllamaProvider, inline_refs
from logos.schema import NONVERBAL_LABEL, MODEL_OUTPUT_LABEL, Analysis

TURNS = [
    {"speaker": "S1", "start": 0.5, "end": 9.0, "text": "Mi tesis es que la resurrección explica mejor los hechos históricos."},
    {"speaker": "S2", "start": 9.5, "end": 15.0, "text": "La mayoría de la gente educada ya no cree en milagros. ¿Abandonaría su fe?"},
    {"speaker": "S1", "start": 15.5, "end": 20.0, "text": "Sí. Si Cristo no resucitó, nuestra fe es vana."},
]


def make_req(**kw):
    base = dict(video_id="x", duration_s=20, language="es",
                speakers=[{"id": "S1", "label": "Hablante 1", "name": "Ana", "worldview": "cristianismo"},
                          {"id": "S2", "label": "Hablante 2", "name": "Bruno", "worldview": "ateísmo"}],
                turns=TURNS, segments=TURNS,
                signals={"audio": {"speakers": {"S1": {"wpm": 150, "pauses": {"count": 2}}}}})
    base.update(kw)
    return AnalysisRequest(**base)


def test_mock_output_is_schema_valid_and_marked_example():
    out = MockProvider().analyze(make_req())
    a = Analysis.model_validate(out)
    assert {s.speaker_id for s in a.speakers} == {"S1", "S2"}
    assert "example" in a.summary.lower()
    s2 = next(s for s in a.speakers if s.speaker_id == "S2")
    assert s2.fallacies[0].name == "ad populum" and 0 <= s2.fallacies[0].confidence < 0.5
    assert a.questions and a.questions[0].question_speaker == "S2" and a.questions[0].answer_speaker == "S1"
    assert a.questions[0].label == MODEL_OUTPUT_LABEL
    assert all(s.steelman and s.steelman.thesis for s in a.speakers)
    assert len(a.chapters) == 3


def test_labels_cannot_be_overridden_by_model():
    raw = MockProvider().analyze(make_req())
    raw["speakers"][0]["nonverbal_observations"] = [{"observation": "x", "related_signal": "wpm", "label": "HECHO"}]
    raw["speakers"][0]["fallacies"] = [{"name": "Falacia Inventada", "explanation": "e", "quote": "q", "t": 1, "confidence": 0.9}]
    a = Analysis.model_validate(raw)
    assert a.speakers[0].nonverbal_observations[0].label == NONVERBAL_LABEL
    assert a.speakers[0].fallacies[0].name == "other"


def test_registry_has_builtins():
    assert {"mock", "ollama"} <= set(registry.all_providers())
    names = [p["name"] for p in registry.describe({})]
    assert names[:2] == ["mock", "ollama"] and "gemini" in names


def test_prompt_symmetry_when_swapping_speakers():
    """Cambiar quién es cristiano/ateo solo debe intercambiar nombres en el prompt, nada más.
    Si el prompt favoreciera una cosmovisión, el texto diferiría en algo más que las etiquetas."""
    req = make_req()
    swapped_speakers = [{**req.speakers[0], "name": "Bruno", "worldview": "ateísmo"},
                        {**req.speakers[1], "name": "Ana", "worldview": "cristianismo"}]
    p1 = build_user_prompt(req)
    p2 = build_user_prompt(make_req(speakers=swapped_speakers))
    assert p1.replace("Ana", "@X").replace("Bruno", "Ana").replace("@X", "Bruno") == p2
    sysp = req.system_prompt()
    # el system prompt no toma partido: ninguna cosmovisión aparece como "correcta"
    for w in ("true religion", "true faith", "correct worldview", "false religion", "is correct", "is true"):
        assert w not in sysp.lower()
    assert "ALL speakers" in sysp and "Do NOT declare" in sysp


def test_inline_refs_removes_refs():
    s = inline_refs(make_req().json_schema())
    assert "$ref" not in json.dumps(s) and "$defs" not in s


def test_ollama_with_mocked_http(monkeypatch):
    good = MockProvider().analyze(make_req())
    calls = {"chat": 0}

    def handler(request: httpx.Request):
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "fake:1b"}]})
        if request.url.path == "/api/show":
            return httpx.Response(200, json={"capabilities": ["completion"]})
        if request.url.path == "/api/chat":
            calls["chat"] += 1
            body = json.loads(request.content)
            assert body["think"] is False and body["keep_alive"] == "1m" and "$ref" not in json.dumps(body["format"])
            content = "no es json" if calls["chat"] == 1 else json.dumps(good)  # 1er intento inválido -> reintenta
            return httpx.Response(200, json={"message": {"content": content}, "eval_count": 10})
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    real_post, real_get = httpx.post, httpx.get
    monkeypatch.setattr(httpx, "post", lambda url, **kw: httpx.Client(transport=transport).post(url, **kw))
    monkeypatch.setattr(httpx, "get", lambda url, **kw: httpx.Client(transport=transport).get(url, **kw))
    out = OllamaProvider({"ollama_url": "http://ollama.test"}).analyze(make_req(model="fake:1b"))
    assert calls["chat"] == 2
    Analysis.model_validate({k: v for k, v in out.items() if k != "_meta"})


def test_argdown_export():
    rep = {"provider": "mock", "model": "reglas", "analysis": MockProvider().analyze(make_req())}
    txt = to_argdown(rep, "Debate [prueba]", {"S1": "Ana", "S2": "Bruno"})
    assert txt.startswith("===\ntitle: Debate (prueba)")
    assert "[Thesis of Ana]:" in txt and "+ <Ana arg 1>:" in txt and "[Steelman of Bruno]:" in txt
    assert "// possible fallacy (ad populum" in txt
    assert "+ <Premise 1 of Ana>:" in txt


def test_steelman_legacy_string_still_validates():
    raw = MockProvider().analyze(make_req())
    raw["speakers"][0]["steelman"] = "texto viejo"
    assert Analysis.model_validate(raw).speakers[0].steelman.thesis == "texto viejo"


def _turns_with_words():
    def ws(text, t0, spk):
        out = []
        for i, w in enumerate(text.split()):
            out.append({"w": w, "start": t0 + i * 0.4, "end": t0 + i * 0.4 + 0.3, "speaker": spk})
        return out
    a = "Mi tesis es que la resurrección explica mejor los hechos."
    b = "La mayoría de la gente educada ya no cree en milagros. ¿Abandonaría su fe?"
    c = "Sí. Si Cristo no resucitó, nuestra fe es vana."
    return [{"speaker": "S1", "start": 0.5, "end": 5, "text": a, "words": ws(a, 0.5, "S1")},
            {"speaker": "S2", "start": 10.0, "end": 16, "text": b, "words": ws(b, 10.0, "S2")},
            {"speaker": "S1", "start": 20.0, "end": 24, "text": c, "words": ws(c, 20.0, "S1")}]


def test_grounding_snaps_times_and_flags_missing_quotes():
    from logos.analysis import ground
    turns = _turns_with_words()
    parsed = {"speakers": [{"speaker_id": "S2", "key_arguments": [], "tactics": [], "fallacies": [
        {"name": "ad populum", "quote": "la gente educada ya no cree", "t": 99.0, "confidence": 0.5},
        {"name": "otra", "quote": "esto nunca se dijo en el debate", "t": 3.0, "confidence": 0.5}]}],
        "questions": [{"question_speaker": "S2", "question_quote": "¿Abandonaría su fe?", "question_t": 60.0,
                       "answer_speaker": "S1", "answer_quote": "Mi tesis es que", "answer_t": 0.5}]}
    st = ground(parsed, turns)
    f1, f2 = parsed["speakers"][0]["fallacies"]
    assert f1["quote_found"] and 11 <= f1["t"] <= 13      # corrigió 99 -> segundo real de la cita
    assert f2["quote_found"] is False and f2["t"] == 3.0   # cita inventada: marcada, no movida
    q = parsed["questions"][0]
    assert 10 <= q["question_t"] <= 16
    assert q["answer_t"] is None or q["answer_t"] >= q["question_t"]   # nunca respuesta antes de la pregunta
    assert q["answer_t"] == 20.0 and st["respuestas_reordenadas"] == 1


def test_empty_transcript_is_an_error_not_an_empty_report(tmp_path):
    import json as _j
    from logos.analysis import run_analysis
    from logos.providers.base import ProviderError
    (tmp_path / "meta.json").write_text(_j.dumps({"id": "v", "speakers": {"S1": {"label": "Hablante 1"}}}))
    (tmp_path / "turns.json").write_text(_j.dumps([{"speaker": "S1", "start": 0, "end": 1, "text": "  "}]))
    with pytest.raises(ProviderError, match="transcript is empty"):
        run_analysis(tmp_path, {}, "mock")
    assert not (tmp_path / "analysis").exists()


def test_title_goes_to_prompt_as_name_hint():
    p = build_user_prompt(make_req(title="Aron Ra vs. Trent Horn"))
    assert "Aron Ra vs. Trent Horn" in p and "Do NOT invent names" in p
    assert "Video title" not in build_user_prompt(make_req())


def test_ollama_down_says_not_running(monkeypatch):
    def down(*a, **k):
        raise httpx.ConnectError("refused")
    monkeypatch.setattr(httpx, "get", down)
    monkeypatch.setattr(httpx, "post", down)
    from logos.providers.base import ProviderError
    with pytest.raises(ProviderError, match="Ollama is not running"):
        OllamaProvider({}).analyze(make_req())


def test_registry_distinguishes_missing_from_broken(monkeypatch):
    from types import SimpleNamespace

    def missing(name):
        raise ModuleNotFoundError("No module named 'logos_providers'", name="logos_providers")

    def broken(name):
        raise ModuleNotFoundError("No module named 'openai'", name="openai")

    def syntax(name):
        raise SyntaxError("invalid syntax")

    monkeypatch.setattr(registry, "importlib", SimpleNamespace(import_module=missing))
    assert registry._external() == {} and registry.EXTERNAL_ERROR == ""
    reasons = {p["name"]: p["reason"] for p in registry.describe({})}
    assert "not installed" in reasons["openai"]
    monkeypatch.setattr(registry, "importlib", SimpleNamespace(import_module=broken))
    registry.describe({})
    assert "module 'openai' is missing" in registry.EXTERNAL_ERROR
    monkeypatch.setattr(registry, "importlib", SimpleNamespace(import_module=syntax))
    reasons = {p["name"]: p["reason"] for p in registry.describe({})}
    assert "fails to import: SyntaxError" in reasons["anthropic"]


def test_schema_rejects_empty_analysis():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Analysis.model_validate({"speakers": [{"speaker_id": "S1"}]})
    with pytest.raises(ValidationError):
        Analysis.model_validate({"speakers": []})
    Analysis.model_validate({"speakers": [{"speaker_id": "S1", "role": "moderator"},
                                          {"speaker_id": "S2", "thesis": "t"}]})
