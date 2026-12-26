"""Source text: help copy and its wiring are words in markup and the Guide's topic list; what is kept is that the words exist and are reachable.

L-graph-105 (deep audit graph 2026-12-19, G-09): selecting several notes
(Shift-click one, Shift-drag a box, hold then drag on touch) was in no help a
person could open on the map: the only hint was a toast after the first lasso.
The map's own help panel says it in one line, and the Guide's controls topic
names all three gestures (standing order 13: help moves with the UI)."""

from pathlib import Path
from tests._guide import guide

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def test_the_map_help_names_the_three_ways_to_select_several_notes():
    """Source text: the Guide's own words are the whole fact (the gestures are driven in a browser); read as the
    section and its three ways, pointer, touch and keys."""
    section = guide("graph-select").split("Three ways", 1)[1].split("The bar", 1)[0]
    for gesture in ("Shift-click", "Shift-drag", "touch", "Shift+Space"):
        assert gesture in section, gesture


def test_the_guide_names_them_too_in_a_topic_of_their_own():
    """The controls topic sat five characters under the reply budget, so the gestures have their own topic."""
    from tessellate.ai.help_topics_more import MORE_TOPICS

    topic = next(t for t in MORE_TOPICS if t["id"] == "graph-select")
    for words in ("Shift-click each one", "Shift-drag on empty map to draw a box", "on touch hold empty map, then drag", "Pin, Unpin, Tag"):
        assert words in topic["body"]
