"""A JS function-size ratchet, the twin of the Python complexity seed (L-whiteboard-78).

ruff's C901 covers `src` only, so the app's scripts had no limit at all: the
board's `initWhiteboard` reached 4,000+ lines. `js_size_seed.json` holds every
function body over `CAP` lines (tests/_js_sizes.py) as measured 2026-11-22. A
new function over the cap fails, a seeded one that grew fails, and a row whose
function fell under the cap or went away fails until it is deleted, so the
seed only shrinks. Raising a number is never the fix: split the function by job.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

from tests._js_sizes import CAP, sizes

SEED = json.loads((Path(__file__).parent / "js_size_seed.json").read_text(encoding="utf-8"))


@cache
def _now() -> dict[str, int]:
    """Measured by the first test that asks, not at import, which every worker pays."""
    return sizes()


def test_no_new_function_over_the_cap() -> None:
    now = _now()
    new = sorted(f"{k}: {n} lines" for k, n in now.items() if k not in SEED)
    assert not new, f"over {CAP} lines and not seeded; split it by job:\n  " + "\n  ".join(new)


def test_no_seeded_function_grew() -> None:
    now = _now()
    grew = sorted(f"{k}: {now[k]} lines, seeded {n}" for k, n in SEED.items() if now.get(k, 0) > n)
    assert not grew, "longer than its seed; split it rather than raise the row:\n  " + "\n  ".join(
        grew
    )


def test_the_seed_only_shrinks() -> None:
    now = _now()
    stale = sorted(k for k in SEED if k not in now)
    assert not stale, (
        f"now under {CAP} lines or gone; delete the row in js_size_seed.json:\n  "
        + "\n  ".join(stale)
    )


#: The count of `file::name` bodies over 100 lines, measured 2026-12-06 (L-general-168): the 150-line seed alone let 381 long
#: functions grow unseen up to the cap. The number only goes down; lower it in the commit that splits one.
MAX_OVER_100 = 369


def test_functions_over_100_lines_only_go_down() -> None:
    assert len(sizes(100)) <= MAX_OVER_100
