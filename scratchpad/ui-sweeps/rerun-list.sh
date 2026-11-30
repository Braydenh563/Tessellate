#!/usr/bin/env bash
# Rerun a list of sweeps on a fresh data dir, the way row L-world-class-401 was measured.
#
#   bash scratchpad/ui-sweeps/rerun-list.sh PORT LIST OUT [SCRATCH]
#
# LIST holds one sweep name per line (no .js). A fresh notebook is served on PORT with the fake
# model (scratchpad/fake_ollama_server.py on PORT+1000), seeded by seed-notebook.sh and
# deepflows-seed.js, and SWEEP_EAGER=1 loads every lazy module first. Each sweep gets CAP seconds
# (150 by default; a sweep that runs long by design, four 50 s cases, needs CAP=600 for a verdict);
# OUT gets one `name<TAB>exit<TAB>seconds` line per sweep (exit 124 is the cap, 1 is a FAIL line),
# its output goes to SCRATCH/logs/name.log, and a last line says `done`. Two lists on two ports
# run side by side on four cores. Needs .venv and Chromium in /opt/pw-browsers.
set -u
PORT="${1:?port}"; LIST="${2:?list file}"; OUT="${3:?result file}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SCRATCH="${4:-$(mktemp -d)}"
cd "$ROOT"
DATA="$SCRATCH/data-$PORT"; rm -rf "$DATA"; mkdir -p "$SCRATCH/logs"
setsid "$ROOT/.venv/bin/python" scratchpad/fake_ollama_server.py $((PORT + 1000)) > "$SCRATCH/fake-$PORT.log" 2>&1 < /dev/null &
OLLAMA_URL="http://127.0.0.1:$((PORT + 1000))" bash scratchpad/ui-sweeps/serve.sh "$PORT" "$DATA" > /dev/null || exit 1
export BASE="http://127.0.0.1:$PORT" PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-/opt/pw-browsers}" SCRATCH DATA SWEEP_EAGER=1
bash scratchpad/ui-sweeps/seed-notebook.sh "$PORT" > /dev/null 2>&1
node scratchpad/ui-sweeps/deepflows-seed.js > /dev/null 2>&1
: > "$OUT"
while read -r name; do
  [ -f "scratchpad/ui-sweeps/$name.js" ] || { printf '%s\tmissing\t0\n' "$name" >> "$OUT"; continue; }
  start=$(date +%s)
  timeout "${CAP:-150}" node "scratchpad/ui-sweeps/$name.js" < /dev/null > "$SCRATCH/logs/$name.log" 2>&1; rc=$?
  printf '%s\t%s\t%s\n' "$name" "$rc" "$(( $(date +%s) - start ))" >> "$OUT"
done < "$LIST"
echo done >> "$OUT"
