"""Showing Notes lays the list out once: the Connections column stays as it was while the tab is away (L-general-527).

Measured (4x CPU, 202 notes, Cards at 1440 x 900, the agent's pp6 `colprobe.js` and `fitprobe.js`, per frame of a
Chat to Notes switch): the column was hidden on leaving, by the tab check in `renderNotesRail` and by the cramped
check reading the hidden list's width of 0. Every return then drew the list at 1114 px (2 columns), the gallery
counted 4, the column came back at 804 px and it counted 2 again: four layouts and two to three refits of the 29 held
cards' details lines (104 to 350 ms of `fitNoteMetas` a show). With both fixed: one layout, no refit. Source text,
because a frame's cost is a timing a unit test cannot assert.
"""

from __future__ import annotations

from tests._app_js import frontend_text


def _fn(src: str, head: str, size: int) -> str:
    return src[src.index(head) :][:size]


def test_leaving_notes_leaves_the_rail_as_it_is() -> None:
    body = _fn(frontend_text("notes-list-load.js"), "async function renderNotesRail() {", 900)
    guard = 'if ((prefs.get("activeTab", null) || "dashboard") !== "notes") return;'
    assert guard in body
    assert body.index(guard) < body.index("rail.hidden = true"), "the tab check comes before the column is hidden"


def test_a_list_not_drawn_is_not_a_cramped_list() -> None:
    body = _fn(frontend_text("notes-wire.js"), "renderNotesRail.ro = new ResizeObserver(", 1200)
    assert "if (!width || width >= NOTES_RAIL_MIN_READING) continue;" in body, "a width of 0 is the tab away"
    assert body.index("continue;") < body.index("rail.hidden = true")
