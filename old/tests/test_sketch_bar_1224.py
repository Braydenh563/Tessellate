"""Source text: overlap is a browser's answer; what is held here is the cause of it.

Quick sketch's top bar (the owner, 2026-12-24: "there's some clash at the top control dock of the quick sketch", "lots of
clashes"): "Yours" drew over the purple and pink swatches and Undo over the third fill style. The groups stand under
`.sp-style`, which is `display: contents`, so `.sp-bar > .sp-group { flex: none }` never matched them and they shrank under
their own contents. And the tools' column, scrolling down, grew a sideways bar ("make this control dock two columned or
scrollable"). Measured in Chromium at widths 340 to 2000, 100% and 200% text: no overlap, one line.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend/css/sketch-pad.css").read_text(encoding="utf-8")
PAD = (ROOT / "frontend/js/sketch-pad.js").read_text(encoding="utf-8")
COLOUR = (ROOT / "frontend/js/sketch-colour.js").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    return re.search(rf"(?m)^{re.escape(selector)} \{{([^}}]*)\}}", CSS).group(1)


def test_the_groups_under_the_contents_box_are_named_not_reached_by_the_bar() -> None:
    for group in ("group", "size"):
        assert re.search(rf"(?m)^\.sp-root:not\(\.sp-fold\) \.sp-style > \.sp-{group}(?:,[^{{}}]*)? \{{\s*flex: none;", CSS), group


def test_only_the_colours_give_way_and_they_scroll() -> None:
    assert "flex: 0 1 auto;" in _rule(".sp-root:not(.sp-fold) .sp-colours")
    assert "overflow: auto hidden;" in _rule(".sp-root:not(.sp-fold) .sp-colour-row")
    assert 'class: "sp-colour-row edge-fade scroll-row"' in COLOUR and "S.host.scrollRow?.(S.el.colourRow)" in PAD


def test_no_empty_places_are_drawn_and_add_is_a_named_round_plus() -> None:
    assert "sp-place-empty" not in COLOUR and "sp-place-empty" not in CSS
    assert "S.yours.filter(Boolean).map(" in COLOUR
    assert '"aria-label": "Add a colour of your own"' in COLOUR and "border-radius: var(--radius-pill);" in _rule(".sp-root .sp-add")


def test_a_pad_too_narrow_folds_without_a_new_watcher() -> None:
    assert "Boolean(FOLD?.matches) || S.tight > 0" in PAD
    assert PAD.count("new ResizeObserver") == 1


def test_the_tools_never_scroll_sideways_and_their_columns_are_a_kept_choice() -> None:
    assert "overflow: hidden auto;" in _rule(".sp-rail")
    assert "scrollbar-gutter: stable;" in _rule(".sp-rail.sp-rail-scroll")
    assert "repeat(2, auto)" in _rule(".sp-rail.sp-two > .sp-rail-group")
    assert '[["auto", "automatic"], ["1", "one"], ["2", "two"]]' in PAD
    assert 'S.host.prefs.set("tools", id)' in PAD and 'p.get("tools", "auto")' in PAD
