"""Source text: the height is a stylesheet's and no test here lays a page out; measured in the running app.

A bookmark's page is as tall as what it says (L-general-7551): the pane was as tall as the window, two
thirds of it blank for a link with no text, note or mention.
"""

from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "file-preview-lazy.css").read_text(encoding="utf-8")


def test_the_pane_of_a_bookmark_takes_its_contents_height_up_to_the_windows():
    rule = CSS.split(".file-pane:not(.hidden):has(.bookmark-page) {")[1].split("}")[0]
    assert "height: auto" in rule and "max-height: max(24rem, calc(100dvh - 17rem))" in rule
