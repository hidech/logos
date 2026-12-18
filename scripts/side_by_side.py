#!/usr/bin/env python3
"""Put the mockup (design/capturas) and the real screenshot (docs/capturas) side by side.
Usage: .venv/bin/python scripts/side_by_side.py <mockup.png> <real.png> <output.png>"""
import sys

from PIL import Image, ImageDraw, ImageFont

a, b = Image.open(sys.argv[1]).convert("RGB"), Image.open(sys.argv[2]).convert("RGB")
h = 900
a = a.resize((int(a.width * h / a.height), h))
b = b.resize((int(b.width * h / b.height), h))
out = Image.new("RGB", (a.width + b.width + 24, h + 48), (14, 14, 15))
out.paste(a, (0, 48))
out.paste(b, (a.width + 24, 48))
d = ImageDraw.Draw(out)
f = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 24)
d.text((16, 12), "Mockup (design/)", font=f, fill=(238, 234, 225))
d.text((a.width + 40, 12), "Real app", font=f, fill=(238, 234, 225))
out.save(sys.argv[3])
print(sys.argv[3])
