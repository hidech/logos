"""Adaptadores de IA para Logos (OpenAI, Gemini, Anthropic, Claude Code CLI).

La app principal carga `PROVIDERS` si este paquete es importable.
"""
from ._compat import HAS_LOGOS, AnalysisRequest, Frame, Provider, ProviderError
from .anthropic_provider import AnthropicProvider
from .claude_cli_provider import ClaudeCLIProvider
from .costs import cost_from_usage, estimate
from .gemini_provider import GeminiProvider
from .openai_provider import OpenAIProvider

PROVIDERS: dict[str, type[Provider]] = {
    OpenAIProvider.name: OpenAIProvider,
    GeminiProvider.name: GeminiProvider,
    AnthropicProvider.name: AnthropicProvider,
    ClaudeCLIProvider.name: ClaudeCLIProvider,
}

__all__ = [
    "PROVIDERS", "HAS_LOGOS", "AnalysisRequest", "Frame", "Provider", "ProviderError",
    "OpenAIProvider", "GeminiProvider", "AnthropicProvider", "ClaudeCLIProvider",
    "estimate", "cost_from_usage",
]
