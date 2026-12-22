"""The board's design pass of 2026-12-22: what a screenshot found, held as
rules read from the source (the owner: "so many things that just feel off")."""

from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
CSS = "\n".join(
    p.read_text(encoding="utf-8") for p in sorted((ROOT / "frontend" / "css").glob("*.css"))
)
MENU_JS = (ROOT / "frontend" / "js" / "whiteboard-ctxmenu.js").read_text(encoding="utf-8")


def _menu() -> str:
    start = MENU_JS.index("function wbBuildContextMenu(")
    return MENU_JS[start : MENU_JS.index("\n  function wbKeepMenuBesideBar(", start)]


def test_every_plain_row_of_the_selection_menu_has_an_icon():
    """Copy, Cut, Comment, Link and Delete were bare words under grouped rows
    with icons, so the menu's words started in two columns."""
    body = _menu()
    labels = re.findall(r'\bitem\((?:[^"`,]*\? )?["`]([^"`]+)', body)
    assert labels
    bare = [label for label in labels if not label.startswith(("ph:", "${"))]
    assert not bare, bare


def test_delete_ends_the_selection_menu_apart_and_in_the_danger_style():
    body = _menu()
    tail = body[body.rindex("ph:trash Delete") - 60 :]
    assert "rule();" in tail
    assert '"Del").classList.add("menu-danger")' in tail


def test_a_text_box_shows_its_edge_only_when_it_is_being_used():
    """A dashed box round every heading made a finished board read as a form:
    the edge is for finding an empty box or the one in hand."""
    rest = re.search(r"\n\.wb-object-text \{([^}]*)\}", CSS)
    assert rest and "dashed transparent" in rest.group(1)
    assert re.search(
        r"\.wb-object-text:is\(:hover, \.wb-selected, \.wb-text-editing, :has\(> \.wb-text-content:empty\)\)",
        CSS,
    )
