"""Source text: the fault is where a CSS rule sits (inside or outside an at-rule), which only a browser renders, so this pins the rule's place.

The editor's Edit | Read switch and its chevron are one inline group at every width (the
owner, 2026-12-01: in a 930px pane the chevron sat on a second line under Edit). The base
`.doc-view-cluster` rule had been carried into `@media (max-width: 819.98px)` with balanced
braces, so above 820 the group was a block and the dock 64px tall (44 with the fix, measured
with getBoundingClientRect at 768, 960, 1280 and 1440)."""
import re
from pathlib import Path

LAZY = (Path(__file__).resolve().parent.parent / "frontend/css/library-lazy.css").read_text()


def _top_level_rules(css: str, selector: str) -> list[str]:
    """Bodies of `selector { ... }` that sit outside every at-rule (depth 0)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    found, depth, i = [], 0, 0
    head_start = 0
    while i < len(css):
        ch = css[i]
        if ch == "{":
            head = css[head_start:i].strip()
            if depth == 0 and head == selector:
                end = css.index("}", i)
                found.append(css[i + 1:end])
            depth += 1
            head_start = i + 1
        elif ch == "}":
            depth -= 1
            head_start = i + 1
        elif ch == ";" and depth >= 0:
            head_start = i + 1
        i += 1
    return found


def test_the_view_cluster_is_an_inline_group_at_every_width():
    bodies = _top_level_rules(LAZY, ".doc-view-cluster")
    assert any("display: inline-flex" in b for b in bodies), "the base rule must sit outside any @media"


def test_the_how_to_edit_menu_keeps_its_width_at_every_width():
    bodies = _top_level_rules(LAZY, ".doc-view-menu > .doc-dock-menu-list")
    assert any("min-width: 10rem" in b for b in bodies)
