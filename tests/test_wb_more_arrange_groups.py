"""Source text: the page code under test (script or stylesheet) runs only in a browser and there is no DOM here, so this asserts on its source.

The phone's More sheet groups the Arrange rows like the desktop menu (L-whiteboard-30).

`WB_MORE_ARRANGE_GROUPS` (whiteboard-commands.js) names the submenus; this holds it to
the desktop Arrange menu's own `data-wb-submenu` sections, so the two cannot drift.
"""

import re
from pathlib import Path

from tests._app_js import frontend_text

ROOT = Path(__file__).resolve().parents[1]
COMMANDS = frontend_text("whiteboard-commands.js")
INDEX = (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")


def _js_groups() -> list[tuple[str, list[str]]]:
    start = COMMANDS.index("const WB_MORE_ARRANGE_GROUPS = [")
    block = COMMANDS[start : COMMANDS.index("\n  ];\n", start)]
    return [
        (m.group(1), re.findall(r'"([\w-]+)"', m.group(2)))
        for m in re.finditer(r'label: "([^"]+)", ids: \[([^\]]*)\]', block)
    ]


def _desktop_groups() -> list[tuple[str, list[str]]]:
    start = INDEX.index('id="wb-arrange-menu"')
    end = INDEX.index('id="wb-view-menu"', start)
    out = []
    for m in re.finditer(r'data-wb-submenu="([^"]+)".*?\n(.*?)\n\s*</div>', INDEX[start:end], re.S):
        out.append((m.group(1), re.findall(r'data-wb-cmd="([\w-]+)"', m.group(2))))
    return out


def test_phone_groups_mirror_the_desktop_submenus() -> None:
    js = _js_groups()
    desktop = _desktop_groups()
    assert len(desktop) >= 5
    assert [label for label, _ in js] == [label for label, _ in desktop]
    for (label, ids), (_, want) in zip(js, desktop):
        assert set(want) <= set(ids), f"{label}: the desktop's rows are missing from the phone group"


def test_every_grouped_id_is_a_board_command() -> None:
    for _, ids in _js_groups():
        for cid in ids:
            assert f'{{ id: "{cid}"' in COMMANDS, cid


def test_the_sheet_folds_them_and_hides_empty_groups() -> None:
    # The Arrange fold became the whole sheet's (`wbMoreFolder`, 2026-12-22): the submenus are among its sections.
    assert "wbMoreFolder(menu)" in COMMANDS
    folder = COMMANDS[COMMANDS.index("function wbMoreFolder") :]
    assert "buildMenuGroupButton" in folder
    assert ".menu-group" in COMMANDS[COMMANDS.index("function wbSyncMoreMenu") :]
