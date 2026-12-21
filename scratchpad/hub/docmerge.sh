#!/bin/bash
# Resolve the doc conflicts of a worker merge: CHANGELOG/HISTORY both, LEDGER by row, CODEMAP regenerated.
set -e
for f in $(git diff --name-only --diff-filter=U); do
  case "$f" in
    CHANGELOG.md|docs/roadmap/HISTORY.md) python3 scratchpad/hub/resolve.py "$f" both;;
    docs/roadmap/LEDGER.md) python3 scratchpad/hub/ledger_merge.py;;
    docs/CODEMAP.md) git checkout -q --theirs docs/CODEMAP.md;;
    *) echo "CODE CONFLICT: $f";;
  esac
done
.venv/bin/python scripts/ledger.py counts | tail -1
.venv/bin/python scripts/codemap.py >/dev/null
git add CHANGELOG.md docs/roadmap/HISTORY.md docs/roadmap/LEDGER.md docs/CODEMAP.md
grep -oE "\*\*L-[a-z-]+-[0-9]+\*\*" docs/roadmap/LEDGER.md | sort | uniq -d
