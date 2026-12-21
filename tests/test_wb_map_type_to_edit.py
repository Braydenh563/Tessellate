"""L-mindmap-2130: a printable key on a selected map topic opens it in edit, never a tool shortcut."""
from pathlib import Path


def test_printable_key_on_selected_topic_seeds_the_editor():
    js = Path("frontend/js/whiteboard-menus.js").read_text()
    i = js.index("A printable key no map key claimed")
    block = js[i:i + 1500]
    assert "wbMapTypeahead = { text: e.key" in block
    assert "wbMapEditNode(mapNode.id)" in block
    assert "return null" in block
    # it sits after the map's own letters (C, F, M) and before the generic tool keys
    assert i < js.index("function wbInitMenusPart5")
