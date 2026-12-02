#!/usr/bin/env bash
# Start scripts/run_all.sh in the background, detached from this shell (setsid + nohup), so it
# survives the session. PIDs: results/raw/$RUN_TAG/logs/{run_all,d1,fl}.pid.
#   RUN_TAG=free-2026-12-03 bash scripts/launch.sh
set -euo pipefail
cd "$(dirname "$0")/.."
: "${RUN_TAG:?set RUN_TAG}"
OUT="results/raw/$RUN_TAG"
mkdir -p "$OUT/logs"
if [ -f "$OUT/logs/run_all.pid" ] && kill -0 "$(cat "$OUT/logs/run_all.pid")" 2>/dev/null; then
  echo "already running: PID $(cat "$OUT/logs/run_all.pid")"; exit 1
fi
RUN_TAG="$RUN_TAG" setsid nohup bash scripts/run_all.sh >> "$OUT/logs/run_all.log" 2>&1 < /dev/null &
echo $! > "$OUT/logs/run_all.pid"
sleep 2
echo "run_all PID $(cat "$OUT/logs/run_all.pid"); d1 $(cat "$OUT/logs/d1.pid" 2>/dev/null); fl $(cat "$OUT/logs/fl.pid" 2>/dev/null)"
