"""Source text: the cut is visible only with the companion riding a live scroll area in a browser, so the test pins the code that places it. L-ui-modernisation-253 (owner report 2026-11-30): the companion is cut by a
dark band above the status bar.

The band was the empty strip between a scroll area's bottom and the status
bar's top (Timeline 45px, Notes and Library 15px at 1280x800). Riding an area,
`nameMarkBuddyBand` took the area's bottom as the cut line, so the figure was
clipped on an invisible line 45px above the bar (measured by
`scratchpad/ui-sweeps` probe rideclip: visible to 718, bar top 763). A strip
that thin holds nothing to hide behind, so the line is the bar's top.
"""

import re
from pathlib import Path
from tests._js_scope import unwrapped

ROOT = Path(__file__).resolve().parents[1]
SOURCE = unwrapped((ROOT / "frontend" / "js" / "avatars.js").read_text(encoding="utf-8"))


def _band() -> str:
    start = SOURCE.index("function nameMarkBuddyBand(scroller, el = null) {")
    return SOURCE[start : SOURCE.index("return { lo, hi };", start)]


def test_a_thin_strip_above_the_bar_does_not_cut_the_companion() -> None:
    body = _band()
    assert "NMB_STRIP_PX" in body, "the band must know the strip above the bar"
    # The bar's top is taken back as the cut line after the scroll box narrowed it.
    clamp = body.index("hi = Math.min(hi, box.bottom);")
    assert re.search(r"hi = bottom\.top;", body[clamp:]), (
        "a thin strip must cut at the bar, not the area"
    )


def test_the_strip_is_bounded() -> None:
    m = re.search(r"const NMB_STRIP_PX = (\d+);", SOURCE)
    assert m, "the strip width is a named constant"
    # Wider than the measured 45px Timeline strip, narrower than a composer or dock.
    assert 45 < int(m.group(1)) <= 64
