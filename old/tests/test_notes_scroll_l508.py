"""Source text: scroll-time work in the Notes view is browser behaviour pytest cannot run, so the test holds the wiring.

L-general-508: a fast wheel over 20 notes fetched 3 rail routes per note (60
requests) (the DOM queries of the scroll handlers were left: a new observer trips the wake-sources ratchet).
"""

from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def read(name):
    return (JS / name).read_text(encoding="utf-8")


def test_the_rail_waits_for_a_scroll_pick_to_rest_before_fetching():
    assert "window.notesRailScrollPick = id;" in read("notes-rail-spy.js")
    conn = read("connections.js")
    assert "window.notesRailScrollPick === entry.id" in conn and "setTimeout(resolve, 300)" in conn
