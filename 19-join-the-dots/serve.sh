#!/bin/bash
# Video 18: run the assistant as a service on one computer (nothing to install).
#   bash serve.sh start     makes orders.db and the index only if they are missing, starts the app in the background,
#                           starts it again if it stops on its own (a crash), and waits until /health says it is ready
#   bash serve.sh restart   stop, then start: the index (vectordb/), orders.db and traces/ stay on disk, nothing is rebuilt
#   bash serve.sh stop      stops it (and does not start it again)
#   bash serve.sh status    what /health says
# Settings: the same environment variables as app.py (PORT, LLM_*, ...). The key comes from the environment or from
# KEY_FILE (a file only you can read, like .env with LLM_API_KEY=...), never from this script. HOST stays 127.0.0.1:
# only this computer can reach the app.
set -u
cd "$(dirname "$0")"
PY=${PY:-.venv/bin/python}; PORT=${PORT:-8200}; DATA=${TRACE_DIR:-traces}; KEY_FILE=${KEY_FILE:-.env}
RUN="$DATA/run"; mkdir -p "$RUN"
export PORT TRACE_DIR="$DATA"

health() { curl -fsS --max-time 2 "http://127.0.0.1:$PORT/health"; }
running() { [ -f "$RUN/keeper.pid" ] && kill -0 "$(cat "$RUN/keeper.pid")" 2>/dev/null; }

start() {
  if running; then echo "already running (keeper $(cat "$RUN/keeper.pid"))"; return 0; fi
  [ -f orders.db ] || "$PY" orders.py
  if [ ! -d vectordb ]; then echo "no index yet: building it"; "$PY" ingest.py > "$DATA/ingest.txt" && "$PY" index.py || return 1; fi
  rm -f "$RUN/stopping"
  # the keeper: starts app.py, and when it stops without "serve.sh stop", starts it again after 2 s
  nohup bash -c '
    set -a; [ -f "$0" ] && . "$0"; set +a
    while true; do
      "$1" -u app.py >> "$2/app.log" 2>&1 &
      echo $! > "$3/app.pid"; wait $!; code=$?
      [ -f "$3/stopping" ] && break
      echo "$(date "+%F %T") app stopped (exit $code): starting it again in 2 s" >> "$2/app.log"; sleep 2
    done' "$KEY_FILE" "$PY" "$DATA" "$RUN" > /dev/null 2>&1 &
  echo $! > "$RUN/keeper.pid"
  for _ in $(seq 1 600); do
    if health > /dev/null 2>&1; then echo "ready after ${SECONDS} s: $(health)"; return 0; fi
    running || { echo "it stopped: see $DATA/app.log"; return 1; }
    sleep 0.5
  done
  echo "not ready after 300 s: see $DATA/app.log"; return 1
}

stop() {
  running || { echo "not running"; return 0; }
  touch "$RUN/stopping"
  [ -f "$RUN/app.pid" ] && kill "$(cat "$RUN/app.pid")" 2>/dev/null
  for _ in $(seq 1 40); do running || break; sleep 0.25; done
  running && kill "$(cat "$RUN/keeper.pid")" 2>/dev/null
  rm -f "$RUN/keeper.pid" "$RUN/app.pid"; echo "stopped"
}

case "${1:-}" in
  start) start ;;
  stop) stop ;;
  restart) stop; start ;;
  status) health || { echo "not ready"; exit 1; } ;;
  *) echo "usage: bash serve.sh start|stop|restart|status"; exit 2 ;;
esac
