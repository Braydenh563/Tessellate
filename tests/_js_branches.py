"""Branch counts per function across the app's scripts, for the JS branch ratchet (L-general-522)."""

from __future__ import annotations

import re
from pathlib import Path

from tests._js_functions import blank, function_spans
from tests._js_scope import FOLDED, is_wrapped, js_text

ROOT = Path(__file__).resolve().parents[1]
CAP = 60  # branch points; a body with more is seeded and may only shrink
#: A decision the reader must hold: a keyword branch, a short-circuit, a nullish default, a ternary (not `?.`).
_BRANCH = re.compile(r"\b(?:if|for|while|case|catch)\b|&&|\|\||\?\?|\?(?![.?])")


def branches(cap: int = CAP) -> dict[str, int]:
    """`file::name` to the most branch points in one such body over `cap`; nested functions count in their parent."""
    out: dict[str, int] = {}
    js = ROOT / "frontend" / "js"
    paths = sorted(js.glob("*.js")) + sorted(js / name for name in FOLDED)
    for path in paths:
        text = js_text(path)
        code = blank(text)
        spans = function_spans(text)
        if is_wrapped(text) and spans:
            spans.remove(max(spans, key=lambda s: s[1] - s[0]))
        for start, end, name in spans:
            n = len(_BRANCH.findall(code[start:end]))
            key = f"{path.name}::{name}"
            if n > cap and n > out.get(key, 0):
                out[key] = n
    return out
