"""Source text: the outline is measured from laid-out boxes, which node has none of; `SEC=about` was driven in the app.

The owner, 2026-12-23: "the skeleton loaders only showed 4 lines at the top which could scroll". Settings, About had nine rows
over one screen of a 915px pane; it now has the pane's own fifteen boxes, down to its end, on the first visit too.
"""

from __future__ import annotations

from tests._app_js import JS_DIR

OUTLINE = (JS_DIR / "page-outline.js").read_text(encoding="utf-8")


def test_a_settings_section_is_outlined_by_its_own_boxes():
    draw = OUTLINE.split("function drawBoxes(ph, page, spec) {")[1].split("\n  }\n")[0]
    assert 'page.matches(".settings-section") || page.querySelector(".skeleton"))) boxes = boxesIn(page' in draw


def test_an_outline_goes_past_the_first_screen():
    boxes = OUTLINE.split("function boxesIn(page, from, live) {")[1].split("\n  }\n")[0]
    assert "SCREENS * innerHeight" in boxes and "box.top > innerHeight" not in boxes


def test_a_page_is_remembered_once_its_outline_has_gone():
    """`rememberBoxes` returns while the outline stands: asked for beside it, no Settings section was ever remembered."""
    leaving = OUTLINE.split('ph.classList.add("tab-placeholder-leaving");')[1]
    assert leaving.index("ph.remove();") < leaving.index("pageArrives.after(() => rememberBoxes(page))")


def test_putting_the_window_away_is_quiet_when_it_comes_back():
    """`(document.hidden && page)?.dataset` was `false.dataset` as the window came back: an error in the owner's log."""
    hidden = OUTLINE.split('document.addEventListener("visibilitychange", () => {')[1].split("});")[0]
    assert "document.hidden && page?.dataset.arrived" in hidden
