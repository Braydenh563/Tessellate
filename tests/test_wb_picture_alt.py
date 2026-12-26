"""A picture's alt text (L-whiteboard-181): the model keeps `alt` apart from the
Layers `name`, the Format panel edits it, and a dropped file's name seeds it."""

import pytest
from pydantic import ValidationError

from tessellate.core.board_model import WhiteboardObjectData
from tests._app_js import frontend_text, index_html_text

FORMAT = frontend_text("whiteboard-format.js")
POINTER = frontend_text("whiteboard-pointer-more.js")
ITEMS = frontend_text("whiteboard-items.js")


def test_model_keeps_alt_apart_from_the_layers_name() -> None:
    data = WhiteboardObjectData(url="/media/a.png", name="Layer one", alt="A harbour at dusk")
    assert data.alt == "A harbour at dusk" and data.name == "Layer one"
    with pytest.raises(ValidationError):
        WhiteboardObjectData(alt="x" * 201)


def test_format_panel_has_an_alt_row_for_pictures_only() -> None:
    html = index_html_text()
    assert 'data-fmt="alt"' in html and 'id="wb-fmt-alt"' in html
    image = FORMAT[FORMAT.index("image: [\"alpha\""):].split("\n", 1)[0]
    assert '"alt"' in image
    assert FORMAT.count('"alt"') >= 3  # the image list, the value reader, the row table
    assert 'on("wb-fmt-alt", "change"' in FORMAT


def test_the_picture_reads_alt_first() -> None:
    assert 'attr("alt", d.data.alt || d.data.name' in ITEMS


def test_a_dropped_file_name_seeds_the_alt() -> None:
    assert "wbPictureAltFromName(file.name)" in POINTER
    assert POINTER.count("wbPictureAltFromName(file.name)") == 3  # the svg path, uploaded, kept offline
    assert "alt ? { url, alt } : { url }" in POINTER


def test_a_repaint_updates_the_img_alt() -> None:
    assert '.attr("alt", d.data.alt || d.data.name || d.data.title || "Picture")' in ITEMS.split("function wbPaintObject", 1)[-1] or '.attr("alt", [d.data.alt, d.data.name, d.data.title].find(Boolean) || "Picture")' in ITEMS.split("function wbPaintObject", 1)[-1]


def test_library_tile_is_named_from_its_content_not_a_label() -> None:
    """L-whiteboard-182: an aria-label that differs from the visible words fails axe's
    label-content-name-mismatch (a template thumbnail's drawn words count as visible text)."""
    lib = frontend_text("whiteboard-library.js")
    tile = lib[lib.index("function wbLibTile(entry)"):lib.index("function wbLibGroup")]
    assert 'setAttribute("aria-label"' not in tile
    assert 'className: "visually-hidden"' in tile
