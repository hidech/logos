#!/usr/bin/env python3
"""Readable summary of a saved analysis. Usage: python scripts/show_analysis.py data/<id>/analysis/<file>.json"""
import json
import sys

a = json.load(open(sys.argv[1]))
x = a["analysis"]
print(a["provider"], a["model"], a["seconds"], "s", a.get("provider_meta"))
print("TOPIC:", x["topic"])
for c in x.get("chapters", []):
    print("  CHAPTER", c["t_start"], c["t_end"], c["title"])
for s in x["speakers"]:
    print("==", s["speaker_id"], s["display_name"], s["worldview_tags"], "|", s["thesis"][:110])
    st = s["steelman"] or {}
    print("   steelman:", (st.get("thesis") if isinstance(st, dict) else st or "")[:140], "| premises:", len(st.get("premises", [])) if isinstance(st, dict) else 0)
    for g in s["key_arguments"]:
        print("   ARG", g["t_start"], g["claim"][:90])
    for f in s["fallacies"]:
        print("   FAL", f["name"], f["confidence"], f["t"], f["quote"][:70])
    for n in s["nonverbal_observations"]:
        print("   NV", n["observation"][:90])
for q in x["questions"]:
    print("Q", q["question_speaker"], q["question_t"], "->", q["answer_speaker"], q["answer_t"], q["verdict"], q["confidence"], q["question_quote"][:60])
for l in x["lessons"]:
    print("L", l["title"])
