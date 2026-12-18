<div align="center">

<img src="docs/assets/logo.svg" width="112" alt="Logos logo: an italic lambda with a blue and a gold dot, the two sides of a debate">

# Logos

**Learn to debate by studying real debates.**<br>
Drop in a debate video. Logos maps every argument, flags *possible* fallacies with a confidence score,
checks whether each question was actually answered, and builds the strongest version of each side.
All on your own machine.

[![License: MIT](https://img.shields.io/badge/license-MIT-EEEAE1?labelColor=0E0E0F)](LICENSE)
![Local-first](https://img.shields.io/badge/local--first-Whisper%20%2B%20pyannote%20%2B%20Ollama-6F9EFA?labelColor=0E0E0F)
![Platform](https://img.shields.io/badge/macOS-Apple%20Silicon-DCB749?labelColor=0E0E0F)
![AI-agnostic](https://img.shields.io/badge/AI-Ollama%20(tested)%20%C2%B7%20Claude%20%C2%B7%20OpenAI%20%C2%B7%20Gemini%20(untested)-A487E6?labelColor=0E0E0F)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-7FB77E?labelColor=0E0E0F)](CONTRIBUTING.md)

[Quickstart](#quickstart) · [Features](#what-you-get) · [How it works](#how-it-works) · [What works today](#what-works-today) · [Limitations](#honest-limitations) · [Help](#getting-help) · [Español](README.es.md)

<img src="docs/assets/demo.gif" width="860" alt="Logos: library, processing, analysis timeline, measured signals and summary">

</div>

## Why

- **Debates go by too fast to learn from.** You miss the dodge and the straw man while they happen. Logos pins each finding to the second, with the exact quote, so you can jump back to it.
- **Most tools pick a winner. Logos doesn't.** It shows the structure and technique of *both* sides with the same rigor, and gives you each side's steelman.
- **Your videos stay yours.** Transcription, speaker separation and the default AI all run locally. Nothing leaves your machine unless *you* pick a cloud provider.

## What you get

| | Measured (deterministic, no AI) | Interpreted by the model (always labeled) |
|---|---|---|
| **Who spoke** | Talk time, % of the floor, turns, longest monologue | Thesis and key arguments of each side |
| **How** | Interruptions (voice overlap >= 0.3 s), words per minute, pauses, response latency, filler words (a *minimum*) | Evidence, tactics, *possible* fallacies (closed list such as *straw man*, *false dilemma*, *appeal to authority*; each with a quote, a timestamp and a 0-1 confidence) |
| **Did they answer?** | | Each question marked *Answers*, *Evades* or *Answers something else* |
| **Fairness** | Fairness meter: balance of time and interruptions | |
| **Body** | Movement energy, gestures, head nods (MediaPipe, optional) | Non-verbal observations *only* when backed by a measured signal |
| **Learning** | | Steelman of each side, counter-arguments, lessons with drills |

Works on any recorded debate: science, politics, philosophy, religion and worldviews. The position of each side is only ever a *suggestion* you confirm; Logos never picks a side. Tested so far on worldview debates and a flat-earth debate.

Plus: a synced transcript that follows the video, a timeline with markers you can jump between (`[` `]`), keyboard shortcuts,
an **I disagree** button on every finding, and export to an [Argdown](https://argdown.org) argument map.

**Languages.** The interface is in English by default, with Spanish available under **Settings → Interface language**.
**Settings → AI output language** controls the language of the analysis: *follow the interface language*, *same as the video*,
*English* or *Spanish*. Quotes are always verbatim, in the language they were spoken.

<table>
<tr>
<td width="50%"><img src="docs/capturas/04-analisis.png" alt="Analysis view: video, synced transcript, timeline with markers and a possible ad hominem with confidence 0.85"></td>
<td width="50%"><img src="docs/capturas/06-medido.png" alt="Measured tab: words per minute, filler words, pauses and response latency per speaker"></td>
</tr>
<tr>
<td><sub><b>Every finding is pinned to a second and a quote.</b> Possible fallacies show their confidence and why they are only "possible".</sub></td>
<td><sub><b>Measured, not guessed.</b> Pace, pauses, fillers and latency come from the audio, not from the LLM.</sub></td>
</tr>
</table>

<sub>Screenshots and demo GIF: the English interface, analysis by `gemma4:12b` running locally on a 3-minute excerpt of "Modern Day Debate - Aron Ra vs Nathan Thompson flat earth debate (2020)", Modern-Day Debate,
<a href="https://commons.wikimedia.org/wiki/File:Modern_Day_Debate_-_Aron_Ra_vs_Nathan_Thompson_flat_earth_debate_(2020).webm">CC BY 3.0 via Wikimedia Commons</a>, plus a synthetic debate generated with macOS voices (<i>Example</i> provider, no AI). The model's output is shown as it came out, mistakes included: it suggests "atheism" for the flat-earth speaker, which is why worldviews are only ever suggestions.</sub>

## What works today

| | Status |
|---|---|
| macOS on Apple Silicon | **Tested**: the whole pipeline (MLX Whisper, pyannote, MediaPipe, Ollama). A fresh `./setup.sh` install has not been re-verified since the English release |
| Linux | Not tested. Should fall back to faster-whisper; expect rough edges |
| Windows | Not supported |
| `ollama` (local, default) | **Tested** with `gemma4:12b` |
| `mock` (example data, no AI) | **Tested** |
| `claude-cli`, `anthropic`, `openai`, `gemini` | Adapters written and unit-tested with mocked responses; **not yet verified with real keys** |
| Full-video mode, URL download (yt-dlp) | Not tested |
| Training mode | Designed, not built |

## Quickstart

Requirements: macOS on Apple Silicon (tested), Python 3.12 via [uv](https://docs.astral.sh/uv/), `ffmpeg`, [bun](https://bun.sh) or Node, and [Ollama](https://ollama.com) for the local AI.

```bash
git clone https://github.com/hidech/logos && cd logos
./setup.sh                      # venv, dependencies, frontend, MediaPipe models, Whisper
ollama pull gemma4:12b          # default local model (sees images too)
./dev.sh                        # -> http://127.0.0.1:5181
```

### Models (one extra step, once)

| Model | Used for | Access |
|---|---|---|
| `mlx-community/whisper-large-v3-mlx-4bit` (Apple Silicon) / `Systran/faster-whisper-large-v3` (elsewhere) | transcription | open |
| [`pyannote/speaker-diarization-3.1`](https://huggingface.co/pyannote/speaker-diarization-3.1) + [`pyannote/segmentation-3.0`](https://huggingface.co/pyannote/segmentation-3.0) + `pyannote/wespeaker-voxceleb-resnet34-LM` | who speaks when | **gated** (MIT, free) |

1. Open both pyannote links above while logged in to Hugging Face and accept the conditions.
2. Create a *read* token at <https://huggingface.co/settings/tokens> and log in once: `.venv/bin/hf auth login`
   (or skip the login and pass it as `HF_TOKEN=hf_xxx` in the next step).
3. Download: `.venv/bin/python scripts/fetch_models.py`

The first download needs internet; after that Logos runs **fully offline** (`HF_HUB_OFFLINE=1` is set for every
worker, so it never downloads silently). `./setup.sh` and `./dev.sh` print these steps if pyannote is missing.

`./dev.sh stop` stops what `./dev.sh` started, **including a transcription or diarization that is running**
(the video is marked "interrupted" and resumes from its cache with *Retry*). If `./dev.sh` says Logos is already
running, run `./dev.sh stop` first. Ports: `LOGOS_WEB_PORT` (5181), `LOGOS_API_PORT` (8781); it only listens on `127.0.0.1`.

**Number of speakers:** by default pyannote estimates it (between 2 and 6). If you know it, set it when you
upload (1-6): forcing the right number is more accurate than auto.

<details>
<summary>Without the web UI (CLI)</summary>

```bash
cd backend
../.venv/bin/python -m logos.cli run ../debate.mp4 --provider mock          # no AI, example data
../.venv/bin/python -m logos.cli analyze <id> --provider ollama --model gemma4:12b
```
</details>

## How it works

```mermaid
flowchart LR
  V[Debate video] --> A[16 kHz audio]
  A --> W[Whisper<br/>word timestamps]
  A --> P[pyannote<br/>who speaks when]
  W & P --> T[Turns + measured signals<br/>no AI]
  V --> F[Frames] --> N[Non-verbal signals<br/>MediaPipe, optional]
  T & N --> L[AI provider<br/>Ollama local by default]
  L --> R[Validated JSON report<br/>timeline, fallacies, steelman]
```

Everything left of the AI step is **measured** and deterministic; only the last step is interpreted by a model, and the UI always labels which is which.

Each stage is cached in `data/<id>/`; re-analyzing with another provider only re-runs the last stage.
Heavy stages run in a subprocess that frees RAM when done, and one queue processes one video at a time (built for a 16 GB Mac).

## AI providers

Pick per video. Logos is AI-agnostic: every provider implements the same small interface ([`backend/logos/providers/base.py`](backend/logos/providers/base.py)) and is validated against the same JSON schema.

| Provider | Runs | Sees | Default model | Setup |
|---|---|---|---|---|
| `mock` | local | text | none (rules) | Nothing. The UI labels its output as **example data**. |
| `ollama` | local | text + images (vision models) | `gemma4:12b` | [Ollama](https://ollama.com) |
| `claude-cli` | local CLI -> Anthropic | text + images | `opus` | [Claude Code](https://claude.com/claude-code) logged in. **Personal use only**: a product for others should use an API key. |
| `anthropic` | cloud | text + images | `claude-opus-5-5` | `ANTHROPIC_API_KEY` |
| `openai` | cloud | text + images + video | `gpt-6.3-astra` | `OPENAI_API_KEY` |
| `gemini` | cloud | text + images + video | `gemini-4-hydrogen` | `GEMINI_API_KEY` |

Keys go in `.env` or in Settings (stored in `settings.local.json` with mode 600; the API never returns them in full).
The **cost estimator** shows its formula and uses the prices in [`prices.yaml`](packages/providers/logos_providers/prices.yaml) (each with source and date checked).
Prices and model names change: treat the estimate as approximate and verify with the provider.

## Privacy

With `mock` or `ollama` nothing leaves your computer: video, audio, transcript and analysis stay in `data/`.
With a cloud provider Logos sends the transcript, the measured signals and a few frames (or the full video in "video" mode); Settings marks which providers send data out.
`data/`, `.env` and `settings.local.json` are git-ignored.

## Honest limitations

- **Fallacy detection is probabilistic.** Detecting logical fallacies is still an open research problem ([Jin et al., 2022, *Findings of EMNLP*](https://doi.org/10.18653/v1/2022.findings-emnlp.532)). In our synthetic test, `gemma4:12b` missed a planted appeal to the majority and labeled as "ad hominem" the very sentence in which a speaker was *calling out* an ad hominem. That is why every finding is a *possible* fallacy with a confidence score and an "I disagree" button.
- **Body language is not emotion.** Logos measures movement, gestures and nods; it never claims what someone *feels*. Inferring emotions from facial movements is not reliable ([Barrett et al., 2019, *Psychological Science in the Public Interest*](https://doi.org/10.1177/1529100619832930)).
- **Quotes inherit transcription errors.** Logos re-anchors every quote and second to the transcript and warns when it can't find one, but Whisper makes mistakes too.
- **Interruptions** = voice overlap >= 0.3 s; an "uh-huh" counts. With similar voices on one mic pyannote can miss overlaps.
- **Filler words are a minimum**: Whisper tends to clean them up.
- **Person on screen <-> voice** is matched with a heuristic (the mouth that opens when that voice sounds) and labeled as such; fix it in the **Measured** tab ("P2 is Speaker 1") and only that stage is recomputed.
- **The symmetry test** checks that the *prompt* doesn't favor a worldview (it swaps who holds which position and diffs the prompt). It can't guarantee the *model* is unbiased.
- **Not yet tested:** cloud providers with real keys, full-video mode, URL download (yt-dlp), Linux (falls back to faster-whisper), and the Training mode (designed, not built).

## Repository layout

| Path | What |
|---|---|
| `backend/` | FastAPI app, pipeline, measured signals, `mock` and `ollama` providers, tests |
| `frontend/` | React 19 + Vite + Tailwind v4 UI |
| `packages/providers/` | Cloud + `claude-cli` adapters, cost estimator, `prices.yaml` |
| `packages/nonverbal/` | MediaPipe face / pose / hands signals (no LLM) |
| `design/` | Design system: tokens, components, mockups, measured contrast ratios ([DESIGN.md](design/DESIGN.md), [COMPONENTS.md](design/COMPONENTS.md)) |

## Tests

```bash
(cd backend && ../.venv/bin/python -m pytest -q)               # measured signals, providers, symmetry, Argdown
(cd packages/providers && ../../.venv/bin/python -m pytest -q)  # adapters, schema repair, costs, key redaction
(cd packages/nonverbal && ../../.venv/bin/python -m pytest -q)  # non-verbal signals
.venv/bin/python scripts/make_test_clip.py data/_testclips     # synthetic debate with ground truth (macOS voices)
```

## Roadmap

- [ ] Training mode: record your own answer to an objection and compare it with a reference ([mockup](design/capturas/3-entrenamiento-1440x900.png))
- [ ] Linux + NVIDIA tested end to end
- [ ] Cloud providers verified with real keys; full-video mode
- [ ] Search across your whole debate library

## Getting help

- **Bug or question:** open an [issue](https://github.com/hidech/logos/issues). Include your OS, chip, the provider and the stage that failed (the processing screen shows it).
- **Idea:** open an issue describing the debate you wanted to study and what Logos missed.

## Contributing

Issues and PRs are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first: it has the two rules that make Logos trustworthy (measured and interpreted never mix; symmetry) and the tests to run.

If Logos helps you study a debate, a star helps other people find it.

## Acknowledgments

Logos stands on open work: [Whisper](https://github.com/openai/whisper) and [MLX Whisper](https://github.com/ml-explore/mlx-examples), [pyannote](https://github.com/pyannote/pyannote-audio), [MediaPipe](https://github.com/google-ai-edge/mediapipe), [Ollama](https://ollama.com) and [Argdown](https://argdown.org). Demo footage: Modern-Day Debate (CC BY 3.0).

## License

[MIT](LICENSE). Bundled fonts (Inter, Newsreader, JetBrains Mono) keep their own OFL licenses (see `frontend/src/design/fonts/`).
MediaPipe is Apache-2.0; its `.task` models are downloaded by `packages/nonverbal/scripts/fetch_models.sh` from Google's servers, not redistributed here.
Speech models are downloaded from Hugging Face under their own licenses (pyannote: MIT).

---

<div align="center"><sub><b>Español:</b> Logos analiza videos de debates para aprender a debatir, todo en tu equipo. <a href="README.es.md">Lee el README en español</a>.</sub></div>
