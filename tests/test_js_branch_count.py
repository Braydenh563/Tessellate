"""Source text: branch points are counted in the script text, there is no behaviour to run.

A JS branch-count ratchet, the twin of test_js_function_size (L-general-522).

Line count misses the cost that matters in a hot path: a 1,000-line function
of straight assignments is cheap to read, a 150-line one with 90 `if`, `&&`,
`||` and `?:` is not, and `entryItem` (entry-card.js, run for every card of the
notes list) holds 231 of them. `js_branch_seed.json` lists every function body
with more than `CAP` branch points (tests/_js_branches.py) as measured
2026-12-12. A new function over the cap fails, a seeded one that grew fails,
and a row that fell under the cap or went away fails until it is deleted, so
the seed only shrinks. Raising a number is never the fix: split by job. Source
text only; no clock is read.
"""

from __future__ import annotations

import json
from pathlib import Path

from tests._js_branches import CAP, branches

SEED = json.loads((Path(__file__).parent / "js_branch_seed.json").read_text(encoding="utf-8"))
NOW = branches()


def test_no_new_function_over_the_branch_cap() -> None:
    new = sorted(f"{k}: {n} branches" for k, n in NOW.items() if k not in SEED)
    assert not new, f"over {CAP} branch points and not seeded; split it by job:\n  " + "\n  ".join(new)


def test_no_seeded_function_gained_branches() -> None:
    grew = sorted(f"{k}: {NOW[k]}, seeded {n}" for k, n in SEED.items() if NOW.get(k, 0) > n)
    assert not grew, "more branches than its seed; split it rather than raise the row:\n  " + "\n  ".join(grew)


def test_the_branch_seed_only_shrinks() -> None:
    stale = sorted(k for k in SEED if k not in NOW)
    assert not stale, f"now under {CAP} branches or gone; delete the row in js_branch_seed.json:\n  " + "\n  ".join(stale)
