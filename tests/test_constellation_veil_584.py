"""Source text: the veil's fade is a CSS duration, read from the stylesheet (L-general-584, measured in the app: 735 ms to a clear sky)."""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend" / "css" / "02-chat-graph.css").read_text(encoding="utf-8")


def test_the_theme_change_veil_fades_in_under_half_a_second():
    veil = CSS[CSS.index(".art-holder > .art-veil {") :].split("}", 1)[0]
    factor = float(re.search(r"calc\(var\(--ui-slow\) \* ([0-9.]+)\)", veil).group(1))
    assert factor * 0.24 <= 0.5, "five quick theme switches read as the constellation loading when the fade is long"
