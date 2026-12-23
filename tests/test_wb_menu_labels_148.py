"""Source text: both are menu rows whose text and title are the whole behaviour.

L-whiteboard-148: the Board menu's two document rows differ, and a disabled Snap to grid says why.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "frontend" / "index.html").read_text()
PAN = (ROOT / "frontend" / "js" / "whiteboard-pan.js").read_text()


def test_the_two_write_as_document_rows_have_distinct_labels():
    assert HTML.count("<span>Write as a document</span>") == 1
    assert HTML.count("<span>Write map as a document</span>") == 1


def test_a_disabled_snap_switch_names_the_way_out():
    assert 'row.title = off ? "Choose a grid pattern first"' in PAN
    assert PAN.count("wbSyncSnapReason()") >= 2
