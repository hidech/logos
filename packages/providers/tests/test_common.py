import json

import pytest

from logos_providers import HAS_LOGOS, PROVIDERS, Provider, ProviderError
from logos_providers._compat import CAPABILITIES, Analysis, NONVERBAL_LABEL
from logos_providers.common import (
    InvalidOutput, Usage, extract_json, inline_refs, run_with_repair, strict_schema, validate_analysis,
)


def test_uses_real_logos_interface():
    assert HAS_LOGOS, "el repo principal debe estar en backend/ de este repo o LOGOS_BACKEND"
    import logos.providers.base as base

    assert Provider is base.Provider


def test_registry_shape():
    assert set(PROVIDERS) == {"openai", "gemini", "anthropic", "claude-cli"}
    for name, cls in PROVIDERS.items():
        assert issubclass(cls, Provider)
        assert cls.name == name
        assert set(cls.capabilities) <= set(CAPABILITIES)
        assert "text" in cls.capabilities


def test_extract_json_tolerates_fences_and_noise():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Here it is:\n{"a": {"b": 2}}\ndone') == {"a": {"b": 2}}
    with pytest.raises(InvalidOutput):
        extract_json("no json")
    with pytest.raises(InvalidOutput):
        extract_json("")


def test_validate_forces_nonverbal_label(analysis_ok):
    out = validate_analysis(analysis_ok)
    obs = out["speakers"][0]["nonverbal_observations"][0]
    assert obs["label"] == NONVERBAL_LABEL


@pytest.mark.parametrize("speakers", [
    [{"speaker_id": "S1"}],                                   # sin tesis ni argumentos: esqueleto vacío
    [{"speaker_id": "S1", "role": "moderator"}],              # solo un moderador vacío
    [],                                                       # sin hablantes
    [{"speaker_id": "S1", "role": "judge", "thesis": "x"}],     # rol fuera de la lista cerrada
])
def test_validate_rejects_bad(analysis_ok, speakers):
    bad = dict(analysis_ok)
    bad["speakers"] = speakers
    with pytest.raises(InvalidOutput):
        validate_analysis(bad)


def test_validate_accepts_moderator_without_thesis(analysis_ok):
    ok = dict(analysis_ok)
    ok["speakers"] = analysis_ok["speakers"] + [{"speaker_id": "S9", "role": "moderator"}]
    validate_analysis(ok)


def test_meta_key_survives_schema(analysis_ok):
    d = dict(analysis_ok, _meta={"usage": {"calls": 1}})
    Analysis.model_validate(d)  # no debe fallar por la clave extra


def test_repair_once_then_ok(analysis_text):
    seq = iter(["no es json", analysis_text])
    prompts = []

    def call(repair):
        prompts.append(repair)
        return next(seq), Usage(calls=1, input_tokens=10, output_tokens=5)

    u = Usage()
    run_with_repair(call, u)
    assert u.calls == 2 and u.repaired and u.input_tokens == 20
    assert prompts[0] is None and "could not be used" in prompts[1]


def test_repair_fails_twice():
    def call(repair):
        return "nothing", Usage(calls=1)

    with pytest.raises(ProviderError):
        run_with_repair(call, Usage())


def test_schema_helpers_on_real_schema():
    schema = Analysis.model_json_schema()
    assert "$defs" in schema
    flat = json.dumps(inline_refs(schema))
    assert "$ref" not in flat and "$defs" not in flat
    st = strict_schema(schema)
    flat = json.dumps(st)
    assert "$ref" not in flat and '"minimum"' not in flat and '"default"' not in flat

    def check(n):
        if isinstance(n, dict):
            if n.get("type") == "object" and "properties" in n:
                assert n["additionalProperties"] is False
                assert set(n["required"]) == set(n["properties"])
            for v in n.values():
                check(v)
        elif isinstance(n, list):
            for v in n:
                check(v)

    check(st)


def test_anthropic_transform_schema_accepts_real_schema():
    from anthropic import transform_schema

    out = transform_schema(Analysis.model_json_schema())
    assert isinstance(out, dict) and out


def test_validate_normalizes_fallacy_label_and_question_label(analysis_ok):
    out = validate_analysis(analysis_ok)
    assert out["speakers"][1]["fallacies"][0]["name"] == "straw man"
    assert out["questions"][0]["label"] != "x"


def test_strip_nulls_saves_the_repair(analysis_ok):
    analysis_ok["speakers"][0]["key_arguments"][0]["quote"] = None
    analysis_ok["speakers"][0]["strongest_moment"] = None
    out = validate_analysis(analysis_ok)
    assert out["speakers"][0]["key_arguments"][0]["quote"] == ""


def test_api_error_message_redacts_keys():
    from logos_providers.common import api_error_message

    class BadRequest(Exception):
        status_code = 400

    msg = api_error_message("OpenAI", BadRequest("schema inválido; key sk-abcdef1234567890 AIzaSyABCDEFGHIJKL"), ("zzz",))
    assert "400" in msg and "schema inválido" in msg
    assert "sk-abcdef" not in msg and "AIzaSy" not in msg


def test_setting_prefers_provider_namespace():
    from logos_providers import OpenAIProvider
    from logos_providers.common import setting
    from types import SimpleNamespace

    p = OpenAIProvider(settings={"reasoning_effort": "low", "openai": {"reasoning_effort": "medium"}}, client=object())
    req = SimpleNamespace(settings={})
    assert setting(p, req, "reasoning_effort", "high") == "medium"
    req = SimpleNamespace(settings={"openai": {"reasoning_effort": "xhigh"}})
    assert setting(p, req, "reasoning_effort", "high") == "xhigh"
    assert setting(p, SimpleNamespace(settings={}), "nada", 7) == 7
