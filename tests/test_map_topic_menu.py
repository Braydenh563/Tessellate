"""The topic menu says less (L-mindmap-6403): an icon row at its head, no Look group, stamps behind one row in Add."""

from __future__ import annotations

import json
import subprocess

from tests._app_js import frontend_text


def _function(src: str, head: str) -> str:
    body = src[src.index(head) :]
    return body[: body.index("\n}\n") + 3]


def _press(at: str, key: str) -> str:
    """The row the board menu's own keys land on, from `at`: an icon row (cut, copy, link) over two rows."""
    keys = _function(frontend_text("whiteboard-menus.js"), "function wbCtxMenuKeys(")
    script = f"""
const make = (name, parent) => ({{ name, parentElement: parent, getClientRects: () => [1], focus() {{ document.activeElement = this; }},
  closest: () => (parent.bar ? parent : null) }});
const bar = {{ bar: true, matches: () => true, children: [] }}, menu = {{ matches: () => false }};
bar.children = ["cut", "copy", "link"].map((n) => make(n, bar));
bar.firstElementChild = bar.children[0];
const all = [...bar.children, make("add", menu), make("delete", menu)];
globalThis.document = {{ activeElement: all.find((r) => r.name === {json.dumps(at)}) }};
globalThis.wbCloseContextMenu = () => {{}};
{keys}
wbCtxMenuKeys({{ key: {json.dumps(key)}, currentTarget: {{ querySelectorAll: () => all }}, preventDefault() {{}}, stopPropagation() {{}} }});
process.stdout.write(document.activeElement.name);
"""
    return subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout


def test_the_icon_row_is_one_stop_down_the_menu_and_left_and_right_walk_it():
    assert _press("cut", "ArrowDown") == "add"
    assert _press("link", "ArrowDown") == "add"
    assert _press("add", "ArrowUp") == "cut"
    assert _press("cut", "ArrowRight") == "copy"
    assert _press("cut", "ArrowLeft") == "link"
    assert _press("delete", "ArrowDown") == "cut"


def test_the_topic_menu_has_one_look_row_no_stamps_group_and_each_look_row_is_in_find_anything():
    menu = frontend_text("whiteboard-ctxmenu.js")
    #: Look is one row, so no door left the menu; stamps are one row under Add.
    assert menu.count('subItem("Look"') == 1 and 'subItem("Stamps"' not in menu
    assert "wbCtxIconRow(menu, item" in menu and 'sub("A stamp' in menu
    palette = frontend_text("whiteboard-map-edit.js")
    palette = palette[palette.index("function mapPaletteCommands(") :]
    for words in ("Copy this topic's style", "Paste style onto this topic", "Copy this topic's shape", "Paste the copied shape",
                  "Use this look for its level", "Reset branch styling", "How this map looks", "Topic fill colour", "Add a stamp"):
        assert words in palette, words
