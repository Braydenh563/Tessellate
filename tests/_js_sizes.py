"""Function lengths in lines across the app's scripts, for the JS size ratchet (L-whiteboard-78)."""

from __future__ import annotations

from pathlib import Path

from tests._js_functions import function_spans
from tests._js_scope import FOLDED, is_wrapped, js_text

ROOT = Path(__file__).resolve().parents[1]
CAP = 150  # lines; a body longer than this is seeded and may only shrink


def sizes(cap: int = CAP) -> dict[str, int]:
    """`file::name` to the longest such body over CAP; the file's own wrapper closure is not a function."""
    out: dict[str, int] = {}
    js = ROOT / "frontend" / "js"
    # A folded section (L-general-111) is measured as the file it was, so its own wrapper is dropped too
    # and its rows keep their names.
    paths = sorted(js.glob("*.js")) + sorted(js / name for name in FOLDED) + [ROOT / "frontend" / "sw.js"]
    for path in paths:
        text = js_text(path)
        spans = function_spans(text)
        if is_wrapped(text) and spans:
            spans.remove(max(spans, key=lambda s: s[1] - s[0]))
        for start, end, name in spans:
            lines = text.count("\n", start, end) + 1
            key = f"{path.name}::{name}"
            if lines > cap and lines > out.get(key, 0):
                out[key] = lines
    return out
