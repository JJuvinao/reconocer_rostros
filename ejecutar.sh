#!/bin/sh
set -eu

PROJECT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PYTHON="$PROJECT_DIR/.venv/bin/python"

if [ ! -x "$PYTHON" ]; then
    printf 'No encuentro el entorno virtual: %s\n' "$PYTHON" >&2
    exit 1
fi

if [ -n "${FLATPAK_ID:-}" ] && command -v flatpak-spawn >/dev/null 2>&1; then
    exec flatpak-spawn --host "$PYTHON" "$PROJECT_DIR/interfaz.py"
fi

exec "$PYTHON" "$PROJECT_DIR/interfaz.py"
