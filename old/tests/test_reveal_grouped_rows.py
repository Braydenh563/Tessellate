"""Source text: the reveal table drives the live note menu, which needs a browser.

A feature whose row sits inside one of the note ⋯ menu's groups has to open the
group, or "take me there" rings nothing: "Make private" did (measured: returned
false, no menu item on screen).
"""

from __future__ import annotations

import re
from pathlib import Path

JS = Path(__file__).resolve().parents[1] / "frontend" / "js"


def test_a_grouped_note_menu_row_opens_its_group() -> None:
    table = (JS / "reveal-targets.js").read_text(encoding="utf-8")
    menu = (JS / "entry-menu.js").read_text(encoding="utf-8")
    grouped = re.search(r"const manage = topLevel\.filter\(\(item\) => \[([^\]]+)\]", menu)
    assert grouped, "the note menu's Manage group moved; point this test at it"
    for word in re.findall(r'"([^"]+)"', grouped.group(1)):
        for match in re.finditer(rf'text: "{re.escape(word)}"', table):
            row = table[table.rfind('\n    "', 0, match.start()) : match.start()]
            assert f'revealSubmenuFor("{word}")' in row, f"the {word!r} row never opens its group"
