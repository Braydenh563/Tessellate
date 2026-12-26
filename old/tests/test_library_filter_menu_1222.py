"""Source text: the menus are markup and the sync runs in node. One Filter button on every Library list (design pass
2026-12-23): the same name, glyph and place, how many are on, one way to clear them; and a filter that lets nothing through is never told as an empty tab."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

FRONTEND = Path(__file__).parent.parent / "frontend"
PAGE = re.sub(r"<!--.*?-->", "", (FRONTEND / "surfaces/library.html").read_text(encoding="utf-8"), flags=re.S)
LIBRARY = (FRONTEND / "js/library.js").read_text(encoding="utf-8")
CARDS = (FRONTEND / "js/library-selectbars.js").read_text(encoding="utf-8")
MENUS = ("library-filter-menu", "library-docs-filter-menu", "library-media-filter-menu")


def _menu(name: str) -> str:
    start = PAGE.index(f'id="{name}"')
    return PAGE[start : PAGE.index("</details>", start)]


@pytest.mark.parametrize("name", MENUS)
def test_every_filter_button_is_the_same_button(name):
    menu = _menu(name)
    summary = menu[menu.index("<summary") : menu.index("</summary>")]
    assert "ph-funnel-simple" in summary and '<span class="dock-word">Filter</span>' in summary
    assert 'class="dock-filter-count hidden"' in summary and menu.count("dock-filter-clear") == 1
    find = PAGE.rindex('class="dock-group', 0, PAGE.index(f'id="{name}"'))
    assert PAGE[find:].startswith('class="dock-group dock-find"'), "beside the search box, as Notes has it"


@pytest.mark.parametrize("name", ["library", "library-docs", "library-media"])
def test_a_dock_holds_one_sort_and_no_filter_of_its_own(name):
    dock = PAGE[PAGE.index(f'data-dock-name="{name}"') :]
    arrange = dock[dock.index('class="dock-group dock-arrange"') : dock.index('class="dock-actions"')]
    assert re.findall(r'<select id="([^"]+)"', arrange) == [f"{name}-sort"]
    assert "ph-arrow-clockwise" not in re.sub(r"<details.*?</details>", "", dock[: dock.index("library-contextbar" if name != "library" else "library-filters")], flags=re.S)


def _run(script: str):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    out = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_menu_counts_what_is_set_and_clears_it_through_each_controls_own_change():
    start = CARDS.index("const libraryFilter = {")
    code = CARDS[start : CARDS.index("\n};\n", start) + 4]
    got = _run(
        """
        const fired = [];
        class Event { constructor(type) { this.type = type; } }
        const control = (tagName, more) => ({ tagName, closest: () => null, dispatchEvent(e) { fired.push(this.id + ":" + e.type); }, ...more });
        const read = control("SELECT", { id: "read", selectedIndex: 2 });
        const away = control("SELECT", { id: "away", selectedIndex: 1, closest: () => ({}) });
        const mark = control("SELECT", { id: "mark", selectedIndex: 0 });
        const bin = control("INPUT", { id: "bin", checked: true });
        const lists = { select: [read, away, mark], ".dock-menu-check > input:checked": [bin], "[data-image-origin]:not(:checked)": [] };
        const menu = { querySelectorAll: (q) => lists[q] };
        """
        + code
        + """
        const before = libraryFilter.set(menu).map((c) => c.id);
        libraryFilter.clear(menu);
        console.log(JSON.stringify({ before, fired, left: [read.selectedIndex, bin.checked, away.selectedIndex] }));
        """
    )
    assert got == {"before": ["read", "bin"], "fired": ["read:change", "bin:change"], "left": [0, False, 1]}


def test_a_filter_that_lets_nothing_through_is_not_an_empty_tab():
    body = LIBRARY[LIBRARY.index("function filterLibraryImagesGallery()") : LIBRARY.index("filterLibraryImagesGallery.use = {")]
    assert 'toggle("hidden", !ofKind.length)' in body and "if (!ofKind.length) {" in body
    kind = LIBRARY[LIBRARY.index("filterLibraryImagesGallery.ofKind = ") :].split(";", 1)[0]
    assert "library-media-" not in kind and "marked" not in kind, "what the tab holds is asked before any filter"
    assert "Clear the filter" in body and "libraryFilter.clear(filterMenu)" in body


def test_the_on_look_is_as_strong_as_the_docks_quiet_rule():
    css = (FRONTEND / "css/07-whiteboard-misc.css").read_text(encoding="utf-8")
    assert ".dock > * > .dock-menu > summary.is-on:not(.icon-only):not(.icon-button) {" in css
