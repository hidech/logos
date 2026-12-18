#!/usr/bin/env python3
"""Compare the pipeline output with the ground truth of the synthetic clip.

Usage: python scripts/eval_truth.py data/<id> data/_testclips/debate_sintetico.truth.json
Measures: % of words assigned to the right speaker (by time), detected interruptions.
"""
import json
import sys
from collections import Counter
from pathlib import Path

d, truth_p = Path(sys.argv[1]), Path(sys.argv[2])
turns = json.loads((d / "turns.json").read_text())
sa = json.loads((d / "signals_audio.json").read_text())
truth = json.loads(truth_p.read_text())


def true_spk(t):
    hits = [x["speaker"] for x in truth["turns"] if x["start"] - 0.2 <= t <= x["end"] + 0.2]
    return hits[-1] if hits else None


pairs = Counter()
for tr in turns:
    for w in tr["words"]:
        ts = true_spk((w["start"] + w["end"]) / 2)
        if ts:
            pairs[(tr["speaker"], ts)] += 1
mapping = {}
for (p, t), n in pairs.most_common():
    if p not in mapping and t not in mapping.values():
        mapping[p] = t
ok = sum(n for (p, t), n in pairs.items() if mapping.get(p) == t)
tot = sum(pairs.values())
print(f"turns: pipeline={len(turns)} truth={len(truth['turns'])}")
print(f"words with the right speaker: {ok}/{tot} = {ok / tot:.1%}  (map {mapping})")
print(f"detected interruptions: {sa['interruptions']}  truth: {truth['overlaps']}")
print(f"balance: {sa['fairness']['balance']}")
for k, v in sa["speakers"].items():
    print(k, {x: v[x] for x in ("speaking_time_s", "turns", "wpm", "fillers_per_min", "longest_turn_s")},
          "fillers:", v["fillers"]["by_word"], "pauses:", v["pauses"]["count"])
