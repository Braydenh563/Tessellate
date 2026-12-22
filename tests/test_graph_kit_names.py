"""Source text: the graph's files are closures that share one object, so a missing name throws only when its line runs.

The right-click and long-press menu on a node called `GC.gcHoverCardDismiss`, which graph-canvas-card.js never put on
the kit: "GC.gcHoverCardDismiss is not a function", and no menu (the graphphone sweep, 2026-12-22).
"""

import re

from tessellate.api.asset_strip import strip_js_comments
from tests._app_js import JS_DIR

KIT = "GraphCanvasKit"


def _block(text: str, at: int) -> str:
    depth, end = 1, at
    while depth and end < len(text):
        depth += {"{": 1, "}": -1}.get(text[end], 0)
        end += 1
    return text[at : end - 1]


def test_every_name_read_from_the_graph_kit_was_put_on_it():
    files = {p.name: strip_js_comments(p.read_text(encoding="utf-8")) for p in sorted(JS_DIR.glob("*.js"))}
    files = {name: text for name, text in files.items() if KIT in text}
    put: set[str] = set()
    read: dict[str, set[str]] = {}
    for name, text in files.items():
        for alias in {KIT, *re.findall(rf"\b(?:const|let|var) (\w+) = (?:window\.)?{KIT}\b(?!\.)", text)}:
            for m in re.finditer(rf"(?:Object\.assign\((?:window\.)?{alias}\b[^,]*, |\b{alias} = )\{{", text):
                put |= set(re.findall(r"\w+", _block(text, m.end())))
            put |= set(re.findall(rf"\b{alias}\.(\w+) (?:\?\?)?=(?!=)", text))
            for used in re.findall(rf"\b{alias}\??\.(\w+)", text):
                read.setdefault(used, set()).add(name)
    assert len(files) > 5 and len(put) > 100, "the kit's files or its names were not found"
    missing = {used: sorted(where) for used, where in read.items() if used not in put}
    assert not missing, f"read from the graph's kit and never put on it: {missing}"
