"""Cola y subprocesos del runner: video borrado en cola, cancelar, timeout, worker huérfano."""
import os
import shutil
import signal
import subprocess
import sys
import textwrap
import threading
import time
from pathlib import Path

import pytest

from logos.config import DATA_DIR
from logos.pipeline import runner as rmod
from logos.pipeline.runner import Cancelled, Job, Runner, find_source, friendly_error, new_video, read_json, vdir

BACKEND = Path(__file__).resolve().parents[1]


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # zombi = ya murió (falta que el padre lo recoja)
    st = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(st) and not st.startswith("Z")


def _wait(cond, timeout=10.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if cond():
            return True
        time.sleep(0.05)
    return False


class FakeRunner(Runner):
    """Etapas instantáneas: registra qué videos corrió."""

    def __init__(self, **kw):
        self.ran: list[str] = []
        self.gate = threading.Event()
        self.gate.set()
        super().__init__(**kw)

    def _run(self, job):
        self.gate.wait(10)
        vdir(job.vid)  # valida
        self._set(job.vid, state="procesando")
        self.ran.append(job.vid)
        self._set(job.vid, state="listo")


def test_set_on_deleted_video_does_not_raise():
    r = Runner(start=False)
    vid = new_video("x", {"type": "archivo"})
    shutil.rmtree(vdir(vid))
    r._set(vid, state="error", error="boom")  # antes: FileNotFoundError dentro del except -> moría el hilo
    assert not vdir(vid).exists()


def test_queue_survives_video_deleted_while_queued():
    r = FakeRunner()
    r.gate.clear()  # el primer job se queda esperando: los demás quedan EN COLA
    a, b, c = (new_video(n, {"type": "archivo"}) for n in "abc")
    for v in (a, b, c):
        r.enqueue(Job(v))
    assert _wait(lambda: r.current == a)
    shutil.rmtree(vdir(b))  # borrado "por fuera" (Finder) mientras espera
    r.gate.set()
    assert _wait(lambda: c in r.ran)
    assert r.ran == [a, c]


def test_delete_queued_video_removes_it_from_queue():
    r = FakeRunner()
    r.gate.clear()
    a, b, c = (new_video(n, {"type": "archivo"}) for n in "abc")
    for v in (a, b, c):
        r.enqueue(Job(v))
    assert _wait(lambda: r.current == a)
    with pytest.raises(ValueError):
        r.delete(a)  # en curso: hay que cancelar primero
    r.delete(b)
    assert not vdir(b).exists() and r.queued(b) == 0
    r.gate.set()
    assert _wait(lambda: c in r.ran)
    assert r.ran == [a, c]


def test_loop_survives_error_when_status_cannot_be_written():
    class Boom(Runner):
        def _run(self, job):
            shutil.rmtree(vdir(job.vid))  # el video desaparece en plena corrida
            raise RuntimeError("falló la etapa")

    r = Boom()
    a = new_video("a", {"type": "archivo"})
    r.enqueue(Job(a))
    assert _wait(lambda: r.current is None and r.q.unfinished_tasks <= 1 and not vdir(a).exists())
    # el hilo sigue vivo y atiende el siguiente
    ok = []
    r._run = lambda job: ok.append(job.vid)
    b = new_video("b", {"type": "archivo"})
    r.enqueue(Job(b))
    assert _wait(lambda: ok == [b])
    assert any(t.name == "logos-runner" and t.is_alive() for t in threading.enumerate())


def test_cancel_queued_job():
    r = FakeRunner()
    r.gate.clear()
    a, b = new_video("a", {"type": "archivo"}), new_video("b", {"type": "archivo"})
    r.enqueue(Job(a)), r.enqueue(Job(b))
    assert _wait(lambda: r.current == a)
    assert r.cancel(b) == "en_cola"
    st = read_json(vdir(b) / "status.json")
    assert st["state"] == "error" and st["cancelled"] is True
    r.gate.set()
    assert _wait(lambda: r.current is None and r.q.empty())
    time.sleep(0.2)
    assert r.ran == [a]
    # Reintentar (nuevo enqueue) vuelve a funcionar
    r.enqueue(Job(b))
    assert _wait(lambda: b in r.ran)


def test_cancel_then_retry_while_queued_runs_once():
    r = FakeRunner()
    r.gate.clear()
    a, b = new_video("a", {"type": "archivo"}), new_video("b", {"type": "archivo"})
    r.enqueue(Job(a)), r.enqueue(Job(b))
    assert _wait(lambda: r.current == a)
    r.cancel(b)
    r.enqueue(Job(b))  # Reintentar antes de que el cancelado llegue a su turno
    assert r.queued(b) == 1
    r.gate.set()
    assert _wait(lambda: b in r.ran)
    time.sleep(0.3)
    assert r.ran == [a, b]  # una sola vez, no dos


def test_missing_program_with_guard_is_readable():
    r = Runner(start=False)
    with pytest.raises(RuntimeError, match="was not found"):
        r._exec(["/no/existe/python"], "worker", guard=True)


def test_cancel_running_kills_subprocess_tree(tmp_path):
    r = Runner(start=False)
    job = Job("x")
    pidfile = tmp_path / "nieto.pid"
    res = {}

    def run():
        try:
            r._exec(["sh", "-c", f"sleep 60 & echo $! > {pidfile}; wait"], "prueba", job=job)
        except Cancelled:
            res["cancelled"] = True

    t = threading.Thread(target=run)
    t.start()
    assert _wait(lambda: pidfile.exists() and pidfile.read_text().strip())
    nieto = int(pidfile.read_text())
    r.job = job
    r.current = "x"
    assert r.cancel("x") == "procesando"
    t.join(10)
    assert res.get("cancelled")
    assert _wait(lambda: not _alive(nieto), 8), "el nieto (sleep) quedó vivo"


def test_timeout_kills_tree_and_reports(tmp_path):
    r = Runner(start=False)
    pidfile = tmp_path / "nieto.pid"
    with pytest.raises(RuntimeError, match="time limit"):
        r._exec(["sh", "-c", f"sleep 60 & echo $! > {pidfile}; wait"], "prueba", timeout=1)
    assert _wait(lambda: not _alive(int(pidfile.read_text())), 5)


def test_exec_error_is_readable():
    r = Runner(start=False)
    with pytest.raises(RuntimeError) as e:
        r._exec(["sh", "-c", "echo 'moov atom not found' >&2; exit 1"], "ffmpeg")
    assert "incomplete" in str(e.value) and "moov atom" in str(e.value)
    with pytest.raises(RuntimeError, match="was not found"):
        r._exec(["programa-que-no-existe-logos"], "ffmpeg")


def test_worker_dies_when_api_is_killed(tmp_path):
    """kill -9 al proceso de la API: el worker (y su hijo) deben morir solos, no quedar huérfanos."""
    pidfile = tmp_path / "pids"
    worker = ("import os,subprocess,time,sys\n"
              "from logos.workers._guard import watch_parent\n"
              "watch_parent(poll_s=0.5)\n"
              "c = subprocess.Popen(['sleep','60'])\n"
              f"open({str(pidfile)!r},'w').write(f'{{os.getpid()}} {{c.pid}}')\n"
              "time.sleep(60)\n")
    api = textwrap.dedent(f"""
        import sys
        sys.path.insert(0, {str(BACKEND)!r})
        from logos.pipeline.runner import Runner
        Runner(start=False)._exec([sys.executable, "-c", {worker!r}], "worker", guard=True,
                                  env={{**__import__("os").environ, "PYTHONPATH": {str(BACKEND)!r}}})
    """)
    p = subprocess.Popen([sys.executable, "-c", api])
    try:
        assert _wait(lambda: pidfile.exists() and len(pidfile.read_text().split()) == 2, 20)
        wpid, cpid = map(int, pidfile.read_text().split())
        assert _alive(wpid) and _alive(cpid)
        os.kill(p.pid, signal.SIGKILL)
        p.wait()
        assert _wait(lambda: not _alive(wpid), 6), "el worker quedó huérfano"
        assert _wait(lambda: not _alive(cpid), 6), "el hijo del worker quedó huérfano"
    finally:
        for pid in (p.pid,):
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        if pidfile.exists():
            for pid in map(int, pidfile.read_text().split()):
                try:
                    os.kill(pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass


def test_resume_cleans_tmp_files():
    r = Runner(start=False)
    vid = new_video("x", {"type": "archivo"})
    d = vdir(vid)
    for n in ("transcript.tmp.json", "diarization.tmp.json", "video.tmp.mp4", "nv.tmp.json"):
        (d / n).write_text("{")
    r._clean_tmp(d)
    assert not list(d.glob("*.tmp.*")) and (d / "meta.json").exists()


def test_find_source_ignores_partial_downloads(tmp_path):
    for n in ("source.mp4.part", "source.f137.mp4", "source.f251.webm", "source.mp4.ytdl", "source.temp.mp4"):
        (tmp_path / n).write_text("x")
    assert find_source(tmp_path) is None
    (tmp_path / "source.mp4").write_text("x")
    assert find_source(tmp_path).name == "source.mp4"


def test_friendly_error_ytdlp():
    msg = friendly_error("yt-dlp", "[youtube] x: Downloading\nERROR: [youtube] abc: Private video. Sign in", 1)
    assert msg.startswith("Could not download the video: the video is private")
    assert "ERROR: [youtube] abc: Private video" in msg


def test_speakers_option_and_title_hint():
    assert rmod.speakers_option(None) == 0 and rmod.speakers_option("auto") == 0
    assert rmod.speakers_option(9) == 6 and rmod.speakers_option(-1) == 0 and rmod.speakers_option(3) == 3
    assert rmod.title_hint({"title": "https://youtu.be/abc"}) == ""
    assert rmod.title_hint({"title": "Aron Ra vs. Trent Horn | Debate"}) == "Aron Ra vs. Trent Horn | Debate"


def test_transcribe_prompt_includes_title():
    from logos.workers.transcribe import build_prompt
    assert build_prompt("es", "Aron Ra vs Trent Horn").startswith("Aron Ra vs Trent Horn. Eh, este")
    assert build_prompt(None, "") is None
