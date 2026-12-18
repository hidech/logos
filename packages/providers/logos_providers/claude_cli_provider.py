"""Claude Code CLI (`claude -p`) con la SUSCRIPCIÓN del usuario.

SOLO PARA USO PERSONAL Y LOCAL. Un producto para otras personas debe usar clave de API
(proveedor "anthropic"): los términos de Anthropic no permiten ofrecer a terceros el acceso
de una suscripción personal. Lee los términos vigentes antes de distribuir.

Cómo se aísla la llamada:
- `--safe-mode`: no carga CLAUDE.md, skills, hooks, MCP ni plugins del usuario (sus reglas de
  formato contaminarían el JSON). La autenticación sigue igual.
- `--system-prompt`: reemplaza el prompt de sistema por el de Logos.
- `--json-schema`: el CLI valida la salida contra el esquema.
- `--tools Read` + `--add-dir <carpeta de fotogramas>` + `--permission-prompts none`: solo
  puede LEER las imágenes; cualquier otra cosa se deniega sola.
- Se quitan ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN del entorno del subproceso para que use
  la suscripción y no cobre a una clave de API por accidente.
- Carpeta de trabajo temporal y `--no-session-persistence`.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional

from ._compat import AnalysisRequest, Provider, ProviderError
from .common import Usage, finish, frame_label, run_with_repair, setting

DEFAULT_MODEL = "opus"  # alias del CLI para el Opus más reciente
_STRIP_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")


def find_claude(explicit: Optional[str] = None) -> Optional[str]:
    for cand in (explicit, os.environ.get("CLAUDE_BIN"), shutil.which("claude"),
                 str(Path.home() / ".local/bin/claude")):
        if cand and Path(cand).is_file() and os.access(cand, os.X_OK):
            return cand
    return None


class ClaudeCLIProvider(Provider):
    name = "claude-cli"
    capabilities = frozenset({"text", "image"})

    def __init__(self, settings: Optional[dict] = None, runner=None):
        super().__init__(settings)
        self._run = runner or subprocess.run
        self._fake = runner is not None
        self.last_usage: Optional[Usage] = None

    def available(self) -> tuple[bool, str]:
        if self._fake:
            return True, ""
        exe = find_claude(self.settings.get("claude_bin"))
        if not exe:
            return False, "The 'claude' command (Claude Code) was not found. Install it or set CLAUDE_BIN."
        # `claude auth status` es local (~0.4 s), no llama al modelo.
        env = {k: v for k, v in os.environ.items() if k not in _STRIP_ENV}
        try:
            proc = subprocess.run([exe, "auth", "status", "--json"], capture_output=True, text=True,
                                  timeout=10, env=env)
            if json.loads(proc.stdout or "{}").get("loggedIn") is False:
                return False, ("Claude Code is not logged in on this machine: open a local terminal, "
                               "run 'claude' and use /login.")
        except (subprocess.TimeoutExpired, json.JSONDecodeError, OSError):
            pass  # si no se puede saber, se deja intentar; analyze() dará el error claro
        return True, ""

    def build_cmd(self, request: AnalysisRequest, model: str, frames_dirs: list[str]) -> list[str]:
        exe = find_claude(setting(self, request, "claude_bin", None)) or "claude"
        cmd = [
            exe, "-p",
            "--output-format", "json",
            "--model", model,
            "--safe-mode",
            "--no-session-persistence",
            "--system-prompt", request.system_prompt(),
            "--json-schema", json.dumps(request.json_schema(), ensure_ascii=False),
            "--permission-prompts", "none",
        ]
        if frames_dirs:
            cmd += ["--tools", "Read", "--allowedTools", "Read"]
            for d in frames_dirs:
                cmd += ["--add-dir", d]
        else:
            cmd += ["--tools", ""]
        effort = setting(self, request, "effort", None)
        if effort:
            cmd += ["--effort", effort]
        return cmd

    def build_prompt(self, request: AnalysisRequest) -> tuple[str, list[str]]:
        frames = request.selected_frames()
        lines = [request.user_prompt(include_frames_note=bool(frames))]
        if frames:
            lines.append("\nFrames (read them with the Read tool; read-only, do nothing else):")
            for fr in frames:
                lines.append(f"- {frame_label(fr.t)}: {Path(fr.path).resolve()}")
        dirs = sorted({str(Path(fr.path).resolve().parent) for fr in frames})
        return "\n".join(lines), dirs

    def analyze(self, request: AnalysisRequest) -> dict:
        if request.mode == "video":
            raise ProviderError("claude-cli does not accept full video; use transcript + frames.")
        ok, why = self.available()
        if not ok:
            raise ProviderError(why)
        model = request.model or setting(self, request, "model", DEFAULT_MODEL)
        timeout = float(setting(self, request, "timeout_s", 1200))
        prompt, dirs = self.build_prompt(request)
        cmd = self.build_cmd(request, model, dirs)
        env = {k: v for k, v in os.environ.items() if k not in _STRIP_ENV}

        def call(repair: Optional[str]):
            stdin = prompt if repair is None else prompt + "\n\n" + repair
            with tempfile.TemporaryDirectory(prefix="logos-cli-") as cwd:
                try:
                    proc = self._run(cmd, input=stdin, capture_output=True, text=True,
                                     timeout=timeout, cwd=cwd, env=env)
                except subprocess.TimeoutExpired:
                    raise ProviderError("claude-cli took too long (timeout).") from None
                except FileNotFoundError:
                    raise ProviderError("The 'claude' command was not found.") from None
            return parse_cli_output(proc.stdout, proc.returncode, proc.stderr)

        total = Usage(provider=self.name, model=model)
        data = run_with_repair(call, total)
        return finish(self, data, total)


def _stderr_tail(stderr: str, n: int = 4) -> str:
    """Últimas líneas útiles del stderr, recortadas y sin claves."""
    lines = [ln.strip() for ln in (stderr or "").splitlines() if ln.strip()]
    tail = " | ".join(lines[-n:])
    tail = re.sub(r"(sk-ant-[A-Za-z0-9_\-]{6,}|sk-[A-Za-z0-9_\-]{10,})", "[key]", tail)
    return tail[:400]


def parse_cli_output(stdout: str, returncode: int = 0, stderr: str = "") -> tuple[str, Usage]:
    """Lee el JSON de `claude -p --output-format json`. Devuelve (texto_del_análisis, uso)."""
    try:
        out = json.loads(stdout or "")
    except json.JSONDecodeError:
        if returncode != 0:
            low = (stderr or "").lower()
            if "login" in low or "auth" in low:
                raise ProviderError("claude-cli is not logged in. Run 'claude' and then /login.") from None
            tail = _stderr_tail(stderr) or _stderr_tail(stdout)
            raise ProviderError(f"claude-cli failed (exit code {returncode})" + (f": {tail}" if tail else ".")) from None
        return stdout or "", Usage(calls=1)
    if isinstance(out, list):  # por si algún modo devuelve la lista de eventos
        out = next((e for e in reversed(out) if isinstance(e, dict) and e.get("type") == "result"), {})
    if out.get("is_error"):
        msg = str(out.get("result") or out.get("subtype") or "error")[:200]
        if out.get("api_error") == "no_credential" or "login" in msg.lower():
            raise ProviderError(
                "claude-cli is not logged in on this machine. Open a local terminal, "
                "run 'claude' and use /login (over SSH the macOS Keychain may be locked)."
            )
        raise ProviderError(f"claude-cli returned an error: {msg}")
    u = out.get("usage") or {}
    usage = Usage(
        calls=1,
        input_tokens=int(u.get("input_tokens", 0) or 0),
        cached_input_tokens=int(u.get("cache_read_input_tokens", 0) or 0),
        cache_write_tokens=int(u.get("cache_creation_input_tokens", 0) or 0),
        output_tokens=int(u.get("output_tokens", 0) or 0),
    )
    structured = out.get("structured_output")
    if isinstance(structured, dict):
        return json.dumps(structured, ensure_ascii=False), usage
    return str(out.get("result") or ""), usage
