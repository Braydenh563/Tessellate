"""Source text: the default line recipes are numbers in a table; the pixel contrast itself is measured in a browser (L-graph-38)."""

import re

from tests._app_js import frontend_text


def test_plain_line_kinds_are_drawn_in_ink_and_strong_enough_38() -> None:
    """A link, thread, entity or document line is ink at an alpha that measured 4.2:1 (light) and 6.2:1 (dark) on the 40 fixture."""
    src = frontend_text("graph-canvas.js")
    for kind in ("link", "thread", "entity", "document", "attachment"):
        row = re.search(rf"^\s*{kind}: \{{ width: [\d.]+, alpha: ([\d.]+), dash: [^,]+(?:, [^}}]*?)?, colour: \"(\w+)\" \}}", src, re.M)
        assert row, kind
        assert float(row.group(1)) >= 0.9 and row.group(2) == "ink", kind
    assert "const GC_EDGE_TINTED = { link: 1," in src


def test_labels_help_says_what_is_drawn_36() -> None:
    """The Labels help names the policy (best-connected, more on zoom, never over a dot), not 'under every note'.

    Since L-graph-36 a zoomed-in name may cross a line on its plate, so the line half of the sentence moved."""
    from pathlib import Path

    html = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text()
    assert "a short name under every note" not in html
    assert "A name never covers a dot; zoomed in, it may cross a line on its plate." in html
