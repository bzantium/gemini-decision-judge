# Source from the repo root: keeps the venv and every cache inside the gitignored .cache/.
#   source scripts/env.sh
export UV_CACHE_DIR="$PWD/.cache/uv"
export UV_PROJECT_ENVIRONMENT="$PWD/.cache/venv"
export PIP_CACHE_DIR="$PWD/.cache/pip"
export HF_HOME="$PWD/.cache/hf"
export MPLCONFIGDIR="$PWD/.cache/mpl"
