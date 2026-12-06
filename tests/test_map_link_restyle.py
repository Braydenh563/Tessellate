"""Source text: Blink's invalidation sets are not readable from a page, so the selectors are read.

A map cross-link's paths are not restyled by a hover or focus anywhere else (L-mindmap-31).

The cross-link rule carried the boot sheets' cascade guard,
`:where(:not(:is(.doc-list-item, .bookmark-row):is(:hover, :focus-within) ...))`,
which can never match a link's path but gives every `:hover` and `:focus-within`
change on any ancestor an invalidation set naming `.sketch-path`. The pick-up of
a branch drag changes both, so all 300 links of a 200-topic map were restyled in
its task (CDP invalidation tracking: 600 `.sketch-path` recalcs; the drag's
worst task 31 to 59ms CPU at 4x, the E2E budget's 2x line).
"""

import re
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / "frontend" / "css"


def _top_level(selector):
    """The selector list's members, split on commas outside any parentheses."""
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(selector):
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            parts.append(selector[start:i])
            start = i + 1
    return parts + [selector[start:]]


def _rules_naming(token):
    out = []
    for sheet in sorted(CSS.glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.S)
        for selector in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{", text):
            for part in _top_level(selector):
                if token in part:
                    out.append((sheet.name, " ".join(part.split())))
    return out


def test_crosslink_path_rules_read_no_state_outside_the_link():
    rules = [r for r in _rules_naming(".sketch-path") if "wb-map-crosslink" in r[1]]
    assert rules, "the cross-link path rule is still in the sheets"
    for sheet, selector in rules:
        assert not re.search(r":(hover|focus-within|focus-visible)", selector), (sheet, selector)


def test_no_has_sits_before_a_link_path():
    """A `:has()` before `.sketch-path` puts the path in the `:has` invalidation set,
    so any `:has` re-check on the canvas (the drag's delete target showing) restyled
    every link: `.sketch-group:is(:focus-visible, :has(:focus-visible)) .sketch-path`."""
    for sheet, selector in _rules_naming(".sketch-path"):
        head = selector[: selector.rindex(".sketch-path")]
        assert ":has(" not in head, (sheet, selector)
