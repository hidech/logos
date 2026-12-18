"""Minimal REAL claude-cli test (ONE call, uses your subscription).

Usage:  .venv/bin/python scripts/smoke_claude_cli.py [model]
Requires Claude Code to be logged in on THIS machine (`claude` -> /login, in a local terminal).
Saves the raw output to tests/fixtures/claude_cli_real_output.json and validates the analysis.
"""
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from logos_providers import AnalysisRequest, ClaudeCLIProvider, Frame  # noqa: E402
from logos_providers.claude_cli_provider import _STRIP_ENV, parse_cli_output  # noqa: E402
from logos_providers.common import parse_and_validate  # noqa: E402


def tiny_png(path: Path, w: int = 64, h: int = 36) -> None:
    raw = b"".join(b"\x00" + b"\x20\x60\xc0" * w for _ in range(h))

    def chunk(t, x):
        return struct.pack(">I", len(x)) + t + x + struct.pack(">I", zlib.crc32(t + x) & 0xFFFFFFFF)

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def main() -> int:
    model = sys.argv[1] if len(sys.argv) > 1 else "sonnet"
    frames_dir = Path(tempfile.mkdtemp(prefix="logos-frames-"))
    try:
        tiny_png(frames_dir / "f0010.png")
        req = AnalysisRequest(
            video_id="smoke", duration_s=40, language="en",
            speakers=[{"id": "S1", "label": "Speaker 1", "name": ""}, {"id": "S2", "label": "Speaker 2", "name": ""}],
            turns=[
                {"speaker": "S1", "start": 2.0, "end": 15.0,
                 "text": "Even critics grant the empty tomb; the simplest explanation is that something extraordinary happened."},
                {"speaker": "S2", "start": 16.0, "end": 35.0,
                 "text": "Only Christians believe that, people who want to believe. And if it was not a resurrection, it was theft: there is no other option."},
            ],
            segments=[], signals={"S1": {"energia_movimiento": 0.2}, "S2": {"energia_movimiento": 0.6}},
            frames=[Frame(t=10.0, path=frames_dir / "f0010.png")], model=model,
        )
        p = ClaudeCLIProvider()
        prompt, dirs = p.build_prompt(req)
        cmd = p.build_cmd(req, model, dirs)
        env = {k: v for k, v in os.environ.items() if k not in _STRIP_ENV}
        t0 = time.time()
        with tempfile.TemporaryDirectory() as cwd:
            proc = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=900, cwd=cwd, env=env)
        print(f"exit code {proc.returncode} · {time.time() - t0:.1f} s")
        (ROOT / "tests/fixtures/claude_cli_real_output.json").write_text(proc.stdout, encoding="utf-8")
        text, usage = parse_cli_output(proc.stdout, proc.returncode, proc.stderr)
        data = parse_and_validate(text)
        print("OK: valid analysis ·", [s["speaker_id"] for s in data["speakers"]], "· uso:", usage)
        print("CLI output fields:", sorted(json.loads(proc.stdout).keys()))
        return 0
    finally:
        shutil.rmtree(frames_dir, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
