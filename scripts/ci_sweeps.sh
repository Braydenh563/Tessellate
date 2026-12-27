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
# once. Each lane has two servers with their own data dirs: one for the walkers
# (WALKERS: they leave notes, boards and settings behind, which broke later
# sweeps), one for the other layout sweeps. A sweep that times anything (frames,
# animation, heap, scrolling) stays out of both lists and runs after, alone, on a
# server of its own. A new sweep runs alone until it is listed.
WALKERS=" errors fontmatrix deepflows contrast "
SHARED=" errors fontmatrix deepflows contrast gaps spacing keyboard diskspace vibecheck vibefail graphminimap wbgroupguides phonehead phoneswipe phonenotepage phoneshare phonedocs phonereminders wbphone draftreadonly hoveronly wbtopbar820 docdaily docfallback doctabs mindmapcurve tagoffer imagecardfoot maptwokinds mapdoors canvasconventions wbshapetext calheadalign maplayouts maptheme mapviewmenu maplinkcue wbexportimage ctrlwheelzoom graphphone wbtopbar noteobject docks libreadingfoot libreader doccodecopy dockeyboard doctoolbarstate slashicons uitrio spinners touch phonesidebar phonecapture tourdim toursteps profilelook iconfloor noteeditrerender wbpresentcursor "
LANES="${LANES:-3}"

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
  if [ -z "${SLICE:-}" ]; then runs | sed 's/  */ /g; s/ $//'; return; fi
  runs | awk -v k="${SLICE%/*}" -v n="${SLICE#*/}" -v lanes="$LANES" -v shared="$SHARED" '
    { secs[NR] = index(shared, " " $2 " ") ? $1 / lanes : $1; line[NR] = $0 }
    END {
      for (i = 1; i <= NR; i++) order[i] = i
      for (i = 2; i <= NR; i++) for (j = i; j > 1 && secs[order[j]] > secs[order[j-1]]; j--) { t = order[j]; order[j] = order[j-1]; order[j-1] = t }
      for (s = 1; s <= n; s++) load[s] = 0
      for (i = 1; i <= NR; i++) { best = 1; for (s = 2; s <= n; s++) if (load[s] < load[best]) best = s; load[best] += secs[order[i]]; mine[order[i]] = (best == k) }
      for (i = 1; i <= NR; i++) if (mine[i]) print line[i]
    }' | sed 's/  */ /g; s/ $//'
}
if [ "${1:-}" = "--plan" ]; then plan | cut -d' ' -f2-; exit 0; fi
# --runs NAME: the env of each run of one sweep, one line per run (an empty
# line for a sweep with no env, or one not on the list), for gate.sh --sweeps.
if [ "${1:-}" = "--runs" ]; then
  out=$(SLICE="" plan | awk -v name="$2" '$2 == name { $1 = $2 = ""; print substr($0, 3) }')
  printf '%s\n' "$out"; exit 0
fi

PORT="${PORT:-8781}"
DATA_ROOT="$(mktemp -d)"
LOGS="${SWEEP_LOGS:-$ROOT/.sweeps}"
mkdir -p "$LOGS"
: > "$LOGS/failed"

# sweep <server> <number> <name> [VAR=value ...]
sweep() {
  local srv="$1" n="$2" name="$3"; shift 3
  local env="$*" label="$name${*:+ $*}" log="$LOGS/$n-$name.log" start
  start=$(date +%s)
  # The seeded sweeps (libreader, libreadingfoot) write their readings into the
  # served notebook's database, so they are told where it is.
  export DATA="$DATA_ROOT/srv$srv" BASE="http://127.0.0.1:$((PORT + srv))"
  # A server that does not start leaves no dir: nothing runs against, or kills,
  # whatever else holds the port.
  [ -d "$DATA" ] || bash scratchpad/ui-sweeps/serve.sh $((PORT + srv)) "$DATA" || { rm -rf "$DATA"; echo "FAIL  $label  no server"; echo "$label" >> "$LOGS/failed"; return; }
  # shellcheck disable=SC2086  # env is VAR=value words by design
  if env $env \
      timeout 300 node "scratchpad/ui-sweeps/$name.js" < /dev/null > "$log" 2>&1; then
    echo "pass  $label  $(( $(date +%s) - start ))s"
  else
    printf 'FAIL  %s  %ss (log: %s)\n%s\n' "$label" "$(( $(date +%s) - start ))" "$log" "$(tail -20 "$log")"
    echo "$label" >> "$LOGS/failed"
  fi
}

# Which lane each shared run goes to: longest first, to the lane with the fewest
# seconds; a lane then runs its own in the list's order. Lines: lane number name env.
mapfile -t all < <(plan)
shared=() alone=()
for i in "${!all[@]}"; do
  read -r secs name env <<< "${all[$i]}"
  case "$SHARED" in
    *" $name "*) shared+=("$secs $((i + 1)) $name $env") ;;
    *) alone+=("$((i + 1)) $name $env") ;;
  esac
done
load=() queue=()
for ((lane = 0; lane < LANES; lane++)); do load+=(0); queue+=(""); done
while read -r secs n rest; do
  [ -n "$n" ] || continue
  best=0
  for ((lane = 1; lane < LANES; lane++)); do ((load[lane] < load[best])) && best=$lane; done
  load[best]=$((load[best] + secs))
  queue[best]+="$n $rest"$'\n'
done < <(printf '%s\n' "${shared[@]}" | sort -k1,1nr -k2,2n)
# Servers: lane for the walkers, LANES + lane for the rest, 2 * LANES for the lone runs.
for ((lane = 0; lane < LANES; lane++)); do
  (
    while read -r n name env; do
      [ -n "$n" ] || continue
      srv=$((LANES + lane))
      case "$WALKERS" in *" $name "*) srv=$lane ;; esac
      # shellcheck disable=SC2086  # env is words
      sweep "$srv" "$n" "$name" $env
    done < <(printf '%s' "${queue[lane]}" | sort -n)
  ) &
done
wait
for run in "${alone[@]}"; do
  # shellcheck disable=SC2086
  sweep $((2 * LANES)) $run
done

for ((i = 0; i <= 2 * LANES; i++)); do
  [ -d "$DATA_ROOT/srv$i" ] || continue
  pgrep -f "[u]vicorn.*--port $((PORT + i))\b" | xargs -r kill
  cp "$DATA_ROOT/srv$i/server.log" "$LOGS/server-$i.log" 2>/dev/null
done
mapfile -t failed < "$LOGS/failed"
echo "failed: ${failed[*]:-none}"
[ "${#failed[@]}" = 0 ]
