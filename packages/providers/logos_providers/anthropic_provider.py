"""Anthropic (API con clave): Messages API, fotogramas como imágenes + transcript.

- Modelos: claude-opus-5-5 (default), claude-sonnet-5-5, claude-haiku-5-5.
- Salida estructurada con `output_config.format` (esquema pasado por `anthropic.transform_schema`).
- Prompt caching: `cache_control` en el system prompt. OJO: si el prefijo es más corto que el
  mínimo cacheable del modelo, la API no cachea (sin error); se ve en cache_*_tokens del uso.
- Sin `temperature`, sin `thinking: disabled`, sin prefill (dan 400 en estos modelos).
- Una negativa (stop_reason "refusal") se reporta como ProviderError; no se usa el parámetro
  beta `fallbacks`.
"""
from __future__ import annotations

from typing import Optional

from ._compat import AnalysisRequest, Provider, ProviderError
from .common import api_error_message, Usage, b64_file, finish, frame_label, get_key, mime_for, run_with_repair, setting

DEFAULT_MODEL = "claude-opus-5-5"
MODELS = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5")


class AnthropicProvider(Provider):
    name = "anthropic"
    capabilities = frozenset({"text", "image"})
    env_keys = ("ANTHROPIC_API_KEY",)

    def __init__(self, settings: Optional[dict] = None, client=None):
        super().__init__(settings)
        self._client = client
        self.last_usage: Optional[Usage] = None

    def available(self) -> tuple[bool, str]:
        if self._client is not None:
            return True, ""
        try:
            import anthropic  # noqa: F401
        except ImportError:
            return False, "The 'anthropic' package is missing (pip install anthropic)."
        if not self._key():
            return False, "ANTHROPIC_API_KEY is missing from the environment or .env."
        return True, ""

    def _key(self):
        return get_key(*self.env_keys, settings=self.settings, settings_key="anthropic_api_key")

    def _get_client(self, request: AnalysisRequest):
        if self._client is not None:
            return self._client
        ok, why = self.available()
        if not ok:
            raise ProviderError(why)
        import anthropic

        self._client = anthropic.Anthropic(
            api_key=self._key(),
            timeout=float(setting(self, request, "timeout_s", 600)),
            max_retries=int(setting(self, request, "max_retries", 2)),
        )
        return self._client

    def _content(self, request: AnalysisRequest) -> list:
        frames = request.selected_frames()
        content: list = []
        for fr in frames:
            content.append({"type": "text", "text": frame_label(fr.t)})
            content.append(
                {"type": "image",
                 "source": {"type": "base64", "media_type": mime_for(fr.path), "data": b64_file(fr.path)}}
            )
        content.append({"type": "text", "text": request.user_prompt(include_frames_note=bool(frames))})
        return content

    def analyze(self, request: AnalysisRequest) -> dict:
        if request.mode == "video":
            raise ProviderError("Anthropic does not accept full video; use transcript + frames.")
        client = self._get_client(request)
        model = request.model or setting(self, request, "model", DEFAULT_MODEL)
        effort = setting(self, request, "effort", "high")
        max_tokens = int(setting(self, request, "max_tokens", 32000))

        output_config: dict = {"effort": effort}
        if setting(self, request, "structured_output", True):
            from anthropic import transform_schema

            output_config["format"] = {"type": "json_schema", "schema": transform_schema(request.json_schema())}

        system = [{"type": "text", "text": request.system_prompt(), "cache_control": {"type": "ephemeral"}}]
        first_user = {"role": "user", "content": self._content(request)}
        state: dict = {}

        def call(repair: Optional[str]):
            messages = [first_user]
            if repair is not None:
                messages = [
                    first_user,
                    {"role": "assistant", "content": state.get("last_text") or "{}"},
                    {"role": "user", "content": repair},
                ]
            try:
                with client.messages.stream(
                    model=model, max_tokens=max_tokens, system=system,
                    messages=messages, output_config=output_config,
                ) as stream:
                    msg = stream.get_final_message()
            except Exception as e:  # errores tipados del SDK -> mensaje para la UI
                raise ProviderError(_friendly(e)) from None
            if getattr(msg, "stop_reason", None) == "refusal":
                raise ProviderError("The model refused to answer (refusal). Try another model.")
            text = "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text")
            state["last_text"] = text
            u = msg.usage
            return text, Usage(
                calls=1,
                input_tokens=int(getattr(u, "input_tokens", 0) or 0),
                cached_input_tokens=int(getattr(u, "cache_read_input_tokens", 0) or 0),
                cache_write_tokens=int(getattr(u, "cache_creation_input_tokens", 0) or 0),
                output_tokens=int(getattr(u, "output_tokens", 0) or 0),  # incluye thinking
            )

        total = Usage(provider=self.name, model=model)
        data = run_with_repair(call, total)
        return finish(self, data, total)


def _friendly(e: Exception) -> str:
    cls = type(e).__name__
    status = getattr(e, "status_code", None)
    if cls == "AuthenticationError" or status == 401:
        return "Anthropic rejected the key (401). Check ANTHROPIC_API_KEY."
    if cls == "RateLimitError" or status == 429:
        return "Anthropic: rate limit or quota reached (429). Wait or check your balance."
    if cls == "NotFoundError" or status == 404:
        return "Anthropic: model not found (404). Check the model name."
    if cls == "APITimeoutError":
        return "Anthropic: the request timed out."
    if cls == "APIConnectionError":
        return "Anthropic: cannot connect to the API."
    return api_error_message("Anthropic", e)
