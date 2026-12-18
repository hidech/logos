"""Vigilante del padre: si la API muere (incluso con kill -9), el worker muere con ella.

macOS no tiene prctl(PR_SET_PDEATHSIG). Dos señales, la que llegue primero:
1. Pipe: el padre pasa el extremo de lectura de un pipe (LOGOS_PARENT_FD) y guarda el de escritura.
   Si el padre muere, el kernel cierra su extremo y aquí `read` devuelve EOF.
2. Respaldo: cada 2 s se compara os.getppid() con el padre original (al quedar huérfano pasa a 1).

Al detectarlo mata a todo su grupo de procesos (el runner lo lanza con start_new_session=True,
así que el grupo son el worker y sus hijos, p. ej. ffmpeg) y sale. Así no queda un Whisper o
pyannote huérfano ocupando ~2,6 GB de RAM.
"""
from __future__ import annotations

import os
import signal
import threading
import time

ENV_FD = "LOGOS_PARENT_FD"
ENV_PID = "LOGOS_PARENT_PID"


def _die() -> None:
    try:
        if os.getpgid(0) == os.getpid():  # somos líderes de nuestro grupo: matar también a los hijos
            os.killpg(os.getpid(), signal.SIGKILL)
    except OSError:
        pass
    os._exit(3)


def watch_parent(poll_s: float = 2.0) -> None:
    fd = os.environ.get(ENV_FD)
    if fd and fd.isdigit():
        def _pipe():
            try:
                while os.read(int(fd), 1):
                    pass
            except OSError:
                pass
            _die()

        threading.Thread(target=_pipe, daemon=True, name="logos-parent-pipe").start()

    expected = os.environ.get(ENV_PID)
    parent = int(expected) if expected and expected.isdigit() else os.getppid()

    def _poll():
        while True:
            time.sleep(poll_s)
            if os.getppid() != parent:
                _die()

    threading.Thread(target=_poll, daemon=True, name="logos-parent-poll").start()
