#!/usr/bin/env bash
# Step 06: draw the green-up curve and the monthly maps, and print the headline.
set -euo pipefail
cd "$(dirname "$0")"
VENV="$HOME/.venvs/$(basename "$PWD")"
[ -f "$VENV/bin/activate" ] || { echo "Run 02-ubuntu-install-python-env.sh first."; exit 1; }
source "$VENV/bin/activate"
python src/pipeline.py report
