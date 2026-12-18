# logos-nonverbal

**Measured** nonverbal signals (no LLM) from frames of debate videos. It is a piece of
Logos: the main app imports it like this:

```python
import logos_nonverbal
res = logos_nonverbal.analyze_frames(frames_dir, fps)          # JSON-serializable dict
res = logos_nonverbal.analyze_frames(frames_dir, fps, turns)   # turns are optional
```

> **Warning.** This measures movement, posture and facial gestures. **It does not measure
> emotions or intentions.** The science that tries to infer inner states ("he is nervous",
> "she is lying") from body language is weak. Read every number as "high gesture energy",
> not as "he was angry".

The output JSON keys are in Spanish (`personas`, `energia_movimiento`, `advertencias`, ...):
they are a persisted contract with the Logos backend and frontend. The text values
(warnings, definitions, notes) are in English.

## Install

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -e '.[test]'
scripts/fetch_models.sh        # MediaPipe models into models/ (downloaded on first use if missing)
scripts/fetch_sample.sh        # optional: CC BY clip for the real-clip test
```

## Usage

```bash
# frames folder: frame k (natural filename order) is at t = k / fps
python -m logos_nonverbal frames/ --fps 0.5 --out signals.json
# a video directly (recommended if you want nods and gestures): extracts at 10 fps
python -m logos_nonverbal debate.mp4 --video --fps 10 --out signals.json
# with diarization turns
python -m logos_nonverbal frames/ --fps 2 --turns turns.json --speaker-map map.json
```

API:

| function | what it does |
|---|---|
| `analyze_frames(frames_dir, fps, speakers_turns=None, *, speaker_map=None, use_hands=False, pose_model="pose_lite")` | analyzes a folder of images |
| `analyze_video(video_path, fps=10.0, speakers_turns=None, ...)` | extracts frames with ffmpeg and calls the function above |
| `build_result(detections, fps, ...)` | the pure part (no MediaPipe), handy for tests |

`speakers_turns`: `[(start, end, speaker), ...]` or `[{"start", "end", "speaker"}, ...]` in seconds.
`speaker_map`: `{"S1": "P1"}` pins which diarization label is which person.

## Output (summary)

```
version, fps, n_frames, duracion_s, frames_ilegibles
tomas: {n_cortes, cortes_t}
personas: {P1: {frames, presencia_pct, posicion_media, re_enlaces_tras_corte,
                resumen: {signal: number | null}, cobertura, serie: {t: [...], signal: [...]},
                hablante?, al_hablar?, al_escuchar?}}
imagenes_estaticas: {E1: {...}}       # faces that do not move (photos, thumbnails, posters)
hablantes: {S1: {persona, puntaje, metodo}}
senales_no_disponibles: {signal: reason}  # e.g. nods with fps < 5
advertencias: [...], definiciones: {...}, aviso, rendimiento: {segundos, frames_por_segundo, config}
```

`null` means **not measurable** (not seen, or the fps is too low). It is never filled with 0.
`P1, P2...` are numbered by mean position (left to right, top to bottom).
`serie` is per second (average of the frames in that second).

## How it works

1. **Per-frame detection** (MediaPipe Tasks, IMAGE mode, CPU): FaceLandmarker (478 points +
   52 blendshapes) on the full frame; then, for each face, PoseLandmarker on a crop around
   that face (so the pose stays tied to its face and, in split screen, does not mix people
   from neighboring cells). HandLandmarker is optional (`--hands`).
2. **Duplicate faces**: if two detections overlap (IoU > 0.3), the larger one is kept.
3. **Shot cuts**: Bhattacharyya distance between HSV histograms (16x8) of consecutive frames
   > 0.35 (threshold tested only on synthetic data: the real clip has no cuts).
4. **Tracking (stable IDs)**: greedy matching by face-center distance (≤ 12 % of the frame
   width within a shot, ≤ 8 % after a cut) and similar size (0.6x–1.67x). Tracks with < 5 %
   of the frames are dropped (audience, false positives).
5. **Static image**: if the standard deviation of the face center is < 6 % of the face width
   over the whole video, it is a photo/thumbnail and is moved to `imagenes_estaticas`
   (with its `resumen`, so a real, very still listener is not lost: that margin has not been
   tested with real motionless people). In the clip: photos 0.003 and 0.024, people 0.15–0.22.
6. **Smoothing**: at fps ≥ 4, a 3-frame moving median over head angles and pose points
   before computing speeds (the detector jitters 1–3° per frame).
7. Speeds only between **consecutive frames of the same shot**.

## Signals: formula and limits

Notation: `sw` = shoulder width in pixels; `dt = 1/fps`. A pose point is valid if
`visibility ≥ 0.5`, `presence ≥ 0.5` and it falls inside the crop.

| signal | formula | limits |
|---|---|---|
| `energia_movimiento` | median of `mean(‖Δp‖) / sw / dt` over shoulders, elbows and wrists valid in both frames (shoulder widths/s) | at fps < 2 it measures displacement between distant samples, not gesture speed. Face-only shots: null |
| `movimiento_cabeza` | median of `√(Δyaw² + Δpitch²) / dt` (°/s) | underestimates at low fps. Noise floor measured at 10 fps (after smoothing): 1.0 °/s on a well-detected photo, **21.8 °/s on a badly detected photo** (partial face); real people in the clip: 7–15 °/s. Check `temblor_deteccion_grados` |
| `temblor_deteccion_grados` | median of what the 3-frame moving median removes from (yaw, pitch), in degrees (fps ≥ 4 only) | quality indicator: above 1.0°, nods/head shakes come out `null` and a warning is added. Threshold calibrated on a single clip (well-detected photo 0.09°, people 0.34–0.63°, badly detected photo 1.12°) |
| `manos_visibles_pct` | % of frames (with visible shoulders) with at least one valid wrist | MediaPipe sometimes "invents" off-frame wrists; they are filtered by visibility, but not all of them |
| `manos_en_zona_de_gesto_pct` | % of frames with a valid wrist above `shoulders + 1.2·sw` | hands on the desk or lap do not count |
| `gestos_por_min` | local wrist-speed peaks `≥ 1.5 sw/s`, ≥ 0.4 s apart, per observed minute | **requires fps ≥ 4**; otherwise `null` |
| `asentimientos_por_min` | events of ≥ 2 consecutive pitch swings of ≥ 4° each, ≤ 0.8 s each, with more range in pitch than in yaw (turning points with hysteresis) | **requires fps ≥ 5** (a 1–3 Hz oscillation needs at least twice as many samples) |
| `negaciones_por_min` | same, with yaw as the main axis | **requires fps ≥ 5** |
| `contacto_visual_aprox_pct` | % of frames with `|yaw| ≤ 20°`, `-25° ≤ pitch ≤ 20°` and no `eyeLook*` blendshape ≥ 0.7 | it is **head direction + eyes not far off**, not true gaze. On video calls people look at the screen, not the webcam: it will read "no contact" even when they are paying attention |
| `apertura_postural` | median of `|x_left_wrist − x_right_wrist| / sw` with both wrists valid | null on face shots; in split screen the crop can reach into the neighboring cell |
| `brazos_cruzados_pct` | % of frames (both wrists valid) with each wrist > 0.1·sw past the midline and both between the shoulders and `shoulders + 2.5·sw` | 2D heuristic; hands held together in front can count as crossed |
| `expresividad_facial` | mean temporal standard deviation of 19 non-mouth blendshapes (brows, cheeks, squinting/wide eyes, smile, frown, lip press, nose) | `jawOpen`/`mouthOpen`/blinking are excluded because speaking moves them on its own; even so, speaking raises this number somewhat |
| `activacion_facial_media` | per-frame mean of those 19 blendshapes | depends on lighting and on each person's face: compare a person with themselves, not across people |
| `sonrisa_pct` | % of frames with `mean(mouthSmileLeft, mouthSmileRight) ≥ 0.4` | a smile is not joy; it can be politeness or irony |
| `boca_abierta_media` | mean of `jawOpen` | rises while speaking; used to match speakers |
| `yaw_mediana`, `pitch_mediana` | angles of the face-plane normal (outer eyes 33/263, forehead 10, chin 152), weak projection | MediaPipe's transformation matrix is not used because it assumes a camera centered on the frame: in split screen it would tilt the faces in the corners |

### Speaking vs listening

If turns are passed, each person gets `al_hablar` and `al_escuchar` (same signals, filtered
to frames where their label speaks vs where another one speaks; overlaps are ignored).
Label → person matching:

- with `speaker_map`: whatever it says (recommended);
- without it: a mouth **heuristic**: for each (speaker, person) pair, the mean `jawOpen`
  while that label speaks is compared with while another one speaks, and pairs are assigned
  greedily by largest difference (> 0.02). It is reported with a `metodo` that says
  "heuristic" and its score. It fails if the speaker leaves the frame while talking or if
  the camera only shows the listener.

## General limits (read them before drawing conclusions)

- **fps**: at 0.5 fps only "snapshot" signals are reliable (approx. eye contact, smile,
  openness, visible hands). Anything temporal needs video at ≥ 5–10 fps (`--video`).
- **Identity**: there is no face recognition. After a shot cut, tracks are re-linked by
  position only; in shows that alternate shots (A centered, then B centered) **two people can
  be mixed into one ID**. It is counted in `re_enlaces_tras_corte` and a warning is added.
- **Detection**: a cap, a strong profile, a small face (< 3 % of the width) or looking far
  down make the face go undetected in some frames (in the test clip, a person wearing a cap
  was detected in only ~15 % of the frames). Low presence does not mean absence.
- **Split screen**: the pose comes from a crop around the face, bounded halfway to the
  neighboring faces (including those seen in the last 30 frames of the same shot). Without
  that bound, in the test clip one person's pose grabbed "hands" from the cell below (76 %
  false visible hands). The bound is conservative: it can cut off real hands near the edge.
  It does not detect the cell borders themselves.
- **Nods/head shakes are not validated against human counts**: the tests are synthetic; the
  real clip has no ground truth. A badly detected photo produced 13 "nods"/min before the
  jitter filter.
- **Faces in graphics** (ads, thumbnails) are detected; if they do not move they are moved
  to `imagenes_estaticas`, but a video inside the video would count as a person.
- **Comparisons between people** (e.g. "A smiles more than B") depend on camera, lighting
  and each face's features. Comparing a person with themselves is more solid (speaking vs
  listening, start vs end).

## Measured performance

Mac M5 (CPU, a single Python thread), 854x480 frames, split screen with 3 people and 2 faces
from an ad (5 faces per frame), 300 frames:

| configuration | frames/s |
|---|---|
| FaceLandmarker only | 88–93 |
| face + pose lite per face (default) | 19.4–19.5 |
| face + pose full per face | 17.7 |
| face + pose lite + hands | 10.7–13.1 |

(Two runs on 2026-12-14 with other processes on the Mac; it varies with load.)

Cost grows with the number of faces (one pose per face).

## Models and licenses

MediaPipe models from `storage.googleapis.com/mediapipe-models` (`latest` URLs, sha256 as of
2026-12-14 in `logos_nonverbal/detect.py`): `face_landmarker`, `pose_landmarker_lite/full`,
`hand_landmarker`. **License not verified here**: they are believed to be Apache-2.0 like the
`mediapipe` library, but check each model's current model card before redistributing them
(that is why they are not committed; they are downloaded).

## Test clip

"Modern Day Debate - Aron Ra vs Nathan Thompson flat earth debate (2020)", by
**Modern-Day Debate**, license **CC BY 3.0**, via Wikimedia Commons
(`File:Modern Day Debate - Aron Ra vs Nathan Thompson flat earth debate (2020).webm`).
A 30 s segment (from second 100) is used for tests only; it is not committed.

## Tests

```bash
.venv/bin/python -m pytest -q
```

Synthetic tests (oscillations, peaks, posture, tracking, cuts, speakers, strict JSON without
NaN) and a real-clip test that is skipped if the clip or the models are missing.
