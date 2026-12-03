#!/usr/bin/env bash
# Rebuild every table and figure from the records of one run tag (any partial state works).
#   bash scripts/summarize.sh free-2026-12-03
# Reads results/raw/<tag>/*.jsonl only; writes results/*.tsv, the AUTO blocks in docs/results.md
# and docs/checks.md, and docs/figures/{reliability,order_swap}{,-dark}.png. No API calls.
set -euo pipefail
cd "$(dirname "$0")/.."
TAG="${1:-${RUN_TAG:?usage: bash scripts/summarize.sh <RUN_TAG>}}"
source scripts/env.sh
PY=.cache/venv/bin/python
$PY analysis/summary.py "results/raw/$TAG"
$PY analysis/plots.py > /dev/null && echo "wrote docs/figures/reliability and order_swap (light, dark)"
