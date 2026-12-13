"""Source text: the link dialog and selection bar run only in a browser over a laid-out map; these read the wiring, the sweep drives it.

Graph linking, click-to-link and Link to one (L-graph-29).

The second click of Link on the map used to write a flat link with no say in
how the notes connect; it now opens the dialog a drag and "Link to..." use.
The selection bar gains Link to one: every selected note to a chosen note,
asked once, undone as one step. Source-shape checks: the browser run is the
sweep named in the CHANGELOG line."""
from __future__ import annotations

from pathlib import Path

from tests._js_scope import canvas_text

INDEX = Path(__file__).resolve().parents[1] / "frontend" / "index.html"


def test_the_second_click_of_link_asks_how_the_notes_connect():
    js = canvas_text()
    click = js[js.index("function gcClickNode(") :]
    click = click[: click.index("openGraphPopup(")]
    assert "gcCompleteClickLink(node)" in click and "beginOrCompleteLink(node)" not in click
    done = js[js.index("async function gcCompleteClickLink(") :]
    done = done[: done.index("//: What a file node")]
    assert "linkByDrop(" in done  # the dialog's one door, with its undo and its Cancel


def test_link_to_one_asks_once_and_undoes_as_one_step():
    js = canvas_text()
    body = js[js.index("async function gcLinkSelectionToOne(") :]
    body = body[: body.index("//: Remove and remake")]
    assert "askLinkDetails(" in body and "pickEntryDialog(" in body
    assert "pushUndo(" in body and "gcUnlinkPairs(made)" in body
    assert "link_type: pair.linkType" in js  # a redo keeps the kind it was made with
    assert 'id="graph-selection-link-one"' in INDEX.read_text(encoding="utf-8")
