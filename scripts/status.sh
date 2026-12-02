#!/usr/bin/env bash
# Progress of a run: per-experiment done/total, cap use, last error, processes alive.
#   bash scripts/status.sh free-2026-12-03      (or RUN_TAG=... bash scripts/status.sh)
# To stop a run: touch results/raw/<tag>/STOP (every runner checks it before each request).
cd "$(dirname "$0")/.."
exec .cache/venv/bin/python bench/status.py "${1:-${RUN_TAG:?give a run tag}}"
