"""Source text: The map's key handler lives in a lazy whiteboard file with no node harness here; the 2/2 browser run is in HISTORY.

L-mindmap-2130: a printable key on a selected map topic opens it in edit, never a tool shortcut."""
from pathlib import Path


def test_printable_key_on_selected_topic_seeds_the_editor():
    js = Path("frontend/js/whiteboard-menus.js").read_text()
    i = js.index("A printable key no map key claimed")
    block = js[i:i + 1500]
    assert "wbMapTypeahead = { text: e.key" in block
    assert "wbMapEditNode(mapNode.id)" in block
    assert "return true" in block
    # the keydown handler asks it after F2 and before the map's own letters, and returns when it took the key
    call = js.index("if (wbMapTypeKey(e, mapNode)) return null;")
    assert js.index('if (e.key === "F2")') < call < js.index('(e.key === "m" || e.key === "M")')

