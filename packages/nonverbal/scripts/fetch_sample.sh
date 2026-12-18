#!/usr/bin/env bash
# Clip de prueba: "Modern Day Debate - Aron Ra vs Nathan Thompson flat earth debate (2020)",
# Modern-Day Debate, CC BY 3.0, Wikimedia Commons. Se baja en UNA sola petición (primeros
# ~20 MB de la versión 480p; pedir rangos sueltos devolvió HTTP 429) y se recortan 30 s.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p samples
N='Modern_Day_Debate_-_Aron_Ra_vs_Nathan_Thompson_flat_earth_debate_%282020%29.webm'
URL="https://upload.wikimedia.org/wikipedia/commons/transcoded/4/40/$N/$N.480p.vp9.webm"
[ -f samples/mdd_head.webm ] || curl -sSf -A "logos-nonverbal-test/0.1" -r 0-20000000 -o samples/mdd_head.webm "$URL"
# el archivo está truncado a propósito: ffmpeg avisa "File ended prematurely" y sigue
ffmpeg -nostdin -v error -ss 100 -i samples/mdd_head.webm -t 30 -c:v libx264 -crf 20 -an -y samples/mdd_100_30s.mp4 || true
ls -la samples/mdd_100_30s.mp4
