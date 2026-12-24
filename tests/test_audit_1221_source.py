"""Source text: the board and shell code runs only in the browser, and a hover rule's specificity is not reachable from Python.

Two board findings of the 2026-12-21 audit: Present drew resize and rotate handles on a hovered frame (the
select-tool hover rule outranked the presenting rule), and a double press on New board made two boards.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend"


def test_present_hides_handles_with_a_rule_that_outranks_the_select_hover():
    css = (ROOT / "css" / "library-lazy.css").read_text(encoding="utf-8").replace(":is(.wb-presenting, .wb-viewing)", ".wb-presenting")
    rule = "#library-view-whiteboard.wb-presenting #whiteboard-container .wb-object .wb-resize-handle"
    assert rule in css
    body = css[css.index(rule) :].split("}", 1)[0]
    assert ".wb-rotate-handle" in body and "display: none" in body


def test_a_second_press_on_new_board_is_ignored_while_the_first_creates():
    js = (ROOT / "js" / "whiteboard-boards.js").read_text(encoding="utf-8")
    assert re.search(r"if \(wbNewUntitledBoard\.busy\) return;", js)
    assert "wbNewUntitledBoard.busy = false;" in js


def test_the_skip_link_falls_back_to_the_focusable_tab_panel():
    js = (ROOT / "js" / "phone-shell.js").read_text(encoding="utf-8")
    assert "(first || page || " in js and "h1, h2" not in js.split("skip-to-list")[1][:900]
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'id="tab-chat" role="tabpanel" aria-labelledby="tab-btn-chat" tabindex="-1"' in html
