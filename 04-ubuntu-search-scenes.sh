#!/usr/bin/env bash
# Step 04: find Sentinel-2 scenes over the district for the season (Planetary Computer).
set -euo pipefail
cd "$(dirname "$0")"
VENV="$HOME/.venvs/$(basename "$PWD")"
[ -f "$VENV/bin/activate" ] || { echo "Run 02-ubuntu-install-python-env.sh first."; exit 1; }
source "$VENV/bin/activate"
python src/pipeline.py search
