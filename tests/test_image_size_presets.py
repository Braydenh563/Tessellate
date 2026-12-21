"""Source text: the picture menu is built inside a click handler of a classic script; its rows are read as text.

L-documents-253: a picture in a document gets size presets (small, medium,
full width, original) and a Remove row from its one menu, beside the
existing grip and alignment. Measured before: the menu held only Left,
Centre, Right and Inline, and a picture could only be removed by selecting
its markdown by hand."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = (ROOT / "frontend" / "js" / "image-layout.js").read_text(encoding="utf-8")
EMBEDS = (ROOT / "frontend" / "js" / "documents-embeds.js").read_text(encoding="utf-8")
HELP = (ROOT / "src" / "tessellate" / "ai" / "help_topics_core_tail_late.py").read_text(encoding="utf-8")


def _menu() -> str:
    start = LAYOUT.index('align.addEventListener("click"')
    return LAYOUT[start : LAYOUT.index("if (host.resize === false)", start)]


def test_the_menu_offers_sizes_as_shares_of_the_column():
    menu = _menu()
    for row, share in (("Small", "0.25"), ("Medium", "0.5"), ("Full width", "1"), ("Original size", "0")):
        assert f" {row}\"" in menu and f"size({share})" in menu, row
    assert "host.widest() * share" in menu and "width: share ?" in menu


def test_a_card_thumbnail_gets_no_sizes():
    assert "host.resize !== false" in _menu()


def test_remove_is_offered_only_where_the_host_can_remove():
    menu = _menu()
    assert "host.remove ? [makeMenuItem(\"ph:trash Remove picture\"" in menu
    live = EMBEDS[EMBEDS.index("function docImageLive(") :][:2600]
    assert "const remove = () =>" in live and "view.dispatch({ changes: { from, to }" in live
    assert "imageWireEdit(frame, options, { write, widest, remove })" in live


def test_help_names_the_menu():
    assert "Size and alignment button makes it" in HELP and "removes it (Undo brings it back)" in HELP
