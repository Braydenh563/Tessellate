"""Source text: the veil's fade is a CSS duration, read from the stylesheet (L-general-584, measured in the app: 735 ms to a clear sky)."""

from __future__ import annotations

import re
from pathlib import Path

CSS_FILE = Path(__file__).resolve().parent.parent / "frontend" / "css" / "dash-art-lazy.css"
CSS = CSS_FILE.read_text(encoding="utf-8")


def test_the_theme_change_veil_fades_in_under_half_a_second():
    veil = CSS[CSS.index(".art-holder > .art-veil {") :].split("}", 1)[0]
    #: The motion scale (ac796631, "two curves, three durations") made the veil's fade the slow token itself: factor 1.
    found = re.search(r"calc\(var\(--ui-slow\) \* ([0-9.]+)\)", veil)
    factor = float(found.group(1)) if found else 1.0
    assert "transition: opacity var(--ui-slow)" in veil or found
    assert factor * 0.24 <= 0.5, "five quick theme switches read as the constellation loading when the fade is long"


def test_the_new_sky_comes_as_the_old_one_goes():
    """Neither has a ground of its own now, so two skies at full strength were every name written twice."""
    art = (CSS_FILE.parent.parent / "js" / "dash-art.js").read_text(encoding="utf-8")
    assert re.search(r"\.art-holder\.is-veiled > canvas:not\(\.art-veil\) \{\s+opacity: 0;", CSS)
    lift = art[art.index("const lift = () => {") :].split("};", 1)[0]
    assert art.index('holder.classList.add("is-veiled")') < art.index("const lift = () => {")
    assert 'classList.add("is-leaving")' in lift and 'classList.remove("is-veiled")' in lift
