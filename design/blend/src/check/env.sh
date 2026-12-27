# source this first: SCRATCH is any empty folder of your own, one server per folder
export SCRATCH=${SCRATCH:?set SCRATCH to a scratch folder} SHOTS=$SCRATCH/shots BASE=${BASE:-http://127.0.0.1:8871} B=$(git rev-parse --show-toplevel)/design/blend/src
mkdir -p "$SHOTS"
sh1(){ node $B/shoot.js "$@" 2>&1 | grep -v '^$' | grep -v shots/ | cut -c1-300; }
