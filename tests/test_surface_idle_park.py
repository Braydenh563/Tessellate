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


def test_idle_park_waits_for_a_hidden_minute_and_parks():
    body = _method("idlePark")
    assert "ms = 60000" in body
    assert "getClientRects().length" in body
    assert "SURFACES.park(name)" in body
    assert "clearInterval(entry.idle)" in body


def test_the_board_arms_it_when_built():
    assert 'if (name === "board") SURFACES.idlePark(name);' in BODY
