"""Source text: the CSS rules and the builder's source, since the colours, sizes and focus are measured by a browser sweep, not a unit test.

The table full view (the owner, 2026-12-13, "idk why it is like this": a
chat answer's table opened full size in light theme showed a flat grey body,
monospace cells, an uppercase label, a 2px ring round the whole body and 75%
empty space under a three-row table).

Measured on :8781 by the session sweep `fullview.js` (1440x900, light, a
three-row table; pixel read with `scratchpad/pngpixel.py`), before the fix:
the panel's computed background was white and the pixel under the table read
(148, 149, 154), because the scrim was the panel's own `::before` at
`z-index: -1`, which paints inside the panel's stacking context, over its
background; cells were `ui-monospace`; the table was 138px high in an 809px
panel (599px empty); Tab from the close put a 2px ring on `.md-table-wrap`.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
FORMS = (ROOT / "frontend" / "css" / "01-forms-settings.css").read_text(encoding="utf-8")
JS = (ROOT / "frontend" / "js" / "table-block.js").read_text(encoding="utf-8")


def _rule(text: str, selector: str) -> str:
    bare = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    for m in re.finditer(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", bare):
        if selector in [s.strip() for s in m.group(1).split(",")]:
            return m.group(2)
    raise AssertionError(f"no rule for {selector}")


def test_the_scrim_is_a_sibling_under_the_panel_not_its_own_pseudo_element() -> None:
    """A child at z-index -1 is drawn over its parent's background; the dim
    has to be an element of its own, under the panel, so the body keeps its
    opaque surface in both themes."""
    assert ".md-table-block.is-full::before" not in CSS
    scrim = _rule(CSS, ".md-table-scrim")
    assert "background: var(--scrim)" in scrim and "position: fixed" in scrim
    assert "var(--layer-sheet) + 1" in scrim and "var(--layer-sheet) + 2" in _rule(CSS, ".md-table-block.is-full")
    assert 'scrim.className = "md-table-scrim"' in JS
    assert "block.before(scrim)" in JS and "scrim.remove()" in JS
    assert 'scrim.addEventListener("click", () => leave())' in JS


def test_the_panel_is_opaque_and_sized_to_its_table() -> None:
    """Inset `--space-8` like every dialog, centred, as tall as its table up to the window."""
    full = _rule(CSS, ".md-table-block.is-full")
    assert "background: var(--modal-bg-opaque)" in full
    assert "height: fit-content" in full and "margin: auto" in full and "inset: 0" in full
    assert "max-height: calc(100dvh - 2 * var(--space-8))" in full
    assert "width: calc(100vw - 2 * var(--space-8))" in full


def test_a_table_is_set_in_the_reading_face_with_a_sentence_case_label() -> None:
    """`.code-block` is monospace (01-forms-settings.css); a table shares the class for its bar, not its face."""
    assert "font-family: ui-monospace" in _rule(FORMS, ".code-block")
    assert "font-family: inherit" in _rule(CSS, ".code-block.md-table-block")
    label = _rule(CSS, ".md-table-block > .code-bar .code-lang")
    assert "text-transform: none" in label and "letter-spacing: normal" in label
    assert '`Table · header and ${nounCount(bodyRows.length, "row")}`' in JS and '"Table · header only"' in JS


def test_the_body_is_a_tab_stop_only_when_it_scrolls() -> None:
    """The ring belongs on a control: in full view the wrap is focusable only
    when there is something to scroll (axe scrollable-region-focusable), and
    gets its stop back on the way out."""
    assert "buildTableBlock.fullViewExtras = function tableFullViewExtras(block, scroller, leave)" in JS and "extras = buildTableBlock.fullViewExtras(block, scroller, leave)" in JS
    assert "scroller.scrollHeight > scroller.clientHeight || scroller.scrollWidth > scroller.clientWidth" in JS
    assert "onViewportResize({ read: scrolls, write: sync })" in JS and "stopResize();" in JS and "extras?.sync();" in JS
    assert "scroller.tabIndex = 0;" in JS


def test_alternate_rows_are_not_painted_in_the_accent() -> None:
    """The accent means chosen; a bluish second row read as a selected one.
    The stripe is the neutral one in 04-chat-dock-appearance.css."""
    assert ".md-table tbody tr:nth-child(even) td" not in FORMS


def test_tab_stays_in_the_panel() -> None:
    """Tab from the close went to `<body>`, under the scrim (the sweep's `focus: BODY`)."""
    keys = JS[JS.index("function tableFullViewExtras") :].split("return {")[0]
    assert 'event.key !== "Tab"' in keys and 'event.key === "Escape"' in keys and "block.querySelectorAll('button, [tabindex=\"0\"]')" in keys
