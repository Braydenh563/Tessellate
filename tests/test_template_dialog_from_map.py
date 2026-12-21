"""Source text: the behaviour needs a laid-out browser; measured there, the source is pinned here.

L-mindmap-51: the template dialog opens on the Mind map tab from a map, and a tab press leaves the name field ready."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "frontend/js"


def test_gallery_opens_on_map_tab_from_a_map():
    src = (JS / "whiteboard-boards.js").read_text()
    assert 'wbIsMap() ? "map" : wbRememberedBoardKind()' in src


def test_from_a_template_uses_remembered_kind():
    assert "createNewBoard(null, { reveal: true })" in (JS / "boards-gallery.js").read_text()


def test_tab_press_selects_name_field():
    src = (JS / "whiteboard-templates.js").read_text()
    assert "nameField.focus(); nameField.select();" in src[src.index("const pick ="):][:700]
