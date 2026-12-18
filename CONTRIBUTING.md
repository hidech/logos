# Contributing to Logos

Thanks for helping. Logos is small and opinionated, so a short read here saves a round of review.

## Two rules that make Logos trustworthy

1. **Measured and interpreted never mix.** Anything that comes from a model is labeled as model output in the schema
   (`backend/logos/schema.py`) and in the UI. Measured signals (talk time, interruptions, pace, pauses, fillers,
   movement) are computed without an LLM and must stay deterministic.
2. **Symmetry.** No prompt or feature may favor one side or one worldview. The symmetry test swaps who holds which
   position and diffs the prompt; it must pass.

## Before you open a PR

```bash
(cd backend && ../.venv/bin/python -m pytest -q)
(cd packages/providers && ../../.venv/bin/python -m pytest -q)
(cd packages/nonverbal && ../../.venv/bin/python -m pytest -q)
```

- UI change: attach a before/after screenshot. `node frontend/scripts/shots.mjs <video-id>` regenerates the
  README screenshots against a running instance (`LOGOS_URL` picks the port).
- New provider: implement `backend/logos/providers/base.py`, validate against the same JSON schema, and add its
  prices to `packages/providers/logos_providers/prices.yaml` with a source and the date you checked them.
- Never commit `data/`, `.env` or `settings.local.json`; they are git-ignored for a reason.

## Reporting a bug

Open an [issue](https://github.com/hidech/logos/issues) with your OS and chip, the provider and model, and the stage
that failed, with the error message the processing screen shows (it is also saved in `data/<id>/status.json`).
