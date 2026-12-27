#!/usr/bin/env bash
# The stable ui sweeps, run in CI on every push (L-general-20). deepflows.js
# joins once its 29 of 68 failing flow runs are fixed (same row).
#
#   bash scripts/ci_sweeps.sh            # VENV is the python prefix (CI: $pythonLocation)
#
# "Stable" is scratchpad/ui-sweeps/stable.txt: the gate's sweeps that passed twice
# running on a fresh data dir with nothing else on the box. The rest need a seeded
# notebook, a slow model or an idle machine, and stay on `gate.sh --sweeps`. A sweep
# that turns flaky is taken off the list with its reason, never retried until green.
# A line is `name seconds [VAR=value ...]`; one VAR holding `|` makes one run per
# value, each under its own timeout (errors ran 324s whole, the font matrix 45 minutes).
#   bash scripts/ci_sweeps.sh --plan     # print the runs, start nothing
#   SLICE=2/5 bash scripts/ci_sweeps.sh  # the second of five shares (CI's matrix)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

# One line per run: its seconds, the sweep's name, then its env, a `|` token expanded.
# Sweeps that measure no timing share the box (L-general-7501): LANES of them at
# once, each lane with its own server and data dir. The rest run after, alone,
# on a server of their own: the shared ones leave notes, boards and settings
# behind. A sweep that times anything stays off this.
SHARED=" errors fontmatrix deepflows contrast "
LANES="${LANES:-2}"

runs() {
  while read -r name secs env; do
    case "$name" in ""|\#*) continue ;; esac
    secs="${secs%s}" split="" fixed=()
    for tok in $env; do
      case "$tok" in *"|"*) split="$tok" ;; *) fixed+=("$tok") ;; esac
    done
    if [ -z "$split" ]; then echo "$secs $name ${fixed[*]}"; continue; fi
    var="${split%%=*}"
    IFS='|' read -ra values <<< "${split#*=}"
    for v in "${values[@]}"; do echo "$secs $name ${fixed[*]} $var=$v"; done
  done < scratchpad/ui-sweeps/stable.txt
}
# SLICE=k/n keeps the k-th of n shares (CI runs one job per share): longest
# run first, each to the share with the fewest seconds so far (a shared run
# counts 1/LANES of its own), so the shares come out within one run of each
# other. The runs keep the list's order.
plan() {
  if [ -z "${SLICE:-}" ]; then runs | cut -d' ' -f2- | sed 's/  */ /g; s/ $//'; return; fi
  runs | awk -v k="${SLICE%/*}" -v n="${SLICE#*/}" -v lanes="$LANES" -v shared="$SHARED" '
    { secs[NR] = index(shared, " " $2 " ") ? $1 / lanes : $1; $1 = ""; line[NR] = substr($0, 2) }
    END {
      for (i = 1; i <= NR; i++) order[i] = i
      for (i = 2; i <= NR; i++) for (j = i; j > 1 && secs[order[j]] > secs[order[j-1]]; j--) { t = order[j]; order[j] = order[j-1]; order[j-1] = t }
      for (s = 1; s <= n; s++) load[s] = 0
      for (i = 1; i <= NR; i++) { best = 1; for (s = 2; s <= n; s++) if (load[s] < load[best]) best = s; load[best] += secs[order[i]]; mine[order[i]] = (best == k) }
      for (i = 1; i <= NR; i++) if (mine[i]) print line[i]
    }' | sed 's/  */ /g; s/ $//'
}
if [ "${1:-}" = "--plan" ]; then plan; exit 0; fi
# --runs NAME: the env of each run of one sweep, one line per run (an empty
# line for a sweep with no env, or one not on the list), for gate.sh --sweeps.
if [ "${1:-}" = "--runs" ]; then
  out=$(SLICE="" plan | awk -v name="$2" '$1 == name { $1 = ""; print substr($0, 2) }')
  printf '%s\n' "$out"; exit 0
fi

PORT="${PORT:-8781}"
DATA_ROOT="$(mktemp -d)"
LOGS="${SWEEP_LOGS:-$ROOT/.sweeps}"
mkdir -p "$LOGS"
: > "$LOGS/failed"

# A server per lane: lane i on PORT+i with its own data dir; lane LANES is the lone runs'.
for ((i = 0; i <= LANES; i++)); do
  bash scratchpad/ui-sweeps/serve.sh $((PORT + i)) "$DATA_ROOT/lane$i" || exit 1
done

# sweep <lane> <number> <name> [VAR=value ...]
sweep() {
  local lane="$1" n="$2" name="$3"; shift 3
  local env="$*" label="$name${*:+ $*}" log="$LOGS/$n-$name.log" start
  start=$(date +%s)
  # The seeded sweeps (libreader, libreadingfoot) write their readings into the
  # served notebook's database, so they are told where it is.
  export DATA="$DATA_ROOT/lane$lane" BASE="http://127.0.0.1:$((PORT + lane))"
  # shellcheck disable=SC2086  # env is VAR=value words by design
  if env $env \
      timeout 300 node "scratchpad/ui-sweeps/$name.js" < /dev/null > "$log" 2>&1; then
    echo "pass  $label  $(( $(date +%s) - start ))s"
  else
    printf 'FAIL  %s  %ss (log: %s)\n%s\n' "$label" "$(( $(date +%s) - start ))" "$log" "$(tail -20 "$log")"
    echo "$label" >> "$LOGS/failed"
  fi
}

mapfile -t all < <(plan)
shared=() alone=()
for i in "${!all[@]}"; do
  case "$SHARED" in
    *" ${all[$i]%% *} "*) shared+=("$((i + 1)) ${all[$i]}") ;;
    *) alone+=("$((i + 1)) ${all[$i]}") ;;
  esac
done
# Each lane takes every LANES-th shared run.
for ((lane = 0; lane < LANES; lane++)); do
  (
    for ((j = lane; j < ${#shared[@]}; j += LANES)); do
      # shellcheck disable=SC2086  # number, name and env are words
      sweep "$lane" ${shared[$j]}
    done
  ) &
done
wait
for run in "${alone[@]}"; do
  # shellcheck disable=SC2086
  sweep "$LANES" $run
done

for ((i = 0; i <= LANES; i++)); do
  pgrep -f "[u]vicorn.*--port $((PORT + i))\b" | xargs -r kill
  cp "$DATA_ROOT/lane$i/server.log" "$LOGS/server-$i.log" 2>/dev/null
done
mapfile -t failed < "$LOGS/failed"
echo "failed: ${failed[*]:-none}"
[ "${#failed[@]}" = 0 ]
