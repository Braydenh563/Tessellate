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
