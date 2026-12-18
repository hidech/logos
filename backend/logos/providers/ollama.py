"""Proveedor `ollama`: modelo local (texto y, si el modelo tiene visión, imágenes).

- Salida restringida con `format` = JSON Schema (sin $ref, que algunos motores no soportan).
- `think: false`: qwen3.5 y gemma4 piensan por defecto y eso gasta tokens/tiempo sin aportar al JSON.
- `keep_alive: "1m"`: suelta el modelo de la RAM al minuto (Mac de 16 GB).
- Reintenta una vez si el JSON no valida.
"""
from __future__ import annotations

import base64
import json
from copy import deepcopy

import httpx
from pydantic import ValidationError

from ..schema import Analysis
from .base import AnalysisRequest, Provider, ProviderError


def inline_refs(schema: dict) -> dict:
    defs = schema.get("$defs", {})

    def walk(node):
        if isinstance(node, dict):
            if "$ref" in node:
                name = node["$ref"].split("/")[-1]
                return walk(deepcopy(defs[name]))
            return {k: walk(v) for k, v in node.items() if k != "$defs"}
        if isinstance(node, list):
            return [walk(x) for x in node]
        return node

    return walk(schema)


class OllamaProvider(Provider):
    name = "ollama"
    capabilities = frozenset({"text", "image"})

    @property
    def url(self) -> str:
        return self.settings.get("ollama_url", "http://127.0.0.1:11434").rstrip("/")

    def available(self) -> tuple[bool, str]:
        try:
            r = httpx.get(f"{self.url}/api/tags", timeout=2)
            r.raise_for_status()
            return True, ""
        except Exception:
            return False, f"Ollama is not running at {self.url} (open the Ollama app or run `ollama serve`)."

    def models(self) -> list[str]:
        try:
            return [m["name"] for m in httpx.get(f"{self.url}/api/tags", timeout=3).json().get("models", [])]
        except Exception:
            return []

    def model_capabilities(self, model: str) -> set[str]:
        try:
            r = httpx.post(f"{self.url}/api/show", json={"model": model}, timeout=5).json()
            caps = set(r.get("capabilities", []))
            return {"text"} | ({"image"} if "vision" in caps else set())
        except Exception:
            return {"text"}

    def analyze(self, request: AnalysisRequest) -> dict:
        model = request.model or self.settings.get("models", {}).get("ollama") or "gemma4:12b"
        ok, _ = self.available()
        if not ok:
            raise ProviderError(f"Ollama is not running at {self.url} (open the Ollama app or run `ollama serve`).")
        if model not in self.models():
            raise ProviderError(f"Model '{model}' is not installed in Ollama (ollama pull {model}).")
        use_images = "image" in self.model_capabilities(model) and bool(request.frames)
        user = {"role": "user", "content": request.user_prompt(include_frames_note=use_images)}
        if use_images:
            frames = request.selected_frames()
            user["content"] += "\n\nAttached frames (in order), seconds: " + ", ".join(f"t={f.t:.0f}" for f in frames)
            user["images"] = [base64.b64encode(f.path.read_bytes()).decode() for f in frames]
        messages = [{"role": "system", "content": request.system_prompt()}, user]
        schema = inline_refs(request.json_schema())
        approx_tokens = len(user["content"]) // 3 + 3000 + (len(user.get("images", [])) * 300)
        num_ctx = min(65536, max(8192, int(approx_tokens * 1.3) + 8192))
        last_err = ""
        for attempt in range(2):
            if last_err:
                messages = messages[:2] + [{"role": "user", "content":
                                            f"Your previous answer did not follow the schema: {last_err[:400]}. Return valid JSON."}]
            try:
                r = httpx.post(f"{self.url}/api/chat", timeout=1800, json={
                    "model": model, "messages": messages, "stream": False, "format": schema,
                    "think": False, "keep_alive": "1m",
                    "options": {"temperature": 0.2, "num_ctx": num_ctx, "num_predict": 8192},
                })
            except httpx.ConnectError as e:
                raise ProviderError(f"Ollama stopped responding at {self.url} (was it closed?). Open it and retry.") from e
            except httpx.HTTPError as e:
                raise ProviderError(f"Error calling Ollama: {e}") from e
            if r.status_code != 200:
                raise ProviderError(f"Ollama returned {r.status_code}: {r.text[:300]}")
            body = r.json()
            content = body.get("message", {}).get("content", "")
            try:
                data = json.loads(content)
                Analysis.model_validate(data)
                data.setdefault("_meta", {})
                data["_meta"].update({"images_sent": len(user.get("images", [])), "num_ctx": num_ctx,
                                      "eval_count": body.get("eval_count"), "prompt_eval_count": body.get("prompt_eval_count")})
                return data
            except (json.JSONDecodeError, ValidationError) as e:
                last_err = str(e)
        raise ProviderError("The model did not return valid JSON after 2 attempts: " + last_err[:300])
