"""Source text: help copy and its wiring are words in markup and the Guide's topic list; what is kept is that the words exist and are reachable.

L-graph-105 (deep audit graph 2026-12-19, G-09): selecting several notes
(Shift-click one, Shift-drag a box, hold then drag on touch) was in no help a
person could open on the map: the only hint was a toast after the first lasso.
The map's own help panel says it in one line, and the Guide's controls topic
names all three gestures (standing order 13: help moves with the UI)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def test_the_map_help_names_the_three_ways_to_select_several_notes():
    panel = re.search(r'<div id="graph-help-panel".*?</div>', HTML, re.S).group(0)
    line = re.sub(r"\s+", " ", panel)
    assert "<li><strong>Select several</strong>: Shift-click, or Shift-drag a box (on touch, hold, then drag).</li>" in line


def test_the_guide_names_them_too_in_a_topic_of_their_own():
    """The controls topic sat five characters under the reply budget, so the gestures have their own topic."""
    from tessellate.ai.help_topics_more import MORE_TOPICS

    topic = next(t for t in MORE_TOPICS if t["id"] == "graph-select")
    for words in ("Shift-click each one", "Shift-drag on empty map to draw a box", "on touch hold empty map, then drag", "Pin, Unpin, Tag"):
        assert words in topic["body"]
