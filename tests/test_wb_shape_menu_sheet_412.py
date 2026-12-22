"""Source text: the page code under test (script or stylesheet) runs only in a browser and there is no DOM here, so this asserts on its source.

The dock's lists in a phone's Tools sheet (L-world-class-412). The shapes list opened above its button, the sheet
card's overflow cut it off and a tap on Line fell through to the overlay. It then opened below; since the design pass of
2026-12-22 no list opens over the sheet at all: every one lies open in it, so the intent (each tool in a list can be
tapped inside the sheet) is held by the lists being shown and their buttons gone.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "frontend"
CSS = (ROOT / "css" / "board-lazy.css").read_text(encoding="utf-8")
SHEET = (ROOT / "js" / "whiteboard-toolsheet.js").read_text(encoding="utf-8")


def _rule(selector: str) -> str:
    found = re.search(r"(?:^|\n)(?:[^\n{}]*,\n)*" + re.escape(selector) + r"(?:,\n[^\n{}]*)*\s*\{([^}]*)\}", CSS)
    assert found, selector
    return found.group(1)


def test_every_list_lies_open_in_the_sheet_and_its_button_goes():
    assert "display: none" in _rule(".wb-tools-palette .wb-shape-picker > button")
    assert "display: contents" in _rule(".wb-tools-palette .wb-shape-menu")


def test_the_sheet_opens_the_lists_and_shuts_them_again():
    build = SHEET[SHEET.index("build: (card, close)") : SHEET.index("onClose: ()")]
    close = SHEET[SHEET.index("onClose: ()") :]
    assert 'querySelectorAll(".wb-shape-menu")) list.classList.remove("hidden")' in build
    assert 'querySelectorAll(".wb-shape-menu")) list.classList.add("hidden")' in close[: close.index("},")]
