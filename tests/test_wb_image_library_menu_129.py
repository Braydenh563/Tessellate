"""Source text: the right-click menu and the upload need a browser; this pins that the menu row and the Format panel button share one saver, and that a placed picture is still board-only.

L-whiteboard-129: pasted or dropped pictures stay the board's own (uploaded with board=true, no read, no caption); the
right-click Library submenu adds "Add to the image library" for a selected picture.
"""

from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "frontend" / "js"


def test_placed_pictures_are_board_only():
    src = (JS / "whiteboard-pointer-more.js").read_text()
    assert 'formData.append("board", "true");' in src


def test_one_saver_for_menu_and_panel():
    fmt = (JS / "whiteboard-format.js").read_text()
    assert "wbFmtState.saveImagesToLibrary = async () => {" in fmt
    assert 'on("wb-fmt-tolibrary", "click", () => wbFmtState.saveImagesToLibrary());' in fmt
    ctx = (JS / "whiteboard-ctxmenu.js").read_text()
    assert "wbFmtState.imageLibraryRow?.(sub);" in ctx
    assert 'sub("Add to the image library"' in fmt and "wbFmtState.saveImagesToLibrary()" in fmt
