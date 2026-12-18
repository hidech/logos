"""Google Gemini (SDK google-genai): entiende video de forma nativa.

Modo "video": sube el mp4 con Files API, espera estado ACTIVE (con tope de tiempo), lo manda
junto al transcript y lo borra al final. Por defecto media_resolution baja (~100 tokens/s según
https://aistudio.google.com/docs/video-understanding, revisada 2026-12-14).
Modo "transcript+frames": imágenes inline + transcript.
Salida: response_mime_type=application/json + response_json_schema (refs resueltas).
Modelo por defecto: gemini-4-hydrogen ("For any new projects, use our latest models: Gemini 4
Hydrogen or 3.5 Flash-Lite", https://aistudio.google.com/docs/models, 2026-12-14).
"""
from __future__ import annotations

import time
from pathlib import Path
from typing import Optional

from ._compat import AnalysisRequest, Provider, ProviderError
from .common import api_error_message, Usage, finish, frame_label, get_key, inline_refs, mime_for, run_with_repair, setting

DEFAULT_MODEL = "gemini-4-hydrogen"


class GeminiProvider(Provider):
    name = "gemini"
    capabilities = frozenset({"text", "image", "video"})
    env_keys = ("GEMINI_API_KEY", "GOOGLE_API_KEY")

    def __init__(self, settings: Optional[dict] = None, client=None, sleep=time.sleep):
        super().__init__(settings)
        self._client = client
        self._sleep = sleep
        self.last_usage: Optional[Usage] = None

    def available(self) -> tuple[bool, str]:
        if self._client is not None:
            return True, ""
        try:
            from google import genai  # noqa: F401
        except ImportError:
            return False, "The 'google-genai' package is missing (pip install google-genai)."
        if not self._key():
            return False, "GEMINI_API_KEY (or GOOGLE_API_KEY) is missing from the environment or .env."
        return True, ""

    def _key(self):
        return get_key(*self.env_keys, settings=self.settings, settings_key="gemini_api_key")

    def _get_client(self, request: AnalysisRequest):
        if self._client is not None:
            return self._client
        ok, why = self.available()
        if not ok:
            raise ProviderError(why)
        from google import genai
        from google.genai import types

        timeout_ms = int(float(setting(self, request, "timeout_s", 900)) * 1000)
        self._client = genai.Client(
            api_key=self._key(),
            http_options=types.HttpOptions(
                timeout=timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=int(setting(self, request, "max_retries", 2)) + 1),
            ),
        )
        return self._client

    def _wait_active(self, client, f, timeout_s: float):
        waited = 0.0
        while True:
            st = getattr(f, "state", None)
            state = str(getattr(st, "name", None) or st or "")
            if state.endswith("ACTIVE"):
                return f
            if state.endswith("FAILED"):
                raise ProviderError("Gemini could not process the video (state FAILED).")
            if waited >= timeout_s:
                raise ProviderError("Gemini took too long to process the video.")
            self._sleep(5)
            waited += 5
            f = client.files.get(name=f.name)

    def analyze(self, request: AnalysisRequest) -> dict:
        from google.genai import types

        client = self._get_client(request)
        model = request.model or setting(self, request, "model", DEFAULT_MODEL)
        uploaded = None
        try:
            parts: list = []
            if request.mode == "video":
                if not request.video_path:
                    raise ProviderError("The video file for 'full video' mode is missing.")
                try:
                    uploaded = client.files.upload(file=str(Path(request.video_path)))
                except Exception as e:
                    raise ProviderError(_friendly(e)) from None
                uploaded = self._wait_active(client, uploaded, float(setting(self, request, "upload_timeout_s", 600)))
                parts.append(types.Part.from_uri(file_uri=uploaded.uri, mime_type=uploaded.mime_type or "video/mp4"))
                prompt = request.user_prompt(include_frames_note=False) + (
                    "\n\nYou have the full video: use it to pin down exact seconds and for the "
                    "nonverbal observations (always backed by the measured signals)."
                )
            else:
                frames = request.selected_frames()
                for fr in frames:
                    parts.append(types.Part.from_text(text=frame_label(fr.t)))
                    parts.append(types.Part.from_bytes(data=Path(fr.path).read_bytes(), mime_type=mime_for(fr.path)))
                prompt = request.user_prompt(include_frames_note=bool(frames))
            parts.append(types.Part.from_text(text=prompt))

            config = types.GenerateContentConfig(
                system_instruction=request.system_prompt(),
                response_mime_type="application/json",
                response_json_schema=inline_refs(request.json_schema()),
                media_resolution=setting(self, request, "media_resolution", "MEDIA_RESOLUTION_LOW"),
            )
            first = types.Content(role="user", parts=parts)
            state: dict = {}

            def call(repair: Optional[str]):
                contents = [first]
                if repair is not None:
                    contents = [
                        first,
                        types.Content(role="model", parts=[types.Part.from_text(text=state.get("last_text") or "{}")]),
                        types.Content(role="user", parts=[types.Part.from_text(text=repair)]),
                    ]
                try:
                    resp = client.models.generate_content(model=model, contents=contents, config=config)
                except Exception as e:
                    raise ProviderError(_friendly(e)) from None
                text = getattr(resp, "text", None) or ""
                state["last_text"] = text
                return text, _usage(resp)

            total = Usage(provider=self.name, model=model)
            data = run_with_repair(call, total)
            return finish(self, data, total)
        finally:
            if uploaded is not None and not setting(self, request, "keep_uploaded_file", False):
                try:
                    client.files.delete(name=uploaded.name)
                except Exception:
                    pass


def _usage(resp) -> Usage:
    um = getattr(resp, "usage_metadata", None)
    if um is None:
        return Usage(calls=1)
    prompt = int(getattr(um, "prompt_token_count", 0) or 0)
    cached = int(getattr(um, "cached_content_token_count", 0) or 0)
    cand = int(getattr(um, "candidates_token_count", 0) or 0)
    thoughts = int(getattr(um, "thoughts_token_count", 0) or 0)
    return Usage(
        calls=1,
        input_tokens=max(prompt - cached, 0),
        cached_input_tokens=cached,
        output_tokens=cand + thoughts,  # el razonamiento se cobra como salida
        reasoning_tokens=thoughts,
    )


def _friendly(e: Exception) -> str:
    code = getattr(e, "code", None) or getattr(e, "status_code", None)
    if code in (401, 403):
        return "Gemini rejected the key. Check GEMINI_API_KEY."
    if code == 429:
        return "Gemini: rate limit or quota reached (429)."
    if code == 404:
        return "Gemini: model or file not found (404)."
    return api_error_message("Gemini", e)
