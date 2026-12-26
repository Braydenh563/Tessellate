"""Source text: the picker's change and the opener run in a page this suite has no browser for; the asserts name the calls that keep the camera with its board.

L-mindmap-2192 and L-whiteboard-2504, 2506: a board picked in the top bar opens as any board does, a presentation ends
with its board, and the View menu's Panel layouts row is one button."""

from __future__ import annotations

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parent.parent


def test_a_board_picked_in_the_top_bar_is_opened_not_swapped_in() -> None:
    """Measured at 1280: a map picked from a board zoomed to 40% kept that camera, 0 of its 10 topics on screen."""
    pan = frontend_text("whiteboard-pan.js")
    wired = pan[pan.index("if (boardSelect) {") :]
    wired = wired[: wired.index('$("wb-new-board")')]
    assert "openWhiteboardBoard(" in wired and "fetchWhiteboardState" not in wired and "currentBoardId =" not in wired


def test_a_presentation_ends_before_another_board_opens() -> None:
    opener = frontend_text("whiteboard.js")
    opener = opener[opener.index("async function openWhiteboardBoard(") :]
    assert opener.index("wbStopPresenting();") < opener.index("wbRememberBoardView();") < opener.index("fetchWhiteboardState.opening(")


def test_the_panel_layouts_row_is_one_button_and_one_name() -> None:
    page = (ROOT / "frontend" / "surfaces" / "library.html").read_text(encoding="utf-8")
    slot = page[page.index('id="wb-workspaces"') :].split("</div>", 1)[0]
    assert "<span" not in slot
    js = frontend_text("whiteboard-workspace.js")
    assert 'buildMenuGroupButton("ph:layout Panel layouts"' in js and "kebabMenu(" not in js
    said = [line for line in js.splitlines() if "toast(" in line or "wbAnnounce(`" in line or "promptDialog(" in line or "label:" in line]
    assert said and not [line for line in said if re.search(r"\b[Ww]orkspaces?\b", line)]


def test_the_sharp_redraw_is_held_until_it_is_painted():
    """One frame put the layers' `will-change` back before a paint had gone without it: a slide's words stayed soft."""
    view = frontend_text("js/whiteboard-view.js")
    assert "requestAnimationFrame(() => requestAnimationFrame(() => {" in view
