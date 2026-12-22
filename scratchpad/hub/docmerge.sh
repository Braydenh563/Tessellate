#!/bin/bash
# What git leaves after a worker merge. CHANGELOG, HISTORY and LEDGER merge themselves (.gitattributes); a branch cut
# before 2026-12-22 still carries the code map, which is dropped here.
git rm -q --cached --ignore-unmatch docs/CODEMAP.md
git config merge.ledger.driver > /dev/null || echo "run scripts/orient.sh once: the LEDGER merge driver is not registered"
git diff --name-only --diff-filter=U | sed 's/^/CONFLICT: /'
