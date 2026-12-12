#!/usr/bin/env bash
# ==== VozForge - instalación en Linux / macOS ====
set -euo pipefail
cd "$(dirname "$0")/.."

PY=""
for candidate in python3.12 python3.11 python3; do
  if command -v "$candidate" >/dev/null 2>&1; then PY="$candidate"; break; fi
done
[ -z "$PY" ] && { echo "Instala Python 3.11+"; exit 1; }

echo "[1/3] Creando entorno virtual con $PY ..."
[ -d .venv ] || "$PY" -m venv .venv
echo "[2/3] Instalando dependencias..."
.venv/bin/python -m pip install --upgrade pip >/dev/null
.venv/bin/python -m pip install -r requirements-dev.txt
echo "[3/3] Preparando configuración..."
[ -f .env ] || cp .env.example .env
echo
echo "Listo. Ejecuta ./scripts/run.sh para iniciar VozForge."
