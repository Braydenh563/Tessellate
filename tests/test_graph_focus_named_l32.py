"""Source text: the chip, the ring and the label are drawn in a browser this suite does not run; what was measured in the app is in CHANGELOG.

L-graph-32 (the owner, with a screenshot: "I pressed focus on a note but now it shows this and I cant even
remember which note I focused on, there is no visual indicator"): the focus chip names the note, the note's
dot wears the open-card ring with its label always shown, and there is one way out, not two."""

from __future__ import annotations

from pathlib import Path

from tests._app_js import index_html_text
from tests._js_scope import canvas_text, unwrapped

_JS_DIR = Path(__file__).resolve().parents[1] / "frontend" / "js"
JS = "\n".join(unwrapped((_JS_DIR / name).read_text(encoding="utf-8")) for name in ("graph.js", "graph-render.js", "graph-popup-more.js", "navigation.js"))
CANVAS = canvas_text()
HTML = index_html_text()


def _chip() -> str:
    start = JS.index("function graphSyncFocusChip()")
    return JS[start : JS.index("\nfunction graphCalmScheme", start)]


def test_the_chip_names_the_note_and_centres_it() -> None:
    chip = _chip()
    assert "Around “" in chip
    assert "name.title = " in chip  # the whole title in the tooltip
    assert "graphPanToNode(" in chip  # clicking the title centres it
    assert "graphFocusName()" in JS


def test_one_exit_not_two() -> None:
    assert "graph-focus-clear" not in HTML and "graph-focus-clear" not in JS
    chip = _chip()
    assert "graphExitFocus" in chip and "Show all" in chip
    assert "function graphExitFocus()" in JS
    # Leaving focus still records the visit and says so, as the old button did.
    exit_fn = JS[JS.index("function graphExitFocus()") :][:500]
    assert 'recordTabVisit("graph", null)' in exit_fn and "renderGraph()" in exit_fn


def test_the_chip_follows_the_data_and_the_focus_action() -> None:
    # The title is known once the nodes are (render) and at the click (the card's own title).
    assert "graphFocusNamed = { id: entry.id" in JS
    #: The id map is built aside and swapped in after a yield (L-graph-80); the chip syncs right there.
    render = CANVAS[CANVAS.index("s.byId = byId;") :][:200]
    assert "graphSyncFocusChip();" in render


def test_the_focused_dot_is_ringed_and_labelled_first() -> None:
    frame = CANVAS[CANVAS.index("function gcCollectNodes(f)") :]
    assert "node.id === focusId" in frame.split("const focused")[0]
    more = CANVAS[CANVAS.index("const labelRank = (node) =>") :][:200]
    assert "focusId" in more
    # Only on the full map: a pane has its own note.
    assert 's.size === "full" && graphFocusModeId' in CANVAS


def test_the_guide_says_so() -> None:
    from tessellate.ai.help_chat import HELP_TOPICS

    assert any("the chip beside the count names it" in topic["body"] for topic in HELP_TOPICS)
