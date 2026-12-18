"""OpenAI: Responses API.

Modo "transcript+frames": imágenes `input_image` + transcript; salida estructurada con
`text.format` (json_schema, strict=False por defecto: el esquema de pydantic tiene campos
opcionales que el modo strict no admite tal cual; `settings["strict_schema"]=True` lo convierte).

Modo "video" (solo gpt-6.3-astra): CONFIRMADO en la guía oficial
https://developers.openai.com/api/docs/guides/tools-video-understanding (revisada 2026-12-14):
se sube el archivo con Files API (purpose="user_data"), se manda
`{"type": "input_video_reference", "execution": "server", "file_id": ...}` y la herramienta
`{"type": "video_read", "execution": "server"}`. Luego se borra el archivo.
TODO (no confirmado en la doc): si `text.format` json_schema se puede combinar con la
herramienta video_read. Por eso en modo video el esquema va en el prompt y la validación +
1 reparación hace el resto; `settings["video_text_format"]=True` lo activa para probar.
"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from ._compat import AnalysisRequest, Provider, ProviderError
from .common import (
    api_error_message,
    Usage, b64_file, finish, frame_label, get_key, inline_refs, mime_for,
    run_with_repair, schema_text, setting, strict_schema,
)

DEFAULT_MODEL = "gpt-6.3-astra"
VIDEO_MODELS = frozenset({"gpt-6.3-astra"})


class OpenAIProvider(Provider):
    name = "openai"
    capabilities = frozenset({"text", "image", "video"})
    env_keys = ("OPENAI_API_KEY",)

    def __init__(self, settings: Optional[dict] = None, client=None):
        super().__init__(settings)
        self._client = client
        self.last_usage: Optional[Usage] = None

    def available(self) -> tuple[bool, str]:
        if self._client is not None:
            return True, ""
        try:
            import openai  # noqa: F401
        except ImportError:
            return False, "The 'openai' package is missing (pip install openai)."
        if not self._key():
            return False, "OPENAI_API_KEY is missing from the environment or .env."
        return True, ""

    def _key(self):
        return get_key(*self.env_keys, settings=self.settings, settings_key="openai_api_key")

    def _get_client(self, request: AnalysisRequest):
        if self._client is not None:
            return self._client
        ok, why = self.available()
        if not ok:
            raise ProviderError(why)
        import openai

        self._client = openai.OpenAI(
            api_key=self._key(),
            timeout=float(setting(self, request, "timeout_s", 900)),
            max_retries=int(setting(self, request, "max_retries", 2)),
        )
        return self._client

    def _text_format(self, request: AnalysisRequest) -> dict:
        strict = bool(setting(self, request, "strict_schema", False))
        schema = strict_schema(request.json_schema()) if strict else inline_refs(request.json_schema())
        return {"format": {"type": "json_schema", "name": "analisis_debate", "schema": schema, "strict": strict}}

    def analyze(self, request: AnalysisRequest) -> dict:
        client = self._get_client(request)
        model = request.model or setting(self, request, "model", DEFAULT_MODEL)
        effort = setting(self, request, "reasoning_effort", "high")
        video = request.mode == "video"
        if video and model not in VIDEO_MODELS:
            raise ProviderError(f"Full video only works with {', '.join(sorted(VIDEO_MODELS))}.")
        if video and not request.video_path:
            raise ProviderError("The video file for 'full video' mode is missing.")

        file_id = None
        try:
            if video:
                try:
                    with open(Path(request.video_path), "rb") as f:
                        file_id = client.files.create(file=f, purpose="user_data").id
                except OSError:
                    raise ProviderError("Could not read the video file.") from None
                except Exception as e:
                    raise ProviderError(_friendly(e)) from None
                content = [
                    {"type": "input_video_reference", "execution": "server", "file_id": file_id},
                    {"type": "input_text",
                     "text": request.user_prompt(include_frames_note=False)
                     + "\n\nYou have the full video: use it to pin down exact seconds and for "
                     "the nonverbal observations (always backed by the measured signals).\n"
                     "Required JSON schema:\n" + schema_text(request)},
                ]
                tools = [{"type": "video_read", "execution": "server"}]
                text_cfg = self._text_format(request) if setting(self, request, "video_text_format", False) else None
            else:
                frames = request.selected_frames()
                detail = setting(self, request, "image_detail", "auto")
                content = []
                for fr in frames:
                    content.append({"type": "input_text", "text": frame_label(fr.t)})
                    content.append({"type": "input_image",
                                    "image_url": f"data:{mime_for(fr.path)};base64,{b64_file(fr.path)}",
                                    "detail": detail})
                content.append({"type": "input_text", "text": request.user_prompt(include_frames_note=bool(frames))})
                tools = None
                text_cfg = self._text_format(request)

            base_input = [{"role": "user", "content": content}]
            state: dict = {}

            def call(repair: Optional[str]):
                kwargs = dict(model=model, instructions=request.system_prompt(),
                              input=base_input, reasoning={"effort": effort})
                if tools:
                    kwargs["tools"] = tools
                if text_cfg:
                    kwargs["text"] = text_cfg
                if repair is not None:
                    kwargs["input"] = base_input + [
                        {"role": "assistant", "content": state.get("last_text") or "{}"},
                        {"role": "user", "content": repair},
                    ]
                try:
                    resp = client.responses.create(**kwargs)
                except Exception as e:
                    raise ProviderError(_friendly(e)) from None
                status = getattr(resp, "status", "completed")
                if status not in ("completed", None):
                    raise ProviderError(f"OpenAI: the response ended in state '{status}'.")
                text = getattr(resp, "output_text", "") or ""
                state["last_text"] = text
                return text, _usage(resp)

            total = Usage(provider=self.name, model=model)
            data = run_with_repair(call, total)
            return finish(self, data, total)
        finally:
            if file_id and not setting(self, request, "keep_uploaded_file", False):
                try:
                    client.files.delete(file_id)
                except Exception:
                    pass  # no ocultar el resultado por un fallo al borrar


def _usage(resp) -> Usage:
    u = getattr(resp, "usage", None)
    if u is None:
        return Usage(calls=1)
    cached = int(getattr(getattr(u, "input_tokens_details", None), "cached_tokens", 0) or 0)
    reasoning = int(getattr(getattr(u, "output_tokens_details", None), "reasoning_tokens", 0) or 0)
    inp = int(getattr(u, "input_tokens", 0) or 0)
    return Usage(
        calls=1,
        input_tokens=max(inp - cached, 0),  # input_tokens de OpenAI incluye los cacheados
        cached_input_tokens=cached,
        output_tokens=int(getattr(u, "output_tokens", 0) or 0),  # ya incluye reasoning
        reasoning_tokens=reasoning,
    )


def _friendly(e: Exception) -> str:
    cls = type(e).__name__
    status = getattr(e, "status_code", None)
    if cls == "AuthenticationError" or status == 401:
        return "OpenAI rejected the key (401). Check OPENAI_API_KEY."
    if cls == "RateLimitError" or status == 429:
        return "OpenAI: rate limit or quota reached (429)."
    if cls == "NotFoundError" or status == 404:
        return "OpenAI: model or file not found (404)."
    if cls == "APITimeoutError":
        return "OpenAI: the request timed out."
    if cls == "APIConnectionError":
        return "OpenAI: cannot connect to the API."
    return api_error_message("OpenAI", e)
