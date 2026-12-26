"""Source text: the frontend's complexity ratchet (L-general-668), the twin of
`test_complexity.py` over Python and of `test_js_function_size.py` over length.

`scripts/complexity_js.py` measures each function's cyclomatic complexity
(nested functions apart, ESLint's definition) with a dependency-free lexer;
`complexity_js_seed.json` lists every function over 25 as measured
2026-12-21. A new function over the bound fails, a seeded one that grew fails,
and a row that fell under the bound or went away fails until it is deleted,
so the seed only shrinks. Raising a number is never the fix: split by job.
"""

from __future__ import annotations

import importlib.util
import json
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("complexity_js", ROOT / "scripts" / "complexity_js.py")
cjs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cjs)

SEED: dict[str, int] = json.loads((Path(__file__).parent / "complexity_js_seed.json").read_text(encoding="utf-8"))


@cache
def _now() -> dict[str, int]:
    """Measured by the first test that asks, not at import: every worker imports this file, and 9 s each went on it."""
    return cjs.over(cjs.measure())


def _base(key: str) -> str:
    return key.rsplit("#", 1)[0]


def _matched() -> tuple[dict[str, str], list[str], list[str]]:
    """Seed rows matched to today's, by key, else by file and name (a `#k` that
    moved when a function of the same name was added above it). Unmatched
    rows on either side are returned."""
    now = _now()
    pairs = {key: key for key in now if key in SEED}
    spare = [key for key in SEED if key not in pairs]
    new = []
    for key in sorted(k for k in now if k not in pairs):
        twin = next((s for s in spare if _base(s) == _base(key) and SEED[s] >= now[key]), None)
        if twin is None:
            new.append(key)
        else:
            pairs[key] = twin
            spare.remove(twin)
    return pairs, new, spare


def test_no_new_function_over_the_bound() -> None:
    now = _now()
    _, new, _ = _matched()
    lines = [f"{k}: complexity {now[k]}" for k in new]
    assert not new, f"over {cjs.MAX_COMPLEXITY} and not seeded; split it by job:\n  " + "\n  ".join(lines)


def test_no_seeded_function_grew() -> None:
    now = _now()
    pairs, _, _ = _matched()
    grew = sorted(f"{k}: {SEED[s]} -> {now[k]}" for k, s in pairs.items() if now[k] > SEED[s])
    assert not grew, "complexity grew; split it by job, never raise the seed:\n  " + "\n  ".join(grew)


def test_the_seed_only_shrinks() -> None:
    now = _now()
    pairs, _, spare = _matched()
    lower = sorted(f"{s}: {SEED[s]} -> {now[k]}" for k, s in pairs.items() if now[k] < SEED[s])
    assert not spare, f"now under {cjs.MAX_COMPLEXITY} or gone; delete the row in complexity_js_seed.json:\n  " + "\n  ".join(spare)
    assert not lower, "lower now; write the new number in complexity_js_seed.json:\n  " + "\n  ".join(lower)


def test_the_lexer_counts_like_eslint() -> None:
    """Nested functions apart, strings, templates, comments and regexes skipped: ESLint 10.1 gives 5, 2, 4, 1."""
    text = (
        "function outer(a, b) {\n"
        "  if (a && b) return `${a ? '{' : '}'}`;  // if ( }\n"
        "  const re = /[}{]/g; const f = (x) => x ?? 1;\n"
        "  return b?.c;\n"
        "}\n"
        "const g = function (y) { for (;;) { if (y || /x/.test(y)) break; } };\n"
        "obj.then(() => { return 1; });\n"
    )
    found = {f["name"]: f["cx"] for f in cjs.functions(text)}
    assert found == {"outer": 5, "f": 2, "g": 4, "<arrow>": 1}
