#!/usr/bin/env bash
# Contact sheets of every background and screensaver, now over proposed, both themes (L-ui-modernisation-8500).
#   bash scratchpad/ui-sweeps/bgsheets.sh OUT [BASE_COMMIT] [ONLY] [SIZES]
# Serves BASE_COMMIT (default origin/main) on 9012 and this tree on 9011, writes OUT/sheets/*.jpg. OUT is outside the repo.
set -euo pipefail
out=${1:?an empty folder outside the repo}; base=${2:-origin/main}; only=${3:-}; sizes=${4:-1366x768 390x844}
here=$(git rev-parse --show-toplevel)
python="$(cd "$(git rev-parse --git-common-dir)/.." && pwd)/.venv/bin/python" # a worktree has none of its own
mkdir -p "$out"; out=$(cd "$out" && pwd)
case "$out/" in "$here"/*) echo "OUT is inside the repo" >&2; exit 1;; esac
git -C "$here" worktree add -q --detach "$out/base" "$base"
pids=()
trap 'kill "${pids[@]}" 2>/dev/null || true; git -C "$here" worktree remove --force "$out/base"' EXIT
serve() {
  mkdir -p "$out/data-$2"
  (cd "$1" && exec env PYTHONPATH=src TESSELLATE_NO_AUTO_INSTALL=1 TESSELLATE_DATA_DIR="$out/data-$2" "$python" -m uvicorn tessellate.api.app:create_app --factory --port "$2") >"$out/serve-$2.log" 2>&1 &
  pids+=($!)
}
serve "$out/base" 9012; serve "$here" 9011
for port in 9011 9012; do for _ in $(seq 90); do curl -sf -o /dev/null "http://127.0.0.1:$port/" && continue 2; sleep 1; done; tail -n 5 "$out/serve-$port.log" >&2; exit 1; done
export NODE_PATH=${NODE_PATH:-/opt/node22/lib/node_modules} ONLY=$only SCALE=${SCALE:-2}
for theme in light dark; do for size in $sizes; do for kind in bg saver; do
  shots=()
  for side in now:9012 proposed:9011; do
    THEME=$theme SIZE=$size KIND=$kind BASE=http://127.0.0.1:${side#*:} OUT="$out/${side%:*}" SCRATCH="$out" node "$here/scratchpad/ui-sweeps/bgsheet.js" & shots+=($!)
  done; wait "${shots[@]}"
done; done; done
"$python" "$here/scratchpad/ui-sweeps/bgsheet.py" "$out/sheets" "$out/now" "$out/proposed"
