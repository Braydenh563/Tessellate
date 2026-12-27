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

import json
import shutil
import subprocess
from pathlib import Path

import pytest
from tests import _js_scope
from tests.test_palette_guide_after_action_1449 import _ranked

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"

def _ranked_flags(typed: str, rows: list[dict]) -> dict:
    return {row["label"]: row for row in _ranked(typed, rows, whole=True)}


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
    """Source text: the matcher needs the app's global scope; test_one_find_1226.py runs the order itself in node."""
    order = (JS / "find-order.js").read_text(encoding="utf-8")
    assert "row.picked || row.place || row.told || row.named" in order
    assert "Number(Boolean(b.place)) - Number(Boolean(a.place))" in order
    assert 'row.place ? "Go to"' in (JS / "find-box.js").read_text(encoding="utf-8")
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


def test_two_words_of_a_commands_name_put_it_above_the_notebook() -> None:
    """Typed "review due", Enter opened a note that held "review" instead of "Review due cards" (measured 2026-12-27)."""
    rows = [{"group": "Features", "label": "ph:cards Review due cards"}, {"group": "Features", "label": "ph:printer Print the calendar"}]
    named = _ranked_flags("review due", rows)
    assert named["ph:cards Review due cards"]["named"] is True
    assert _ranked_flags("review", rows)["ph:cards Review due cards"]["named"] is False, "one word can be anything"
    script = (
        f"{(JS / 'find-order.js').read_text(encoding='utf-8')}\n"
        "const rows = findOrder('review due', [{group:'Features', label:'Review due cards', named:true, held:true}],"
        " [{kind:'note', id:1, title:'design review'}]);\n"
        "console.log(rows[0].label + '|' + rows[0].section);"
    )
    out = subprocess.run([shutil.which("node"), "-"], input=script, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "Review due cards|top"
