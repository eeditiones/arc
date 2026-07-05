#!/usr/bin/env bash
# Lokaler Server für die ARC-Viewer (eigene Seite + Universal Viewer).
# Muss über HTTP laufen, damit UV die Collection/Manifeste laden darf.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PORT="${1:-8000}"
PY="$ROOT/.venv/bin/python"
[ -x "$PY" ] || PY=python3
echo "ARC-Viewer:      http://127.0.0.1:$PORT/viewer/index.html"
echo "Universal Viewer: http://127.0.0.1:$PORT/viewer/uv/index.html?manifest=http://127.0.0.1:$PORT/examples/uv-demo/iiif-collection.json"
echo "(Beenden mit Ctrl-C)"
exec "$PY" -m http.server "$PORT" --bind 127.0.0.1 --directory "$ROOT"
