# logos-providers

AI adapters for **Logos** (debate analysis). Each adapter receives an `AnalysisRequest`
(timestamped transcript, speakers, measured signals, frames and, if requested, the video)
and returns the analysis JSON, validated against `logos.schema.Analysis`.

It implements the interface in `backend/logos/providers/base.py`. The main app loads
`logos_providers.PROVIDERS` when this package is importable.

```python
from logos_providers import PROVIDERS
prov = PROVIDERS["gemini"]()            # "openai" | "gemini" | "anthropic" | "claude-cli"
ok, reason = prov.available()           # does not call the model
analysis = prov.analyze(request)        # dict shaped like Analysis + "_meta" (usage and cost)
prov.last_usage                         # tokens, calls, whether a repair happened, estimated cost
```

## Providers

| Provider | Capabilities | Native video? | Default model | Approx. cost of a 10-min debate |
|---|---|---|---|---|
| `gemini` | text, image, video | **Yes** (Files API) | `gemini-4-hydrogen` | **~$0.16** with video · ~$0.08 with 12 frames |
| `openai` | text, image, video | **Yes**, only `gpt-6.3-astra` (`video_read` tool) | `gpt-6.3-astra` | **~$0.89 to $2.42** with video · ~$0.49 with 12 frames |
| `anthropic` | text, image | No (frames + transcript) | `claude-opus-5-5` | ~$0.25 Opus · ~$0.12 Sonnet · ~$0.006 Haiku |
| `claude-cli` | text, image | No (frames + transcript) | alias `opus` | No per-token charge: it uses up your subscription limit |

**All amounts are approximate. Verify them before deciding.** Prices live in
`logos_providers/prices.yaml`, and each block carries its source and the date it was checked
(2026-12-14). You can edit them. If a model is missing a price, the estimator fails with a
clear message instead of inventing a number.

### How the cost was calculated (`logos_providers.costs.estimate`)

Assumptions, the same for every provider (they are parameters you can change):

- **Transcript:** 10 min × 350 tokens/min = **3,500 tokens**. That comes from about 150 words per minute × ~1.6 tokens per word, plus timestamps.
- **Fixed prompt:** system + JSON schema + signals ≈ **4,000 tokens**.
- **Output:** JSON ≈ 5,000 tokens + reasoning ≈ 3,000 tokens = **8,000 tokens**.
- **Frames:** 12, at 1280×720.

| Case | Input (tokens) | Arithmetic |
|---|---|---|
| Gemini 4 Hydrogen, full video | 4,000 + 3,500 + 600 s × (66 per frame at 1 fps + 32 audio) = 4,000 + 3,500 + 58,800 = **66,300** | 66,300 × $1.50/1M + 8,000 × $7.50/1M = $0.0994 + $0.0600 = **$0.16** |
| Gemini 4 Hydrogen, 12 frames | 4,000 + 3,500 + 12 × 258 (assumed) = **10,596** | 10,596 × $1.50/1M + 8,000 × $7.50/1M = **$0.076** |
| OpenAI gpt-6.3-astra, video (reads 100 % at 1 fps) | 4,000 + 3,500 + 600 s × (404 per 768×432 image + 20 audio) = **261,900** | 261,900 × $8/1M + 8,000 × $40/1M = $2.095 + $0.320 = **$2.42** |
| OpenAI gpt-6.3-astra, video (reads 25 %) | 4,000 + 3,500 + 150 s × 424 = **71,100** | 71,100 × $8/1M + 8,000 × $40/1M = **$0.89** |
| OpenAI gpt-6.3-astra, 12 frames | 4,000 + 3,500 + 12 × 1,123 = **20,976** | 20,976 × $8/1M + 8,000 × $40/1M = **$0.49** |
| Claude Opus 5.5, 12 frames | 4,000 + 3,500 + 12 × (⌈1280/28⌉ × ⌈720/28⌉ = 46 × 26 = 1,196) = **21,852** | 21,852 × $4/1M + 8,000 × $20/1M = $0.087 + $0.160 = **$0.25** |
| Claude Sonnet 5.5, same | **21,852** | 21,852 × $2/1M + 8,000 × $10/1M = **$0.12** |
| Claude Haiku 5.5, same | **21,852** | 21,852 × $0.10/1M + 8,000 × $0.50/1M = **$0.006** |

Notes:

- **OpenAI with video has no fixed cost.** The model decides how many segments it reads and at what fps, so a range is given instead. If it reads at 2 fps, input goes over 272K tokens and falls into the long-context tier ($16 / $60 per 1M). To see what was actually spent, check `_meta.usage`.
- OpenAI's 404 tokens per image come from the official example: 4 frames at 768×432 ≈ 1,616 tokens. For 1280×720 it was scaled by area, which is an approximation.
- Gemini 3.8 Flash **doubles its price on 2027-01-01** ($0.75 → $1.50 input). `prices.yaml` supports dated prices.
- With Claude Haiku 5.5, a request over 100K tokens pays the higher tier ($0.50 / $2.50).
- The 8,000 output tokens are an assumption. With more reasoning (high "effort") it can go up a lot, and with Opus and Astra the output is most of the cost.

## Privacy

| Provider | Where do the video and images go? |
|---|---|
| `gemini` | With full video, the mp4 is uploaded to Google (Files API) and **deleted when done** (`keep_uploaded_file` keeps it). With frames, the images go inside the request. |
| `openai` | With video, the mp4 is uploaded to OpenAI (Files API, `purpose=user_data`) and **deleted when done**. According to the guide, OpenAI processes a temporary copy. With frames, they go inside the request. |
| `anthropic` | Only frames and transcript, inside the request. Never the video. |
| `claude-cli` | Same as `anthropic`, but with your personal account: Claude Code reads the frames from your disk with the Read tool. |

Every provider sends the transcript to the cloud. To keep everything on your machine, use the
main app's local provider (Ollama).

## Keys

- The key the Logos app passes in `settings` is used first (`openai_api_key`, `gemini_api_key`, `anthropic_api_key`; the app takes them from `settings.local.json`, its `.env` or the environment). A masked value (`••••`) is ignored.
- Otherwise, it is read from the environment or from a `.env` (see `.env.example`): `OPENAI_API_KEY`, `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) and `ANTHROPIC_API_KEY`.
- Keys are never printed or logged, and error messages never include them: anything that looks like a key (`sk-…`, `AIza…`) is redacted. A test checks this.
- `.env` is in `.gitignore`.

## claude-cli: personal use only

`claude-cli` runs `claude -p --output-format json` with **your subscription**. It is meant for
you to use on your own machine. If Logos is offered to other people, each of them must use
their own API key (the `anthropic` provider): Anthropic's terms do not allow reselling or
sharing access to a personal subscription. Check the current terms before distributing.

How each call is isolated:

- `--safe-mode`: does not load your CLAUDE.md, skills, hooks or MCP.
- Its own `--system-prompt` and `--json-schema` with the schema.
- `--tools Read`, `--add-dir` (only the frames folder) and `--permission-prompts none`.
- Temporary working directory and `--no-session-persistence`.
- **`ANTHROPIC_API_KEY` and `ANTHROPIC_AUTH_TOKEN` are removed from the environment**, so it uses the subscription and does not bill the API without you noticing.
- The binary path is set with `CLAUDE_BIN` or `settings["claude_bin"]`. If neither is set, it looks in the PATH and in `~/.local/bin/claude`.

You must be logged in: open `claude` in a **local** terminal and use `/login`.
Over SSH, the macOS Keychain may be locked and the CLI answers "Not logged in".

## Options (provider `settings` or `request.settings`)

The Logos app passes its full settings as `settings`. To avoid clashing with other keys, put
each provider's options in a sub-dictionary named after it, for example
`settings["openai"] = {"reasoning_effort": "medium"}`. A flat key is also accepted.

| Option | Providers | Default |
|---|---|---|
| `model` | all | see the table above (`request.model` takes precedence) |
| `timeout_s` / `max_retries` | all | 600–1200 s / 2 (SDK retries) |
| `effort` | anthropic, claude-cli | `high` (anthropic) |
| `reasoning_effort` | openai | `high` |
| `structured_output` | anthropic | `True` (`output_config.format` with `anthropic.transform_schema`) |
| `strict_schema` | openai | `False`. The pydantic schema has optional fields; with `True` it is converted to the strict form. |
| `video_text_format` | openai | `False`. The docs do not confirm it can be combined with `video_read`. |
| `media_resolution` | gemini | `MEDIA_RESOLUTION_LOW` (~100 tokens/s of video) |
| `upload_timeout_s` | gemini | 600 |
| `keep_uploaded_file` | openai, gemini | `False` |
| `image_detail` | openai | `auto` |

## Structured JSON and repair

1. Each provider asks for JSON with the mechanism it has: `text.format` on OpenAI, `response_json_schema` on Gemini, `output_config.format` on Anthropic and `--json-schema` on the CLI.
2. The response is validated with `logos.schema.Analysis`.
   `null`s are stripped before validating: every optional field has a default.
3. If it fails, there is **a single retry** that passes the model the error and its previous response. If it fails again, a `ProviderError` is raised with a readable message.
4. `_meta.usage.repaired` says whether a repair happened. Usage adds up both calls.
5. `claude-cli` does not retry if the connection drops: it only has the timeout. The others use their SDK's retries (`max_retries`).

## Install and tests

```bash
uv venv -p 3.12 .venv
uv pip install --python .venv/bin/python -e ".[all,dev]"
.venv/bin/python -m pytest -q
```

- Tests make no paid calls: they use fake clients. The only real recorded CLI output (2026-12-14) is an error: **"Not logged in"**. So the successful `claude-cli` path is **not yet tested end to end**.
- Real `claude-cli` test (ONE call, with your subscription and logged in): `.venv/bin/python scripts/smoke_claude_cli.py`. If the CLI answers, its output is saved to `tests/fixtures/claude_cli_real_output.json`.
- The Logos backend is looked up in `PYTHONPATH`, then `LOGOS_BACKEND` and finally `backend/` in this same repo (`../../backend`).

## Sources (checked on 2026-12-14)

- OpenAI, video: https://developers.openai.com/api/docs/guides/tools-video-understanding
- OpenAI, pricing: https://developers.openai.com/api/docs/pricing
- OpenAI, models: https://developers.openai.com/api/docs/models
- Gemini, video: https://aistudio.google.com/docs/video-understanding (`ai.google.dev/...` redirects here)
- Gemini, pricing: https://aistudio.google.com/docs/pricing
- Gemini, models: https://aistudio.google.com/docs/models
- Anthropic, pricing: https://platform.claude.com/docs/en/about-claude/pricing
- Anthropic, images: https://platform.claude.com/docs/en/build-with-claude/vision
- Anthropic, structured output: https://platform.claude.com/docs/en/build-with-claude/structured-outputs
