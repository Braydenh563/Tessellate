"""Source text: what is drawn needs a browser (the sweeps); held here is which code each report comes back to.

The owner's reports of 2026-12-23: the "@" list, panels that closed under a selection, the chart maker, the bare gaps."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from tests._app_js import frontend_text
from tests._css_paths import css_text

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_a_press_that_opens_the_next_list_does_not_close_it():
    """Source text: the press on "Contact" redrew the menu, so `contains` said the press was outside and shut the new list."""
    text = frontend_text("editor-selection-bar.js")
    assert 'if (event.composedPath().includes($("editor-menu"))) return;' in text
    assert '$("editor-menu")?.contains(event.target)' not in text


def test_tab_walks_the_rows_and_space_takes_the_one_walked_to():
    """Source text: Tab chose at once and Space only ever typed, so there was no way through the list by Tab."""
    text = frontend_text("editor-selection-bar.js")
    assert 'if (event.key === "Tab" && items.length > 1) {' in text
    assert '(event.key === " " && editorMenuState.walked)' in text
    menu = frontend_text("editor.js")
    assert "if (changed) editorMenuState.walked = false;" in menu, "a typed letter makes Space a space again"


def test_somebody_new_is_a_row_that_can_be_pressed():
    """Source text: it looked like a row, and neither the mouse nor the keys could reach it."""
    text = frontend_text("mention.js")
    assert 'id: "mention-ask"' in text and "run: askSomebodyNew" in text


def test_no_panel_closes_on_a_click_that_began_inside_it():
    """Source text: a selection dragged out of the popup Agent closed it. A closer asks `wireBackdropClose`, which wants the press too."""
    bare = re.compile(r'addEventListener\("click", \((\w+)\) => (?:\{\s*if \()?\1\.target === (?:overlay|\w*Overlay|\1\.currentTarget)\b')
    found = [path.name for path in sorted(JS.glob("*.js")) if bare.search(path.read_text(encoding="utf-8"))]
    assert found == []


def test_the_chart_maker_never_squeezes_its_values():
    """Source text: in a short window the box fell to one line, the kinds were cut at "Tabl", and the act was pushed out."""
    css = css_text()
    body = re.search(r"\.chart-maker-body \{(.*?)\}", css, re.S).group(1)
    assert "grid-auto-rows: max-content" in body and "overflow-y: auto" in body
    assert re.search(r"\.chart-maker-body > \.chart-maker-box \{[^}]*min-height: 9\.5rem", css)
    assert re.search(r"\.chart-maker-kinds \{\s*overflow-x: auto", css)
    text = frontend_text("ask-chart.js")
    assert "chart-maker-kinds edge-fade scroll-row" in text and "edgeFadeWire(kinds)" in text


def test_a_line_over_the_library_grid_keeps_its_distance():
    """Source text: the bin's and the Activity record's line had a gap above and none under it."""
    assert "margin-block: var(--space-3)" in re.search(r"\.library-kindline \{(.*?)\}", css_text(), re.S).group(1)


@pytest.mark.parametrize("words", ['"chip chip-interactive slash-args-chip"', "slash-args-inset"])
def test_a_commands_choices_are_chips_inside_the_panel(words):
    """Source text: they were filled buttons against the popup Agent's edge."""
    assert words in frontend_text("slash-args.js")


def test_a_notice_is_measured_a_frame_after_a_press():
    """Source text: with a notice up, every press anywhere laid the page out inside its own handler (160 of 196 ms at 4x CPU)."""
    text = frontend_text("status.js")
    listener = text[text.index('document.addEventListener("click", () => {\n  if (toastYield.due') :][:300]
    assert "afterFrames(() => {" in listener


def test_a_look_slider_waits_for_the_thumb_on_a_slow_machine():
    """Source text: each step restyled the whole window, and the long frame held the thumb."""
    text = frontend_text("settings-controls-appearance.js")
    for slider in ("glass-sheen-strength", "glass-blur", "glass-opacity", "radius-slider", "shadow-intensity", "bg-intensity"):
        handler = text[text.index(f'wire("{slider}").addEventListener("input"') :]
        handler = handler[: handler.index("\n});")]
        assert "paintLook();" in handler and "applyAppearance()" not in handler, slider
