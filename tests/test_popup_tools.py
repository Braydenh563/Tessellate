"""Every popup tool is listed everywhere (INBOX K27).

The owner: "equations dont show in the tools and features list, or the
command palette ... alt + = ... isnt in the keyboard shortcuts, same with
other things like the calculator, unit conversion". `POPUP_TOOLS`
(settings-panes.js) is the one registry; the palette, Tools and features, the
shortcuts dialog, the "/" menus and the Guide read it. This fails for an
entry the Guide does not know, or a surface that stops reading the registry.
"""

from __future__ import annotations

import re
from pathlib import Path

from tessellate.ai.help_topics_more import MORE_TOPICS, TOPIC_META
from tests._app_js import frontend_text
from tests._app_js import with_pieces

ROOT = Path(__file__).resolve().parents[1] / "frontend"
JS = ROOT / "js"


def _registry() -> list[dict]:
    text = (JS / "settings-panes.js").read_text() + (JS / "app-features.js").read_text()
    body = text.split("const POPUP_TOOLS = [", 1)[1].split("\n];", 1)[0]
    tools = []
    for block in re.split(r"\n  \},?\n", body):
        fields = dict(re.findall(r'\b(id|name|keys|where|guide|group|about|keywords): "([^"]+)"', block))
        #: A tool found through the palette says the palette's own key, whatever it is set to.
        bound = re.search(r'get keys\(\) \{ return keysOr\("(\w+)"', block)
        if bound:
            fields["keys"] = bound.group(1)
        if fields:
            tools.append(fields)
    return tools


def test_registry_has_the_known_tools():
    ids = {t["id"] for t in _registry()}
    assert {"calculator", "convert", "timer", "stopwatch", "diagram"} <= ids
    assert "equation" not in ids, "Equation is the Calculator and equations row now (INBOX 1527)"


def test_every_entry_is_complete_and_has_a_guide_topic():
    topics = {t["id"]: t for t in MORE_TOPICS}
    for tool in _registry():
        for field in ("name", "keys", "where", "guide", "group", "about", "keywords"):
            assert tool.get(field), f"{tool['id']} lacks {field}"
        assert tool["guide"] in topics, f"{tool['id']}: no Guide topic {tool['guide']}"
        assert tool["guide"] in TOPIC_META, f"{tool['id']}: Guide topic has no path"
        assert "Ctrl+K" in topics[tool["guide"]]["body"], f"{tool['id']}: the Guide does not say how to find it in the palette"


def test_every_surface_reads_the_registry():
    reads = {
        "app-features.js": ["...POPUP_TOOLS.map", "of POPUP_TOOLS", "function renderToolShortcutList"],
        "reveal-targets.js": ['renderToolShortcutList($("shortcut-list-tools"))'],
        "editor.js": ["for (const tool of POPUP_TOOLS)", 'keys: "Alt+="'],
    }
    for name, needles in reads.items():
        text = with_pieces(name)
        for needle in needles:
            assert needle in text, f"{name} no longer reads the registry ({needle})"
    assert 'id="shortcut-list-tools"' in (ROOT / "index.html").read_text()


def test_the_editor_menus_get_a_row_for_every_tool():
    text = frontend_text("editor.js")
    assert text.count("POPUP_TOOLS.map(") == 1 and "for (const tool of POPUP_TOOLS) {" in text
    assert 'id: "chat-equation"' in text and 'id: "equation"' in text


def test_a_note_row_is_found_by_the_command_its_hint_names():
    #: L-documents-2560: Convert's chip said "/calc", and "/calc" in a note listed only the calculator.
    text = frontend_text("editor.js")
    loop = text[text.index("for (const tool of POPUP_TOOLS) {") :].split("\n  }\n", 1)[0]
    assert "tool.keys.match(" in loop
