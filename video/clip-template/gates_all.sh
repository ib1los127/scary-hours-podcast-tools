#!/bin/bash
# Run no-op render metadata + gates for c1..c5 at v4. Usage: bash gates_all.sh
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
for c in c1 c2 c3 c4 c5; do
  python render.py "$c" v4 noop > "$CLIP_WORK/$c.noop.log" 2>&1
  python gates.py "$c" v4 > "$CLIP_WORK/$c.gates.v4.log" 2>&1
  echo "$c gates $?" >> "$CLIP_WORK/gates_all.log"
done
