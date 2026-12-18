#!/usr/bin/env python3
"""Genera un clip SINTÉTICO de debate (2 voces es_MX de macOS `say`) con verdad de referencia.

Sirve para probar el pipeline sin descargar videos: sabemos exactamente quién habla cuándo,
dónde hay una interrupción (solapamiento) y qué muletillas hay.
Limitación: el video no muestra personas (fondo + texto), así que NO sirve para probar
las señales no verbales de MediaPipe.

Uso: python3 scripts/make_test_clip.py <carpeta_salida>
Salida: debate_sintetico.mp4 + debate_sintetico.truth.json
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

VOICES = {"A": "Paulina", "B": "Eddy"}
NAMES = {"A": "Ana (cristiana)", "B": "Bruno (ateo)"}

# (hablante, texto, pausa_antes_s). pausa negativa = empieza ANTES de que termine el anterior (interrupción).
SCRIPT = [
    ("A", "Buenas noches. Mi tesis es sencilla: la resurrección de Jesús es la mejor explicación de los hechos históricos que casi todos los historiadores aceptan.", 0.6),
    ("B", "Gracias. Eh, yo sostengo lo contrario. Las afirmaciones extraordinarias requieren evidencia extraordinaria, y los evangelios no son evidencia neutral.", 0.8),
    ("A", "Este, empecemos por los hechos. Jesús murió crucificado, la tumba fue hallada vacía, y los discípulos afirmaron haberlo visto vivo. Incluso Pablo, que era un perseguidor, cambió radicalmente.", 0.7),
    ("B", "O sea, que alguien crea algo con sinceridad no lo vuelve verdadero. Millones de personas creen cosas contradictorias con la misma sinceridad.", 0.5),
    ("A", "De acuerdo, pero la pregunta es qué explica mejor el origen de esa creencia. Las alucinaciones no son colectivas, y la tumba vacía no se explica con visiones.", 0.6),
    ("B", "Pero eso es justamente lo que", -1.2),
    ("A", "Déjame terminar. Ninguna teoría naturalista explica los tres hechos a la vez.", 0.2),
    ("B", "Bueno. Mire, la mayoría de la gente educada hoy ya no cree en milagros, así que, eh, la carga de la prueba está de su lado. Y francamente, usted defiende esto porque su iglesia se lo exige.", 0.9),
    ("A", "Eso es un ataque a mi persona, no a mi argumento. Y que la mayoría crea algo no lo hace verdadero, como usted mismo dijo hace un momento.", 0.6),
    ("B", "Es justo. Entonces le pregunto: si mañana encontraran el cuerpo de Jesús, ¿abandonaría su fe?", 0.7),
    ("A", "Sí. Pablo mismo lo dice: si Cristo no resucitó, nuestra fe es vana. Mi fe es falsable. ¿La suya lo es?", 0.8),
    ("B", "Este, sí, claro. Si hubiera evidencia suficiente, cambiaría de opinión. Ese es el punto de pensar con evidencia.", 0.7),
]


def run(cmd):
    subprocess.run(cmd, check=True, capture_output=True)


def duration(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    return float(out)


def main():
    out_dir = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="logos_clip_"))
    truth = []
    t = 0.5
    inputs, filters = [], []
    for i, (spk, text, gap) in enumerate(SCRIPT):
        wav = tmp / f"{i:02d}.wav"
        run(["say", "-v", VOICES[spk], "-r", "185", "-o", str(wav), "--data-format=LEI16@16000", text])
        d = duration(wav)
        start = max(0.0, t + gap) if gap < 0 else t + gap
        if gap < 0:  # interrupción: arranca antes de que termine el anterior
            start = truth[-1]["end"] + gap
        truth.append({"speaker": spk, "start": round(start, 2), "end": round(start + d, 2), "text": text})
        t = max(t, start + d)
        inputs += ["-i", str(wav)]
        ms = int(start * 1000)
        filters.append(f"[{i}:a]adelay={ms}|{ms}[a{i}]")
    total = t + 1.0
    mix = "".join(f"[a{i}]" for i in range(len(SCRIPT)))
    filters.append(f"{mix}amix=inputs={len(SCRIPT)}:normalize=0:duration=longest,apad=whole_dur={total}[aout]")
    audio = tmp / "mix.wav"
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filters), "-map", "[aout]", "-ar", "16000", "-ac", "1", str(audio)])

    # Video: dos "tarjetas" de hablante (la activa se ilumina) + forma de onda. Sin personas.
    # El ffmpeg de Homebrew no trae drawtext, así que los textos se dibujan con Pillow.
    from PIL import Image, ImageDraw, ImageFont
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 40)
    small = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 22)

    def card(active):
        img = Image.new("RGB", (1280, 720), (13, 16, 23))
        d = ImageDraw.Draw(img)
        for spk, x0, col in (("A", 60, (124, 156, 255)), ("B", 660, (255, 170, 90))):
            on = spk == active
            d.rounded_rectangle([x0, 70, x0 + 560, 360], 24, fill=(28, 33, 45) if on else (18, 21, 29),
                                outline=col if on else (40, 45, 58), width=6 if on else 2)
            d.ellipse([x0 + 220, 110, x0 + 340, 230], fill=col if on else (60, 66, 80))
            d.text((x0 + 280, 290), NAMES[spk], font=font, fill=(232, 236, 244), anchor="mm")
        d.text((60, 670), "Clip sintetico de prueba (voces macOS say)", font=small, fill=(107, 114, 128))
        return img

    for key in ("A", "B", "-"):
        card(key).save(tmp / f"card_{key}.png")
    # lista de concat con la tarjeta del hablante activo por tramo
    events = sorted({0.0, total, *[x["start"] for x in truth], *[x["end"] for x in truth]})
    lines = []
    for a, b in zip(events, events[1:]):
        mid = (a + b) / 2
        act = [x["speaker"] for x in truth if x["start"] <= mid < x["end"]]
        key = act[-1] if act else "-"
        lines.append(f"file '{tmp / f'card_{key}.png'}'\nduration {b - a:.3f}")
    lines.append(f"file '{tmp / 'card_-.png'}'")
    (tmp / "cards.txt").write_text("\n".join(lines) + "\n")
    mp4 = out_dir / "debate_sintetico.mp4"
    vf = ("[0:v]fps=15,format=yuv420p[bg];[1:a]showwaves=s=1280x200:mode=cline:colors=0x7c9cff,format=yuva420p[w];"
          "[bg][w]overlay=0:430:shortest=1[v]")
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(tmp / "cards.txt"), "-i", str(audio),
         "-filter_complex", vf, "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-shortest", str(mp4)])
    (out_dir / "debate_sintetico.truth.json").write_text(json.dumps({
        "speakers": NAMES, "duration": round(total, 2), "turns": truth,
        "overlaps": [{"start": truth[5]["start"], "end": truth[4]["end"], "interrupter": "B"}],
    }, ensure_ascii=False, indent=2))
    print(mp4)


if __name__ == "__main__":
    main()
