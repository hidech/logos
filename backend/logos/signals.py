"""Señales MEDIDAS del audio/transcript (deterministas, sin LLM).

Todo lo de aquí se etiqueta "medido" en la UI. Los límites se documentan junto a cada cálculo.
"""
from __future__ import annotations

import re
import unicodedata
from collections import defaultdict

# Muletillas. Ojo: "este", "bueno", "pues", "o sea", "like", "so" también son palabras normales;
# solo contamos "este"/"bueno"/"pues"/"so"/"like" cuando van al inicio de frase o seguidas de pausa/coma.
FILLERS_ALWAYS = {
    "es": ["eh", "ehh", "em", "emm", "mm", "mmm", "ah", "eeh", "o sea", "digamos", "¿no?", "tipo"],
    "en": ["um", "uh", "uhm", "erm", "hmm", "mm", "you know", "i mean", "kind of", "sort of"],
}
FILLERS_CONTEXT = {"es": ["este", "bueno", "pues", "entonces"], "en": ["like", "so", "well", "basically", "actually"]}

PAUSE_MIN_S = 0.7        # silencio entre palabras del mismo turno que cuenta como pausa
LONG_PAUSE_S = 2.0
TURN_MERGE_GAP_S = 3.0   # mismo hablante sin que hable otro y hueco < 3 s = mismo turno (si no, las pausas largas partirían el turno y nunca se contarían)
INTERRUPT_MIN_OVERLAP_S = 0.3
INTERRUPTED_MIN_TALK_S = 1.0


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^\w\s¿?]", "", s).strip()


# ---------------------------------------------------------------- hablantes y turnos

def speaker_map(diar_segments: list[dict]) -> dict[str, str]:
    """Etiquetas de pyannote -> S1, S2... por orden de aparición."""
    order: dict[str, str] = {}
    for seg in sorted(diar_segments, key=lambda s: s["start"]):
        if seg["label"] not in order:
            order[seg["label"]] = f"S{len(order) + 1}"
    return order


def assign_words(words: list[dict], diar_segments: list[dict], smap: dict[str, str]) -> list[dict]:
    """A cada palabra le asigna el hablante con más solapamiento temporal; si no hay, el más cercano."""
    segs = sorted(diar_segments, key=lambda s: s["start"])
    out = []
    for w in words:
        best, best_ov = None, 0.0
        for s in segs:
            if s["end"] < w["start"]:
                continue
            if s["start"] > w["end"]:
                break
            ov = min(w["end"], s["end"]) - max(w["start"], s["start"])
            if ov > best_ov:
                best, best_ov = s, ov
        if best is None and segs:
            mid = (w["start"] + w["end"]) / 2
            best = min(segs, key=lambda s: min(abs(s["start"] - mid), abs(s["end"] - mid)))
        out.append({**w, "speaker": smap[best["label"]] if best else "S?"})
    return out


def build_turns(words: list[dict], merge_gap: float = TURN_MERGE_GAP_S) -> list[dict]:
    turns: list[dict] = []
    for w in words:
        if turns and turns[-1]["speaker"] == w["speaker"] and w["start"] - turns[-1]["end"] < merge_gap:
            t = turns[-1]
            t["end"] = w["end"]
            t["words"].append(w)
        else:
            turns.append({"speaker": w["speaker"], "start": w["start"], "end": w["end"], "words": [w]})
    for t in turns:
        t["text"] = _join(t["words"])
    return turns


def _join(words: list[dict]) -> str:
    return " ".join(w["w"] for w in words).replace(" ,", ",").replace(" .", ".")


# ---------------------------------------------------------------- señales

def speaking_time(diar_segments: list[dict], smap: dict[str, str]) -> dict[str, float]:
    """Segundos hablados por hablante (unión de sus segmentos, sin contar doble)."""
    by: dict[str, list] = defaultdict(list)
    for s in diar_segments:
        by[smap[s["label"]]].append((s["start"], s["end"]))
    out = {}
    for spk, iv in by.items():
        iv.sort()
        total, cur_s, cur_e = 0.0, None, None
        for a, b in iv:
            if cur_e is None or a > cur_e:
                if cur_e is not None:
                    total += cur_e - cur_s
                cur_s, cur_e = a, b
            else:
                cur_e = max(cur_e, b)
        if cur_e is not None:
            total += cur_e - cur_s
        out[spk] = round(total, 2)
    return out


def interruptions(diar_segments: list[dict], smap: dict[str, str]) -> list[dict]:
    """Evento = B empieza a hablar mientras A sigue hablando (solape >= 0.3 s) y A llevaba >= 1 s.

    Limitación: con un solo micrófono y voces parecidas pyannote puede no ver el solape.
    Tampoco distingue una interrupción de un "ajá" de asentimiento (backchannel).
    """
    segs = sorted(diar_segments, key=lambda s: s["start"])
    events = []
    for i, b in enumerate(segs):
        for a in segs[:i]:
            if a["label"] == b["label"]:
                continue
            if a["start"] < b["start"] < a["end"]:
                overlap = min(a["end"], b["end"]) - b["start"]
                if overlap >= INTERRUPT_MIN_OVERLAP_S and b["start"] - a["start"] >= INTERRUPTED_MIN_TALK_S:
                    events.append({"t": round(b["start"], 2), "by": smap[b["label"]], "of": smap[a["label"]],
                                   "overlap_s": round(overlap, 2)})
                    break
    return events


def overlap_total(diar_segments: list[dict]) -> float:
    pts = []
    for s in diar_segments:
        pts += [(s["start"], 1), (s["end"], -1)]
    pts.sort()
    active, last, total = 0, None, 0.0
    for t, d in pts:
        if active >= 2 and last is not None:
            total += t - last
        active += d
        last = t
    return round(total, 2)


def pauses(turns: list[dict]) -> dict[str, dict]:
    """Pausas DENTRO de los turnos de cada hablante (silencio entre palabras >= 0.7 s)."""
    out: dict[str, dict] = defaultdict(lambda: {"count": 0, "long_count": 0, "total_s": 0.0, "items": []})
    for t in turns:
        ws = t["words"]
        for w1, w2 in zip(ws, ws[1:]):
            gap = w2["start"] - w1["end"]
            if gap >= PAUSE_MIN_S:
                o = out[t["speaker"]]
                o["count"] += 1
                o["total_s"] += gap
                o["long_count"] += gap >= LONG_PAUSE_S
                o["items"].append({"t": round(w1["end"], 2), "dur": round(gap, 2)})
    for o in out.values():
        o["total_s"] = round(o["total_s"], 2)
        o["mean_s"] = round(o["total_s"] / o["count"], 2) if o["count"] else 0.0
    return dict(out)


def response_latency(turns: list[dict]) -> dict[str, float]:
    """Tiempo medio que tarda cada hablante en responder cuando cambia el turno (negativo = se pisa)."""
    acc: dict[str, list] = defaultdict(list)
    for prev, cur in zip(turns, turns[1:]):
        if prev["speaker"] != cur["speaker"]:
            acc[cur["speaker"]].append(cur["start"] - prev["end"])
    return {k: round(sum(v) / len(v), 2) for k, v in acc.items() if v}


def fillers(turns: list[dict], lang: str) -> dict[str, dict]:
    """Cuenta muletillas por hablante. Es un MÍNIMO: Whisper suele borrar muletillas al transcribir."""
    lang = "en" if (lang or "").startswith("en") else "es"
    always = [_norm(f) for f in FILLERS_ALWAYS[lang]]
    ctx = {_norm(f) for f in FILLERS_CONTEXT[lang]}
    out: dict[str, dict] = defaultdict(lambda: {"count": 0, "by_word": defaultdict(int), "items": []})
    for t in turns:
        ws = t["words"]
        toks = [_norm(w["w"]) for w in ws]
        i = 0
        while i < len(ws):
            hit = None
            for f in always:  # frases de 1-2 palabras
                parts = f.split()
                if toks[i:i + len(parts)] == parts:
                    hit = f
                    break
            if not hit and toks[i] in ctx:
                raw = ws[i]["w"]
                first = i == 0 or ws[i - 1]["w"].rstrip().endswith((".", "?", "!", ","))
                followed = raw.endswith((",", "...", "…")) or (i + 1 < len(ws) and ws[i + 1]["start"] - ws[i]["end"] >= 0.4)
                if first and followed:
                    hit = toks[i]
            if hit:
                o = out[t["speaker"]]
                o["count"] += 1
                o["by_word"][hit] += 1
                o["items"].append({"t": ws[i]["start"], "w": hit})
                i += len(hit.split())
            else:
                i += 1
    return {k: {**v, "by_word": dict(v["by_word"])} for k, v in out.items()}


def words_per_minute(turns: list[dict], talk: dict[str, float]) -> dict[str, float]:
    count: dict[str, int] = defaultdict(int)
    for t in turns:
        count[t["speaker"]] += len(t["words"])
    return {k: round(count[k] / (talk[k] / 60), 1) for k in count if talk.get(k)}


def fairness(per: dict) -> dict:
    """Medidor de equidad para moderadores: reparto del tiempo, interrupciones, monólogo más largo.

    balance = tiempo del que menos habló / tiempo del que más habló (1.0 = parejo).
    """
    times = [v["speaking_time_s"] for v in per.values()]
    balance = round(min(times) / max(times), 3) if times and max(times) > 0 else None
    return {
        "balance": balance,
        "per_speaker": {k: {"share": v["speaking_share"], "interruptions_made": v["interruptions_made"],
                            "interruptions_received": v["interrupted_by_others"],
                            "longest_turn_s": v["longest_turn_s"]} for k, v in per.items()},
    }


def audio_signals(words: list[dict], diar_segments: list[dict], lang: str, duration: float) -> dict:
    smap = speaker_map(diar_segments)
    aw = assign_words(words, diar_segments, smap)
    turns = build_turns(aw)
    talk = speaking_time(diar_segments, smap)
    wpm = words_per_minute(turns, talk)
    ints = interruptions(diar_segments, smap)
    pz = pauses(turns)
    fl = fillers(turns, lang)
    lat = response_latency(turns)
    speakers = sorted(set(smap.values()), key=lambda s: int(s[1:]))
    per = {}
    for s in speakers:
        per[s] = {
            "speaking_time_s": talk.get(s, 0.0),
            "speaking_share": round(talk.get(s, 0.0) / sum(talk.values()), 3) if sum(talk.values()) else 0.0,
            "turns": sum(1 for t in turns if t["speaker"] == s),
            "words": sum(len(t["words"]) for t in turns if t["speaker"] == s),
            "wpm": wpm.get(s, 0.0),
            "interruptions_made": sum(1 for e in ints if e["by"] == s),
            "interrupted_by_others": sum(1 for e in ints if e["of"] == s),
            "pauses": pz.get(s, {"count": 0, "long_count": 0, "total_s": 0.0, "mean_s": 0.0, "items": []}),
            "fillers": fl.get(s, {"count": 0, "by_word": {}, "items": []}),
            "fillers_per_min": round(fl.get(s, {"count": 0})["count"] / (talk[s] / 60), 2) if talk.get(s) else 0.0,
            "response_latency_s": lat.get(s),
            "longest_turn_s": round(max((t["end"] - t["start"] for t in turns if t["speaker"] == s), default=0.0), 2),
        }
    return {
        "kind": "medido",
        "duration_s": round(duration, 2),
        "speakers": per,
        "fairness": fairness(per),
        "interruptions": ints,
        "overlap_total_s": overlap_total(diar_segments),
        "notes": [
            "Filler words: this is a minimum; Whisper tends to drop them when transcribing.",
            "Interruptions: voice overlaps >= 0.3 s detected by diarization; it cannot tell an 'uh-huh' from a real interruption.",
            "Words per minute: over each speaker's own speaking time, not the total duration.",
        ],
    }, turns
