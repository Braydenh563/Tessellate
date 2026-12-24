"""Source text: the frontend has no JS test runner here; a browser sweep shows the behaviour, and this pins the code path that gives it.

A place named in full is the first answer in both searches (L-ui-modernisation-32).

The trust read found the palette and Find anything ranking a place and the
rows that merely mention it differently for the same kind of query. Measured
before (1440x900, three notes titled Graph theory reading, Reminder habits,
Timeline of the project): the palette put Go to Graph and Go to Timeline first
but buried Go to Reminders under the chat acts ("Move a reminder to a new
time", "Set a reminder" ... all score 4, and the tie went to list position);
Find anything put the note first and Go to X second for all three. Decision
(hub-delegated 2026-11-30): a word that names a place in full, singular or
plural, opens that place; a note or an act that only mentions it follows.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from tests import _js_scope
from tests.test_palette_guide_after_action_1449 import _ranked

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

ACTS = [
    {"group": "Say it in Chat", "label": "ph:clock Move a reminder to a new time"},
    {"group": "Say it in Chat", "label": "ph:alarm Set a reminder"},
    {"group": "Say it in Chat", "label": "ph:graph Graph a list"},
    {"group": "Features", "label": "ph:clock Timeline bands"},
]
PLACES = [
    {"group": "Everywhere", "label": "ph:alarm Go to Reminders", "tab": "reminders"},
    {"group": "Everywhere", "label": "ph:graph Go to Graph", "tab": "graph"},
    {"group": "Everywhere", "label": "ph:clock Go to Timeline", "tab": "timeline"},
]


@pytest.mark.parametrize(
    ("typed", "place"),
    [("reminder", "Reminders"), ("reminders", "Reminders"), ("graph", "Graph"), ("timeline", "Timeline"), ("graphs", "Graph")],
)
def test_the_place_a_word_names_is_first(typed: str, place: str) -> None:
    labels = _ranked(typed, ACTS + PLACES)
    assert labels[0].endswith(f"Go to {place}"), labels


def test_find_anything_puts_the_named_place_above_content() -> None:
    """Source text: finderActions needs the app's global scope and DOM; the palette sweep checks the row order in a browser."""
    search = _js_scope.unwrapped((JS / "search.js").read_text(encoding="utf-8"))
    actions = search[search.index("function finderActions(") :][:1600]
    assert re.search(r"place: Boolean\(command\.place\)", actions)
    sorted_ = search[search.index("function finderSorted(") :][:900]
    assert "b.place" in sorted_ and "a.place" in sorted_
    start = search.index("function finderRender(")
    render = search[start : search.index("\n}\n", start)]  # the whole function: it grew past the old 4000-character window
    assert "rows = [...rows].sort((a, b) => finderGroupAt(a) - finderGroupAt(b));" in render
    group_at = search[search.index("function finderGroupAt(") :][:200]
    assert "if (hit.place) return -1;" in group_at
    assert 'hit.place ? "k:place"' in render and 'hit.place ? "Go to"' in render
    palette = _js_scope.unwrapped((JS / "app-palette.js").read_text(encoding="utf-8"))
    ranked = palette[palette.index("function paletteRanked(") :][:2400]
    assert "place: s.score === 5" in ranked


def test_open_settings_is_first_for_settings_not_one_of_its_sections() -> None:
    """A row that opens the place a word names in full ranks as a Go to row does.

    Blind test 2026-12-21: "settings" in the palette put "Settings, Models" first
    (every section row and Open settings scored 4; list position won), so a new
    person landed on Models and its unreachable-server banners.
    """
    sections = [
        {"group": "Settings", "label": "ph:cpu Settings, Models"},
        {"group": "Settings", "label": "ph:palette Settings, Appearance"},
    ]
    opener = [{"group": "App", "label": "ph:gear Open settings"}]
    for typed in ("settings", "setting"):
        labels = _ranked(typed, sections + opener)
        assert labels[0].endswith("Open settings"), labels
