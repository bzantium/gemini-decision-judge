#!/usr/bin/env bash
# Run every experiment for one run tag, then rebuild the tables.
#   RUN_TAG=free-2026-12-03 bash scripts/run_all.sh            # foreground
#   RUN_TAG=free-2026-12-03 bash scripts/launch.sh             # background, survives the shell
# Decision 1 and Flash-Lite have separate quotas, so their chains run in parallel; inside a chain
# each experiment is its own process (bench/run.py), which resumes from its JSONL on restart.
# D1: E1, E4_d1, then E5 (E5 waits until 12 h after E1's first-order calls on its 100 pairs, so
# E4 runs in that gap). FL: E2, E8, E4_fl, E3.
set -uo pipefail
cd "$(dirname "$0")/.."
: "${RUN_TAG:?set RUN_TAG, e.g. free-<YYYY-MM-DD>}"
export RUN_TAG
source scripts/env.sh
# The key lives only in the user's zsh profile: read it into this process's environment, never
# print it or write it anywhere (no set -x in this file).
if [ -z "${GEMINI_API_KEY:-}" ]; then
  GEMINI_API_KEY="$(zsh -ic 'printf %s "$GEMINI_API_KEY"' 2>/dev/null </dev/null)"
  export GEMINI_API_KEY
fi
[ -n "${GEMINI_API_KEY:-}" ] || { echo "GEMINI_API_KEY not found"; exit 1; }
OUT="results/raw/$RUN_TAG"
mkdir -p "$OUT/logs"
PY=.cache/venv/bin/python
D1_EXPS="${D1_EXPS:-E1 E4_d1 E5}"
FL_EXPS="${FL_EXPS:-E2 E8 E4_fl E3}"
SMOKE="${SMOKE:+--smoke}"

chain() {  # chain <name> <experiments...>: one process per experiment, stop the chain on STOP
  local name="$1"; shift
  for e in "$@"; do
    [ -f "$OUT/STOP" ] && { echo "$(date -u +%FT%TZ) STOP file present, $name chain ends"; return 2; }
    echo "$(date -u +%FT%TZ) == $e"
    $PY bench/run.py --tag "$RUN_TAG" --exp "$e" $SMOKE
    rc=$?
    if [ $rc -ne 0 ]; then
      echo "$(date -u +%FT%TZ) $e exited $rc"
      [ $rc -eq 2 ] && return 2  # STOP or cap: the rest of the chain would hit it too
    fi
  done
}

chain d1 $D1_EXPS >> "$OUT/logs/d1.log" 2>&1 &
D1_PID=$!
chain fl $FL_EXPS >> "$OUT/logs/fl.log" 2>&1 &
FL_PID=$!
echo "$D1_PID" > "$OUT/logs/d1.pid"
echo "$FL_PID" > "$OUT/logs/fl.pid"
wait $D1_PID; wait $FL_PID
echo "$(date -u +%FT%TZ) both chains ended"
[ -n "$SMOKE" ] || $PY analysis/summary.py "$OUT" || echo "summary.py failed (analysis for the JSONL records is a later step)"
