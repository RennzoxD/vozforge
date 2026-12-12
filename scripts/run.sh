#!/usr/bin/env bash
# ==== VozForge - iniciar servidor en Linux / macOS ====
set -euo pipefail
cd "$(dirname "$0")/.."
[ -d .venv ] || { echo "Primero ejecuta ./scripts/setup.sh"; exit 1; }
exec .venv/bin/python -m app
