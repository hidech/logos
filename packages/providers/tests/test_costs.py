import datetime as dt

import pytest

from logos_providers.common import Usage
from logos_providers.costs import (
    anthropic_image_tokens, cost_from_usage, estimate, model_prices, prices,
)


def test_every_price_block_has_source_and_date():
    p = prices()
    assert p["approximate"] is True
    for prov in ("anthropic", "openai", "gemini", "claude-cli"):
        assert "source" in p[prov] and p[prov]["checked"] == dt.date(2026, 12, 14)


@pytest.mark.parametrize("w,h,tok", [(200, 200, 64), (1000, 1000, 1296), (1920, 1080, 2691), (3840, 2160, 4784)])
def test_anthropic_image_tokens_match_doc_table(w, h, tok):
    # tabla oficial: platform.claude.com/docs/en/build-with-claude/vision (alta resolución)
    assert anthropic_image_tokens(w, h) == tok


def test_dated_gemini_flash_price():
    assert model_prices("gemini", "gemini-3.8-flash", dt.date(2026, 12, 14))["input"] == 0.75
    assert model_prices("gemini", "gemini-3.8-flash", dt.date(2027, 1, 2))["input"] == 1.50


def test_cost_from_usage_anthropic_with_cache():
    u = Usage(provider="anthropic", model="claude-opus-5-5", input_tokens=1_000_000,
              cached_input_tokens=1_000_000, cache_write_tokens=1_000_000, output_tokens=1_000_000)
    cost, note = cost_from_usage(u)
    assert cost == pytest.approx(4 + 0.20 + 5 + 20)
    assert "Approximate" in note


def test_haiku_long_tier():
    u = Usage(provider="anthropic", model="claude-haiku-5-5", input_tokens=150_000, output_tokens=0)
    cost, note = cost_from_usage(u)
    assert cost == pytest.approx(150_000 * 0.50 / 1e6)
    assert "long-context tier" in note


def test_openai_long_tier():
    u = Usage(provider="openai", model="gpt-6.3-astra", input_tokens=300_000, output_tokens=1000)
    cost, _ = cost_from_usage(u)
    assert cost == pytest.approx((300_000 * 16 + 1000 * 60) / 1e6)


def test_estimate_gemini_video_10min_arithmetic():
    e = estimate("gemini", "gemini-4-hydrogen", duration_s=600, mode="video")
    # 600 s × (66 + 32) = 58,800 ; transcript 10 × 350 = 3,500 ; prompt 4,000
    assert e["input_tokens"] == 58_800 + 3_500 + 4_000
    assert e["usd"] == pytest.approx((66_300 * 1.50 + 8_000 * 7.50) / 1e6, abs=1e-4)
    assert any("APPROXIMATE" in s for s in e["steps"])


def test_estimate_claude_cli_has_no_price():
    assert estimate("claude-cli", "opus")["usd"] is None


def test_estimate_rejects_video_for_anthropic():
    with pytest.raises(ValueError):
        estimate("anthropic", "claude-opus-5-5", mode="video")
