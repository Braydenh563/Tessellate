"""Source text: the park timer needs a minute of real hidden time, which the browser sweep (scratchpad probe `grow.js`) measures; this holds the wiring.

A built surface hidden for a minute leaves the page (L-general-152).

Measured in headless Chromium (scratchpad probe `grow.js`): one board visit left 10,871
elements in the page for good; parked after 60 s hidden it is 5,622. The next build moves
the same nodes back, so listeners and typed state come with them.
"""

from pathlib import Path

BODY = (Path(__file__).resolve().parents[1] / "frontend/js/settings-body.js").read_text()


def _method(name: str) -> str:
    start = BODY.index(f"  {name}(")
    return BODY[start : BODY.index("\n  },", start)]


def test_park_uses_the_host_the_surface_was_built_into():
    assert "entry.host = tpl.parentNode" in BODY or "(entry.host = tpl.parentNode)" in BODY
    assert "entry?.host ?? document.getElementById(name)" in _method("park")


def test_idle_arm_parks_a_minute_after_a_hide_with_one_timeout_and_no_poll():
    body = _method("idleArm")
    assert "ms = 60000" in body
    assert "getClientRects().length" in body
    assert "SURFACES.park(name)" in body
    assert "clearTimeout(entry.idleTimer)" in body
    assert "setInterval" not in BODY


def test_the_board_and_the_documents_tab_are_armed_whenever_hidden():
    assert 'idle: ["board", "documents"],' in BODY
    tabs = (Path(__file__).resolve().parents[1] / "frontend/js/navigation-tabs.js").read_text()
    board = (Path(__file__).resolve().parents[1] / "frontend/js/whiteboard.js").read_text()
    assert "surfaceBuild(name);\n  SURFACES.idleArm();" in tabs
    assert '"wb-canvas-open", Boolean(view) && !view.classList.contains("hidden"))) SURFACES.idleArm();' in board
