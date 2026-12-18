#!/usr/bin/env bash
# Descarga los modelos MediaPipe (librería Apache-2.0; licencia de cada modelo: ver su model card) a models/ y muestra su sha256.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p models
B=https://storage.googleapis.com/mediapipe-models
for u in face_landmarker/face_landmarker/float16/latest/face_landmarker.task \
         pose_landmarker/pose_landmarker_lite/float16/latest/pose_landmarker_lite.task \
         pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task \
         hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task; do
  f=models/$(basename "$u")
  [ -f "$f" ] || curl -sSfL -o "$f" "$B/$u"
done
shasum -a 256 models/*.task 2>/dev/null || sha256sum models/*.task
