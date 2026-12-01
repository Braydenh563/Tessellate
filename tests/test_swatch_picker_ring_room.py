"""Source text: a size, clip or fade is measured only in a running browser (the sweeps); this pins the CSS rule that gives it.

The capture card's colour row leaves room for a swatch's focus ring (clip685.js, notes/Your notes).

A swatch's ring is not the base 2px ring: `.swatch-option:focus-visible` draws a 2px outline at
`calc(var(--space-1) + 4px)` so it clears the 4px halo of the chosen dot, which reaches 10px from the dot at
the 1x density. The row scrolls sideways (`overflow-x: auto`, which clips the other axis too) and kept a
`--space-2` pad (6.4px), so the first dot's ring lost 3.6px on its left and top and the second dot's its top
(measured at 1440 on the Notes page). The pad is the ring's reach: the offset plus the line."""

import re
from pathlib import Path

CSS_DIR = Path(__file__).resolve().parents[1] / "frontend" / "css"


def _block(text: str, selector: str) -> str:
    found = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", text)
    assert found, selector
    return found.group(1)


def test_the_row_pads_the_reach_of_the_swatch_ring():
    """Source text: ring reach is outline plus offset in the cascade; the clip685 sweep measures the ring in a browser."""
    ring = _block((CSS_DIR / "04-chat-dock-appearance.css").read_text(encoding="utf-8"), ".swatch-option:focus-visible")
    offset = re.search(r"outline-offset:\s*calc\(var\(--space-1\) \+ (\d+)px\)", ring)
    width = re.search(r"outline:\s*(\d+)px solid", ring)
    assert offset and width, ring
    reach = int(offset.group(1)) + int(width.group(1))
    row = _block((CSS_DIR / "capture-card-lazy.css").read_text(encoding="utf-8"), ".capture-card-colours .swatch-picker")
    # The pad is written in px or as the ring token times a factor (tokens only, L-ui-modernisation).
    px = re.search(r"padding:\s*calc\(var\(--space-1\) \+ (\d+)px\)", row)
    tok = re.search(r"padding:\s*calc\(var\(--space-1\) \+ var\(--ring-room\) \* ([\d.]+)\)", row)
    assert px or tok, "the colour row's pad is the swatch ring's reach: calc(var(--space-1) + offset + line): " + row
    if px:
        pad = float(px.group(1))
    else:
        room = re.search(r"--ring-room:\s*(\d+)px;", (CSS_DIR / "00-tokens-shell.css").read_text(encoding="utf-8"))
        assert room, "--ring-room"
        pad = float(room.group(1)) * float(tok.group(1))
    assert pad >= reach, (pad, reach)
