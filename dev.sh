#!/bin/zsh
# Logos: levanta backend (FastAPI) y frontend (Vite) SOLO en 127.0.0.1.
#   ./dev.sh          arranca ambos (Ctrl+C los apaga)
#   ./dev.sh stop     apaga los que arrancó este script (por PID guardado en .run/), con sus
#                     procesos hijos (incluido un Whisper/pyannote a medio correr: el video queda
#                     como "interrumpido" y se retoma con Reintentar)
set -u
cd "${0:A:h}"
API_PORT=${LOGOS_API_PORT:-8781}
WEB_PORT=${LOGOS_WEB_PORT:-5181}
RUN=.run; mkdir -p $RUN

stop() {
  for f in $RUN/api.pid $RUN/web.pid; do
    [[ -f $f ]] || continue
    pid=$(<$f)
    # solo los procesos que arrancamos (y sus hijos directos), por PID; nunca por puerto ni nombre
    pkill -TERM -P $pid 2>/dev/null; kill -TERM $pid 2>/dev/null
    for i in {1..20}; do kill -0 $pid 2>/dev/null || break; sleep 0.25; done   # esperar a que suelte el puerto
    rm -f $f
  done
}
if [[ "${1:-}" == "stop" ]]; then stop; echo "Logos stopped."; exit 0; fi

# ¿Quedó corriendo un Logos anterior (terminal cerrada, crash)? Se reconoce por el PID guardado en .run/.
ours() {  # PID vivo y que de verdad es nuestro uvicorn/vite (un PID viejo pudo reciclarse para otro programa)
  local f=$1 pid
  [[ -f $f ]] || return 1
  pid=$(<$f)
  [[ -n $pid ]] && kill -0 $pid 2>/dev/null \
    && ps -o command= -p $pid | grep -qiE "^[^ ]*python[0-9.]* -m uvicorn logos\.app:app|^[^ ]*node[^ ]* [^ ]*/vite" && echo $pid
}
old=""
for f in $RUN/api.pid $RUN/web.pid; do pid=$(ours $f) && old="$old $pid"; done
if [[ -n $old ]]; then
  echo "Logos is already running (PID$old). Stop it with:  ./dev.sh stop   and run ./dev.sh again" >&2; exit 1
fi
rm -f $RUN/api.pid $RUN/web.pid   # restos de una corrida que ya murió
for p in $API_PORT $WEB_PORT; do
  if lsof -nP -iTCP:$p -sTCP:LISTEN >/dev/null 2>&1; then
    who=$(lsof -nP -tiTCP:$p -sTCP:LISTEN 2>/dev/null | head -1)
    echo "Port $p is in use by another program (PID $who: $(ps -o comm= -p $who 2>/dev/null))." >&2
    echo "Pick other ports:  LOGOS_API_PORT=8791 LOGOS_WEB_PORT=5191 ./dev.sh" >&2; exit 1
  fi
done
[[ -x .venv/bin/python ]] || { echo "The environment is missing. Run this first:  ./setup.sh" >&2; exit 1; }
# Modelos de voz: la app corre sin red (HF_HUB_OFFLINE=1), así que tienen que estar ya descargados.
HUB=${HF_HUB_CACHE:-${HF_HOME:-$HOME/.cache/huggingface}/hub}
if [[ ! -d $HUB/models--pyannote--speaker-diarization-3.1 ]]; then
  echo "Warning: the speaker diarization model (pyannote) is missing. Without it, the speaker separation step will fail." >&2
  echo "  1) Accept the conditions at https://huggingface.co/pyannote/speaker-diarization-3.1" >&2
  echo "     and https://huggingface.co/pyannote/segmentation-3.0  (free, MIT license)" >&2
  echo "  2) .venv/bin/hf auth login      (read token from https://huggingface.co/settings/tokens)" >&2
  echo "  3) .venv/bin/python scripts/fetch_models.py" >&2
fi
[[ -d frontend/node_modules ]] || (cd frontend && bun install)

(cd backend && exec ../.venv/bin/python -m uvicorn logos.app:app --host 127.0.0.1 --port $API_PORT) > $RUN/api.log 2>&1 &
echo $! > $RUN/api.pid
(cd frontend && LOGOS_API_PORT=$API_PORT LOGOS_WEB_PORT=$WEB_PORT exec ./node_modules/.bin/vite) > $RUN/web.log 2>&1 &
echo $! > $RUN/web.pid
trap 'stop; exit 0' INT TERM

for i in {1..40}; do
  curl -sf http://127.0.0.1:$API_PORT/api/health >/dev/null && curl -sf http://127.0.0.1:$WEB_PORT >/dev/null && break
  sleep 0.5
done
echo "Logos is ready:  http://127.0.0.1:$WEB_PORT   (API http://127.0.0.1:$API_PORT/api/docs)"
echo "Logs in $RUN/api.log and $RUN/web.log · ./dev.sh stop to shut down"
[[ "${LOGOS_DETACH:-}" == "1" ]] && exit 0
wait
