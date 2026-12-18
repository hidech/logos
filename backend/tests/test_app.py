"""API: data/ con basura (.DS_Store, JSON roto) no debe tumbar nada; cancelar; borrar en cola."""
import json
import shutil

import pytest
from fastapi.testclient import TestClient

from logos import app as app_mod
from logos.config import DATA_DIR
from logos.pipeline import runner as rmod
from logos.pipeline.runner import new_video, read_json, vdir


@pytest.fixture
def client(monkeypatch):
    r = rmod.Runner(start=False)  # sin hilo: los jobs quedan en cola
    monkeypatch.setattr(rmod, "RUNNER", r)
    return TestClient(app_mod.app), r


def test_ds_store_and_corrupt_json_dont_break_api(client):
    c, _ = client
    (DATA_DIR / ".DS_Store").write_bytes(b"\x00\x00\x00\x01Bud1")
    (DATA_DIR / "notas.txt").write_text("hola")
    good = new_video("bueno", {"type": "archivo"})
    bad = new_video("roto", {"type": "archivo"})
    (vdir(bad) / "status.json").write_text("{no es json")
    worse = new_video("peor", {"type": "archivo"})
    (vdir(worse) / "meta.json").write_text('["lista", "no dict"]')
    (vdir(worse) / "analysis").mkdir()
    (vdir(worse) / "analysis" / "latest.json").write_text('{"otro": 1}')
    app_mod._mark_interrupted()
    res = c.get("/api/videos")
    assert res.status_code == 200
    ids = {v["id"] for v in res.json()}
    assert good in ids and bad in ids and worse not in ids
    assert read_json(vdir(good) / "status.json")["state"] == "error"  # en_cola al arrancar = interrumpido


def test_mark_interrupted_cleans_tmp():
    vid = new_video("x", {"type": "archivo"})
    st = read_json(vdir(vid) / "status.json")
    st["state"] = "procesando"
    st["stages"]["transcript"] = {"state": "en_curso"}
    (vdir(vid) / "status.json").write_text(json.dumps(st))
    (vdir(vid) / "transcript.tmp.json").write_text("{")
    app_mod._mark_interrupted()
    st = read_json(vdir(vid) / "status.json")
    assert st["state"] == "error" and st["stages"]["transcript"]["error"] == "interrupted"
    assert not (vdir(vid) / "transcript.tmp.json").exists()


def test_cancel_and_delete_queued(client):
    c, r = client
    a, b = new_video("a", {"type": "archivo"}), new_video("b", {"type": "archivo"})
    r.enqueue(rmod.Job(a)), r.enqueue(rmod.Job(b))
    assert c.post(f"/api/videos/{a}/cancel").json() == {"ok": True, "was": "en_cola"}
    assert read_json(vdir(a) / "status.json")["cancelled"] is True
    assert c.post(f"/api/videos/{a}/cancel").json()["was"] is None
    assert c.delete(f"/api/videos/{b}").json() == {"ok": True}
    assert not vdir(b).exists() and r.queued(b) == 0
    r.current = a
    assert c.delete(f"/api/videos/{a}").status_code == 409


def test_url_num_speakers_is_clamped(client, monkeypatch):
    c, r = client
    vid = c.post("/api/videos/url", json={"url": "https://example.com/v", "num_speakers": 40}).json()["id"]
    assert read_json(vdir(vid) / "meta.json")["options"]["num_speakers"] == 6


def test_legacy_spanish_worldviews_are_served_in_english(client):
    c, _ = client
    vid = new_video("wv", {"type": "archivo"})
    meta = read_json(vdir(vid) / "meta.json")
    meta["speakers"] = {"S1": {"label": "Hablante 1", "worldview": "cristianismo", "worldview_suggested": "ateísmo"},
                        "S2": {"label": "Hablante 2", "worldview": "Budismo"}}
    (vdir(vid) / "meta.json").write_text(json.dumps(meta))
    item = next(v for v in c.get("/api/videos").json() if v["id"] == vid)
    assert item["worldviews"] == ["Budismo", "christianity"]
    assert item["speakers"]["S1"]["worldview_suggested"] == "atheism"
    rep = c.get(f"/api/videos/{vid}/report").json()
    assert rep["meta"]["speakers"]["S1"]["worldview"] == "christianity"
    assert c.patch(f"/api/videos/{vid}/speakers/S2", json={"worldview": "judaísmo"}).json()["S2"]["worldview"] == "judaism"
    assert c.get("/api/stages").json()[0] == {"id": "ingest", "label": "Import video"}
    est = c.get("/api/estimate", params={"provider": "ollama", "duration_s": 60}).json()
    assert est["note"] == "approximate, verify it" and "input_price" in est["formula"]
