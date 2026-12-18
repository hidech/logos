#!/usr/bin/env python3
"""Builds mockups/*.html from mockups/_src/*.html by inlining the SVG sprite (each HTML file is self-contained)."""
import pathlib
root = pathlib.Path(__file__).resolve().parent.parent / 'mockups'
sprite = (root / 'sprite.html').read_text()
for src in sorted((root / '_src').glob('*.html')):
    (root / src.name).write_text(src.read_text().replace('<!--SPRITE-->', sprite))
    print('ok', src.name)
