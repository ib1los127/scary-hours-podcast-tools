#!/bin/bash
# Render one or more clips. Usage: bash run_all.sh <version> <clip-id> [clip-id...]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
if [ -z "${VIRTUAL_ENV:-}" ]; then
  if [ -f "$ROOT/../../.venv/bin/activate" ]; then
    # shellcheck source=/dev/null
    source "$ROOT/../../.venv/bin/activate"
  fi
fi
export CLIP_WORK="${CLIP_WORK:-$ROOT/work}"
mkdir -p "$CLIP_WORK"
cd "$ROOT"
V=$1; shift
for c in "$@"; do
  python render.py "$c" "$V" video > "$CLIP_WORK/$c.video.$V.log" 2>&1 && python render.py "$c" "$V" audio > "$CLIP_WORK/$c.audio.$V.log" 2>&1 && python render.py "$c" "$V" mux > "$CLIP_WORK/$c.mux.$V.log" 2>&1
  echo "$c done $?" >> "$CLIP_WORK/run_all.$V.log"
done
