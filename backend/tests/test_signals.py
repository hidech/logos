from logos import signals as sig

# Dos hablantes; B interrumpe a A en t=4.0 (A habla 0-5, B 4.0-8)
DIAR = [
    {"start": 0.0, "end": 5.0, "label": "SPK_A"},
    {"start": 4.0, "end": 8.0, "label": "SPK_B"},
    {"start": 9.0, "end": 12.0, "label": "SPK_A"},
]


def W(w, s, e):
    return {"w": w, "start": s, "end": e}


WORDS = [W("Eh,", 0.1, 0.4), W("la", 0.5, 0.7), W("tesis", 0.8, 1.2), W("es", 2.5, 2.7), W("clara.", 2.8, 3.3),
         W("Pero", 5.2, 5.5), W("o", 5.6, 5.7), W("sea", 5.7, 5.9), W("no.", 6.0, 6.4),
         W("Bueno,", 9.1, 9.4), W("sigo.", 10.0, 10.5)]


def test_speaker_map_order():
    assert sig.speaker_map(DIAR) == {"SPK_A": "S1", "SPK_B": "S2"}


def test_speaking_time_union():
    smap = sig.speaker_map(DIAR)
    assert sig.speaking_time(DIAR, smap) == {"S1": 8.0, "S2": 4.0}
    # segmentos solapados del mismo hablante no cuentan doble
    d = [{"start": 0, "end": 3, "label": "x"}, {"start": 2, "end": 4, "label": "x"}]
    assert sig.speaking_time(d, {"x": "S1"}) == {"S1": 4.0}


def test_interruption_detected():
    ev = sig.interruptions(DIAR, sig.speaker_map(DIAR))
    assert ev == [{"t": 4.0, "by": "S2", "of": "S1", "overlap_s": 1.0}]


def test_no_interruption_when_short_overlap_or_fresh_turn():
    d = [{"start": 0, "end": 5, "label": "a"}, {"start": 4.9, "end": 7, "label": "b"}]  # solape 0.1 s
    assert sig.interruptions(d, {"a": "S1", "b": "S2"}) == []
    d = [{"start": 0, "end": 5, "label": "a"}, {"start": 0.5, "end": 7, "label": "b"}]  # A llevaba 0.5 s
    assert sig.interruptions(d, {"a": "S1", "b": "S2"}) == []


def test_overlap_total():
    assert sig.overlap_total(DIAR) == 1.0


def test_turns_and_pauses():
    smap = sig.speaker_map(DIAR)
    turns = sig.build_turns(sig.assign_words(WORDS, DIAR, smap))
    assert [t["speaker"] for t in turns] == ["S1", "S2", "S1"]
    p = sig.pauses(turns)
    assert p["S1"]["count"] == 1  # 1.2->2.5 (1.3 s) cuenta; 9.4->10.0 (0.6 s) no
    assert p["S1"]["items"][0] == {"t": 1.2, "dur": 1.3}


def test_fillers_context_rules():
    smap = sig.speaker_map(DIAR)
    turns = sig.build_turns(sig.assign_words(WORDS, DIAR, smap))
    f = sig.fillers(turns, "es")
    assert f["S1"]["by_word"] == {"eh": 1, "bueno": 1}   # "Bueno," al inicio = muletilla
    assert f["S2"]["by_word"] == {"o sea": 1}
    # "este" en medio de frase NO es muletilla
    t = [{"speaker": "S1", "words": [W("en", 0, .2), W("este", .3, .5), W("caso", .6, .9)]}]
    assert sig.fillers(t, "es") == {}


def test_wpm_and_fairness():
    sigs, turns = sig.audio_signals(WORDS, DIAR, "es", 12.0)
    s1, s2 = sigs["speakers"]["S1"], sigs["speakers"]["S2"]
    assert s1["words"] == 7 and s1["wpm"] == round(7 / (8 / 60), 1)
    assert s2["interruptions_made"] == 1 and s1["interrupted_by_others"] == 1
    assert sigs["fairness"]["balance"] == 0.5
    assert sigs["fairness"]["per_speaker"]["S2"]["interruptions_made"] == 1
    assert s1["longest_turn_s"] == round(3.3 - 0.1, 2)
    assert sigs["kind"] == "medido"
