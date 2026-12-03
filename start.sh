#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"
VENV_DIR="$SCRIPT_DIR/.venv"
PORT="${PORT:-8001}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Fehler: python3 wurde nicht gefunden."
  exit 1
fi

if [ ! -d "$VENV_DIR" ]; then
  echo "Erstelle virtuelle Python-Umgebung (.venv)..."
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"

echo "Prüfe und installiere Abhängigkeiten aus requirements.txt..."
python -m pip install --upgrade pip >/dev/null
python -m pip install -r "$SCRIPT_DIR/requirements.txt"

echo ""
echo "===================================================="
echo "  BelegFlow AI startet auf http://localhost:${PORT}"
echo "===================================================="
echo ""

exec uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
