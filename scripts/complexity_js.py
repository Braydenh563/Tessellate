"""Cyclomatic complexity of the app's JS functions, for the frontend ratchet (L-general-668).

The Python ratchet (`scripts/complexity.py`) only walks `src/tessellate`, so the
frontend had no bound on how many branches one function may hold. This is its
twin: no dependency, a token walk over the same files and function spans the
size ratchet uses (`tests/_js_functions.py`, which blanks comments, strings and
regex literals first, so a word inside text never counts). A function's score
is 1 plus its own decision points: `if`, `for`, `while`, `case`, `catch`,
`&&`, `||`, `??` and the ternary `?`. A nested function's branches belong to
that function, not to its parent, as in McCabe's per-function count.

    python scripts/complexity_js.py        # every function over BOUND, worst first
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOUND = 25  # a function scoring above this is seeded and may only shrink

_DECISION = re.compile(r"(?<![.\w$])(?:if|for|while|case|catch)(?![\w$])|&&|\|\||\?\?|\?(?![.?])")


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules.setdefault(name, mod)
    spec.loader.exec_module(mod)
    return mod


def _scores(text: str, wrapped: bool, fns) -> dict[str, int]:
    code = fns.blank(text)
    spans = sorted(fns.function_spans(text), key=lambda s: (s[0], -s[1]))
    if wrapped and spans:
        spans.remove(max(spans, key=lambda s: s[1] - s[0]))
    score = [1] * len(spans)
    open_spans: list[int] = []  # indexes of the spans enclosing the scan position
    at = 0
    events = [m.start() for m in _DECISION.finditer(code)]
    for pos in events:
        # Spans are sorted by start; open each one that begins before the token, close the ones that ended.
        while at < len(spans) and spans[at][0] < pos:
            open_spans.append(at)
            at += 1
        while open_spans and spans[open_spans[-1]][1] < pos:
            open_spans.pop()
        if open_spans:
            score[open_spans[-1]] += 1
    out: dict[str, int] = {}
    for (_, _, name), n in zip(spans, score):
        out[name] = max(n, out.get(name, 0))
    return out


def functions(bound: int = BOUND) -> dict[str, int]:
    """`file::name` to the highest score over `bound`; the scripts are the ones the size ratchet reads."""
    tests = ROOT / "tests"
    fns = _load("_js_functions", tests / "_js_functions.py")
    sys.path[:0] = [str(ROOT), str(ROOT / "src")]
    try:
        from tests._js_scope import FOLDED, is_wrapped, js_text
    finally:
        del sys.path[:2]
    js = ROOT / "frontend" / "js"
    paths = sorted(js.glob("*.js")) + sorted(js / name for name in FOLDED) + [ROOT / "frontend" / "sw.js"]
    out: dict[str, int] = {}
    for path in paths:
        text = js_text(path)
        for name, n in _scores(text, is_wrapped(text), fns).items():
            key = f"{path.name}::{name}"
            if n > bound and n > out.get(key, 0):
                out[key] = n
    return out


if __name__ == "__main__":
    for key, n in sorted(functions().items(), key=lambda kv: -kv[1]):
        print(f"{n:4d}  {key}")
