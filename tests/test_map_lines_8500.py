"""Source text: the paste and the Enter key need a laid-out page, so their wiring is read here and driven in a browser by
scratchpad/ui-sweeps/mapline.js.

L-mindmap-8502 and what its testers found: no focus ring lies across the lines, nothing covers a topic's +, and a
copied topic is pasted once.
"""

from __future__ import annotations

import json
import re
import subprocess

from tests._app_js import frontend_text


def test_the_group_of_lines_takes_no_focus():
    """An SVG group that listens for focus is a Tab stop in Chromium, and its ring was the box across the topics."""
    assert not re.search(r'addEventListener\("(focus|blur)', frontend_text("whiteboard-map-edges.js"))


def test_nothing_covers_the_add_button_and_no_key_is_answered_twice():
    """A grip over the + took the tap (390 and 1440); Enter on a Library card opened the map and added a topic to it."""
    ways = frontend_text("whiteboard-map-chrome.js")
    assert "wbSyncMapEdgeHandles.under(id)" in ways and 'classList.toggle("is-under"' in ways
    assert re.search(r"\.wb-map-edge-grips > \.is-under:not\(\.is-dragging\) \{\s*visibility: hidden", frontend_text("css/library-lazy.css"))
    assert "if (e.defaultPrevented && !wbInstances.container()?.contains(e.target)) return;" in frontend_text("whiteboard-menus.js")
    assert "ctx.colors?.get(d.id) || wbMapCache.accentInk" in frontend_text("whiteboard-drag.js"), "a kept paint would keep the old theme's ink"


def test_a_toolbar_button_reached_by_keyboard_keeps_enter():
    source = frontend_text("js/whiteboard-menus.js")
    guard = source.index("button:focus-visible")
    assert guard < source.index("wbMapAddSibling(mapNode.id, { above: e.shiftKey })")


def test_a_copied_topic_is_pasted_once_with_its_look():
    paste = frontend_text("js/whiteboard-map.js").split('document.addEventListener("paste"')[1].split("wbMapPasteWithChip")[0]
    assert "wbClipboard.stamp" in paste, "the board's own copy is pasted as words as well"
    assert "wbMapCopyBranch.paste(clip.items, under.id)" in frontend_text("js/whiteboard-clipboard.js")


def test_topics_copied_with_their_parent_stay_under_it():
    source = frontend_text("js/whiteboard-map-record.js")
    start = source.index("async function wbMapPasteTopics(")
    paste = source[start : source.index("\n});", start) + 2]
    script = f"""
    const under = {{}}; let id = 100;
    Object.assign(globalThis, {{
      wbMapLabel: (p) => p.text, wbMapCopiedLook: () => ({{}}), wbSaveMany: async () => {{}}, wbMapTidy: async () => {{}},
      renderWhiteboardNow() {{}}, selectWbItem() {{}},
      wbMapCreateNode: async ({{ parentId, text }}) => {{ id += 1; under[text] = [id, parentId]; return {{ id, data: {{}} }}; }},
    }});
    {paste}
    const topic = (n, parent) => ({{ key: `object:${{n}}`, parent: parent ? `object:${{parent}}` : "", payload: {{ kind: "topic", text: `t${{n}}` }} }});
    wbMapPasteTopics([topic(3, 2), topic(2, 1), topic(4, 9)], 7).then(() => console.log(JSON.stringify(under)));"""
    done = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60)
    got = json.loads(done.stdout)
    assert got["t2"][1] == 7 and got["t4"][1] == 7 and got["t3"][1] == got["t2"][0]
