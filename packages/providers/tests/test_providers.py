import json
import subprocess
from pathlib import Path

import pytest

from conftest import FIX, SECRET
from fakes import FakeAnthropic, FakeGemini, FakeOpenAI
from logos_providers import (
    AnthropicProvider, ClaudeCLIProvider, GeminiProvider, OpenAIProvider, ProviderError,
)
from logos_providers._compat import Analysis


def _check_result(out, provider, calls):
    Analysis.model_validate(out)
    meta = out["_meta"]
    assert meta["provider"] == provider
    assert meta["usage"]["calls"] == calls
    return meta["usage"]


# ------------------------------------------------------------ available() sin clave
@pytest.mark.parametrize("cls,env", [(OpenAIProvider, "OPENAI_API_KEY"), (GeminiProvider, "GEMINI_API_KEY"),
                                     (AnthropicProvider, "ANTHROPIC_API_KEY")])
def test_available_needs_key(cls, env, monkeypatch):
    ok, why = cls().available()
    assert not ok and env in why
    monkeypatch.setenv(env, SECRET)
    assert cls().available() == (True, "")


@pytest.mark.parametrize("cls,skey", [(OpenAIProvider, "openai_api_key"), (GeminiProvider, "gemini_api_key"),
                                      (AnthropicProvider, "anthropic_api_key")])
def test_key_from_app_settings_and_masked_ignored(cls, skey):
    assert cls(settings={skey: SECRET}).available() == (True, "")
    ok, _ = cls(settings={skey: "••••••••-123"}).available()
    assert not ok


def test_analyze_without_key_raises_clear_error(request_obj):
    with pytest.raises(ProviderError, match="missing"):
        OpenAIProvider().analyze(request_obj)


# ------------------------------------------------------------ Anthropic
def test_anthropic_frames_cache_and_format(request_obj, analysis_text):
    fake = FakeAnthropic([analysis_text])
    p = AnthropicProvider(client=fake)
    out = p.analyze(request_obj)
    u = _check_result(out, "anthropic", 1)
    kw = fake.script.calls[0]
    assert kw["model"] == "claude-opus-5-5"
    assert kw["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert kw["output_config"]["format"]["type"] == "json_schema"
    assert kw["output_config"]["effort"] == "high"
    assert "temperature" not in kw and "thinking" not in kw
    content = kw["messages"][0]["content"]
    assert sum(1 for c in content if c["type"] == "image") == 3
    assert any("t=20.0" in c.get("text", "") for c in content)
    assert u["cached_input_tokens"] == 200 and u["cache_write_tokens"] == 300
    # 1000×4 + 200×0.2 + 300×5 + 500×20 = 15,540 por 1M
    assert u["cost_usd"] == pytest.approx(15_540 / 1e6)
    assert p.last_usage.calls == 1


def test_anthropic_repair_appends_error(request_obj, analysis_text):
    fake = FakeAnthropic(['{"speakers": "mal"}', analysis_text])
    out = AnthropicProvider(client=fake).analyze(request_obj)
    u = _check_result(out, "anthropic", 2)
    assert u["repaired"] is True
    msgs = fake.script.calls[1]["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]


def test_anthropic_refusal(request_obj, analysis_text):
    with pytest.raises(ProviderError, match="refused"):
        AnthropicProvider(client=FakeAnthropic([analysis_text], stop_reason="refusal")).analyze(request_obj)


def test_anthropic_rejects_video_mode(request_obj):
    request_obj.mode = "video"
    with pytest.raises(ProviderError):
        AnthropicProvider(client=FakeAnthropic([])).analyze(request_obj)


def test_errors_never_leak_key(request_obj, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)

    class Boom(Exception):
        status_code = 401

    fake = FakeAnthropic([Boom(f"bad key {SECRET}")])
    with pytest.raises(ProviderError) as ei:
        AnthropicProvider(client=fake).analyze(request_obj)
    assert SECRET not in str(ei.value) and "401" in str(ei.value)


# ------------------------------------------------------------ OpenAI
def test_openai_frames_path(request_obj, analysis_text):
    fake = FakeOpenAI([analysis_text])
    out = OpenAIProvider(client=fake).analyze(request_obj)
    u = _check_result(out, "openai", 1)
    kw = fake.script.calls[0]
    assert kw["model"] == "gpt-6.3-astra"
    assert kw["text"]["format"]["type"] == "json_schema" and kw["text"]["format"]["strict"] is False
    assert "$ref" not in json.dumps(kw["text"]["format"]["schema"])
    imgs = [c for c in kw["input"][0]["content"] if c["type"] == "input_image"]
    assert len(imgs) == 3 and imgs[0]["image_url"].startswith("data:image/png;base64,")
    assert "tools" not in kw and fake.uploaded == []
    # 3000 entrada de las que 1000 en caché -> 2000 nuevas
    assert u["input_tokens"] == 2000 and u["cached_input_tokens"] == 1000 and u["reasoning_tokens"] == 400
    assert u["cost_usd"] == pytest.approx((2000 * 8 + 1000 * 0.4 + 900 * 40) / 1e6)


def test_openai_video_path_uses_video_read_and_deletes(request_obj, analysis_text):
    request_obj.mode = "video"
    fake = FakeOpenAI(["texto roto", analysis_text])
    out = OpenAIProvider(client=fake).analyze(request_obj)
    _check_result(out, "openai", 2)
    kw = fake.script.calls[0]
    assert kw["tools"] == [{"type": "video_read", "execution": "server"}]
    ref = kw["input"][0]["content"][0]
    assert ref == {"type": "input_video_reference", "execution": "server", "file_id": "file-abc123"}
    assert "text" not in kw  # combinación con text.format no confirmada en la doc
    assert fake.uploaded == ["user_data"] and fake.deleted == ["file-abc123"]


def test_openai_video_deletes_file_even_on_failure(request_obj):
    request_obj.mode = "video"
    fake = FakeOpenAI(["x", "y"])
    with pytest.raises(ProviderError):
        OpenAIProvider(client=fake).analyze(request_obj)
    assert fake.deleted == ["file-abc123"]


def test_openai_video_only_astra(request_obj):
    request_obj.mode = "video"
    request_obj.model = "gpt-6.2-sol"
    with pytest.raises(ProviderError, match="gpt-6.3-astra"):
        OpenAIProvider(client=FakeOpenAI([])).analyze(request_obj)


# ------------------------------------------------------------ Gemini
def test_gemini_video_waits_active_and_deletes(request_obj, analysis_text):
    request_obj.mode = "video"
    fake = FakeGemini([analysis_text])
    sleeps = []
    out = GeminiProvider(client=fake, sleep=sleeps.append).analyze(request_obj)
    u = _check_result(out, "gemini", 1)
    assert sleeps == [5] and fake.deleted == ["files/abc"]
    kw = fake.script.calls[0]
    assert kw["model"] == "gemini-4-hydrogen"
    cfg = kw["config"]
    assert cfg.response_mime_type == "application/json"
    assert "$ref" not in json.dumps(cfg.response_json_schema)
    parts = kw["contents"][0].parts
    assert parts[0].file_data.file_uri.endswith("files/abc")
    assert u["output_tokens"] == 1000 and u["reasoning_tokens"] == 200
    assert u["cost_usd"] == pytest.approx((5000 * 1.5 + 1000 * 7.5) / 1e6)


def test_gemini_video_failed_state(request_obj):
    request_obj.mode = "video"
    fake = FakeGemini([], states=("FAILED",))
    with pytest.raises(ProviderError, match="FAILED"):
        GeminiProvider(client=fake, sleep=lambda s: None).analyze(request_obj)
    assert fake.deleted == ["files/abc"]


def test_gemini_upload_timeout(request_obj):
    request_obj.mode = "video"
    request_obj.settings = {"upload_timeout_s": 10}
    fake = FakeGemini([], states=["PROCESSING"] * 10)
    with pytest.raises(ProviderError, match="too long"):
        GeminiProvider(client=fake, sleep=lambda s: None).analyze(request_obj)


def test_gemini_frames_path(request_obj, analysis_text):
    fake = FakeGemini([analysis_text])
    _check_result(GeminiProvider(client=fake).analyze(request_obj), "gemini", 1)
    parts = fake.script.calls[0]["contents"][0].parts
    assert sum(1 for p in parts if p.inline_data is not None) == 3


# ------------------------------------------------------------ claude-cli
def _proc(stdout, rc=0, stderr=""):
    return subprocess.CompletedProcess(args=[], returncode=rc, stdout=stdout, stderr=stderr)


def test_claude_cli_command_isolation(request_obj, analysis_ok, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", SECRET)
    seen = {}

    def runner(cmd, **kw):
        seen["cmd"], seen["kw"] = cmd, kw
        return _proc(json.dumps({"type": "result", "is_error": False, "result": "",
                                 "structured_output": analysis_ok,
                                 "usage": {"input_tokens": 10, "output_tokens": 20}}))

    p = ClaudeCLIProvider(runner=runner)
    out = p.analyze(request_obj)
    u = _check_result(out, "claude-cli", 1)
    cmd = seen["cmd"]
    for flag in ("-p", "--safe-mode", "--no-session-persistence", "--system-prompt", "--json-schema"):
        assert flag in cmd
    assert cmd[cmd.index("--output-format") + 1] == "json"
    assert cmd[cmd.index("--tools") + 1] == "Read"
    assert cmd[cmd.index("--permission-prompts") + 1] == "none"
    assert str(Path(request_obj.frames[0].path).parent.resolve()) in cmd
    assert "ANTHROPIC_API_KEY" not in seen["kw"]["env"]
    assert SECRET not in " ".join(cmd)
    assert "f0020.png" in seen["kw"]["input"]
    assert u["cost_usd"] is None and "subscription" in u["cost_note"]


def test_claude_cli_error_and_login():
    from logos_providers.claude_cli_provider import parse_cli_output

    with pytest.raises(ProviderError, match="login"):
        parse_cli_output("", 1, "Please run /login")
    with pytest.raises(ProviderError, match="error"):
        parse_cli_output(json.dumps({"is_error": True, "result": "boom"}))


def test_claude_cli_error_includes_stderr():
    from logos_providers.claude_cli_provider import parse_cli_output

    with pytest.raises(ProviderError) as e:
        parse_cli_output("", 2, "warn: x\nError: unknown option '--safe-mode' sk-ant-abcdefghijkl\n")
    msg = str(e.value)
    assert "exit code 2" in msg and "unknown option '--safe-mode'" in msg and "sk-ant-abc" not in msg


def test_claude_cli_recorded_real_not_logged_in():
    """Salida REAL grabada (2026-12-14) de la única llamada hecha: el CLI no tenía sesión."""
    from logos_providers.claude_cli_provider import parse_cli_output

    raw = (FIX / "claude_cli_real_not_logged_in.json").read_text(encoding="utf-8")
    with pytest.raises(ProviderError, match="/login"):
        parse_cli_output(raw, 1, "")
