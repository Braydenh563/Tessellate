"""Frontend cyclomatic complexity, ratcheted (L-general-668), the twin of `test_complexity.py`.

`scripts/complexity_js.py` scores every function in the app's scripts (1 plus
its own `if`, `for`, `while`, `case`, `catch`, `&&`, `||`, `??` and ternary
`?`). `complexity_js_seed.json` holds every function over 25 as measured
2026-12-20. A new function over the bound fails, a seeded one that grew fails,
and a row whose function fell to the bound or went away fails until it is
deleted, so the seed only shrinks. `test_js_function_size.py` bounds length;
this bounds branching. Raising a number is never the fix: split by the job.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED = json.loads((Path(__file__).parent / "complexity_js_seed.json").read_text(encoding="utf-8"))

_spec = importlib.util.spec_from_file_location("complexity_js", ROOT / "scripts" / "complexity_js.py")
complexity_js = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(complexity_js)
NOW = complexity_js.functions()
BOUND = complexity_js.BOUND


def test_no_new_function_over_the_bound() -> None:
    new = sorted(f"{k}: {n}" for k, n in NOW.items() if k not in SEED)
    assert not new, f"over {BOUND} and not seeded; split it by the state or the step:\n  " + "\n  ".join(new)


def test_no_seeded_function_grew() -> None:
    grew = sorted(f"{k}: {SEED[k]} to {n}" for k, n in NOW.items() if k in SEED and n > SEED[k])
    assert not grew, "more complex than its seed:\n  " + "\n  ".join(grew)


def test_the_seed_only_shrinks() -> None:
    stale = sorted(f"{k}: seeded {n}, now {NOW.get(k, 'gone or at the bound')}" for k, n in SEED.items() if NOW.get(k, 0) < n)
    assert not stale, "less complex than its seed; lower or delete the row in complexity_js_seed.json:\n  " + "\n  ".join(stale)
