"""Source text: the behaviour needs a browser, measured in the sweep noted below; this pins the code. L-whiteboard-122: a stored board thumbnail carries the board's own ground, and the accent block fill never reaches the <img>.

Measured 2026-12-20 (a board with a sticky, thumbnail built by the app and fetched from /media/board-thumb): corner pixel
45,80,23 for a board set to #2d5016 (container 45,80,22), 254,254,254 on the white default, 30,30,30 in the dark theme.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXPORT = (ROOT / "frontend" / "js" / "whiteboard-export.js").read_text()
CSS = (ROOT / "frontend" / "css" / "07-whiteboard-misc.css").read_text()
LAZY = (ROOT / "frontend" / "css" / "library-lazy.css").read_text()


def test_export_ground_is_the_boards_resolved_colour():
    assert "background: container ? getComputedStyle(container).backgroundColor" in EXPORT
    assert "transparent ? \"\" : `<rect x=\"${minX}\" y=\"${minY}\" width=\"${width}\" height=\"${height}\" fill=\"${bgColor}\" />`" in EXPORT


def test_a_cards_fill_only_targets_svg_rects_never_the_thumbnail_image():
    #: The fill was the accent until 2026-12-22: every plain item drew blue whatever it looked like on its board.
    assert "rect.board-minimap-card,\n.board-minimap-object {\n  fill: var(--modal-bg-opaque);" in CSS
    for line in (CSS + LAZY).splitlines():
        if "board-minimap-card" in line and "{" in line and not line.lstrip().startswith(("/*", "*")):
            assert "rect." in line or "svg" in line or "img" in line, line
