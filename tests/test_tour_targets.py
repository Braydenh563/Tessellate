"""Every id a tour step points at exists in the page (UI_MODERNISATION_PLAN 12z, row 2).

A step whose `target` or `or` selector names an id that index.html does not
carry has nothing to point at: the card floats with no arrow. This is the
static half of "tour steps whose target is visible and non-empty"; the
visible half needs a browser (scratchpad/ui-sweeps/tour*.js).
"""

from __future__ import annotations

import re
from pathlib import Path
from tests._app_js import frontend_text
from tests._app_js import all_js_text, index_html_text

ROOT = Path(__file__).resolve().parent.parent
TOUR = frontend_text("tour.js")
HTML = index_html_text()
JS_TEXT = all_js_text()

_SELECTOR = re.compile(r"""^\s*(?:target|or)\s*:\s*["']([^"']+)["']""", re.M)
_ID = re.compile(r"#([A-Za-z][\w-]*)")


def _ids() -> set[str]:
    found = set()
    for selector in _SELECTOR.findall(TOUR):
        found.update(_ID.findall(selector))
    return found


def test_the_tour_names_some_targets():
    assert len(_ids()) >= 10


def test_every_tour_id_is_in_the_page_or_made_by_a_script():
    missing = sorted(
        i for i in _ids()
        if f'id="{i}"' not in HTML and f"'{i}'" not in JS_TEXT and f'"{i}"' not in JS_TEXT
    )
    assert not missing, f"tour targets with no element: {missing}"


def _step_block(target: str) -> str:
    """The text of the first tour step naming `target`, up to the next step."""
    start = TOUR.index(f'target: "{target}"')
    end = TOUR.find("target:", start + 10)
    return TOUR[start:end]


def test_a_step_on_a_control_a_phone_hides_is_left_out_by_media_not_dropped_mid_run():
    """Source text: ui-modernisation 60. At 390 wide `#wb-add-note` is
    display:none (07-whiteboard-misc.css, max-width 599.98px), so the step
    was planned, counted 4, then dropped mid-run and the counter read 4/4/3.
    The step carries the phone's way in, Insert's library note row, as `or` with
    its own words (the base's fix, kept over a media rule that left the step
    out on a phone), and its words use the button's own name, Sidebar."""
    block = _step_block("#wb-add-note")
    assert "or: '#wb-topbar [aria-controls=\"wb-insert-menu\"]'" in block
    assert "orText:" in block
    assert "Sidebar" in block and "Notes opens" not in block


def test_the_make_something_new_step_follows_the_create_button_into_the_empty_state():
    """Source text: ui-modernisation 60. On a notebook with nothing in it
    library.js hides the dock's `#library-new-doc` and shows
    `#library-empty-create` in its place, so the step lost its target and was
    dropped mid-run (1440 Library counter 4/4/3). It carries the other button
    as `or`, with the words for it."""
    block = _step_block("#library-new-doc")
    assert 'or: "#library-empty-create"' in block
    assert "orText:" in block


def test_the_widgets_step_points_at_one_widget_not_the_whole_grid():
    """Source text: L-ui-modernisation-435. `#dash-grid` is every widget at
    once, 2,684px tall at 390 (measured), so no side of the window had room
    for the card and it covered its own cut-out (toursteps.js, CI at 1440 and
    390), and one widget full of notes outgrew the window too (CI sweeps-b,
    b833bff4). The step lights the first shown widget's title row, and
    Customise when the grid has none."""
    block = _step_block("#dash-grid > .dash-widget:not(.dash-hidden) > .row")
    assert 'or: "#dash-customise"' in block
    assert 'target: "#dash-grid"' not in TOUR
