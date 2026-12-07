#!/usr/bin/env bash
set -euo pipefail

KOK="$(cd "$(dirname "$0")/.." && pwd)"
cd "$KOK"

if [ -x "$KOK/.venv/bin/python" ]; then
  PY="$KOK/.venv/bin/python"
else
  PY="python3"
fi

exec "$PY" -m uygulama.baslat "$@"
