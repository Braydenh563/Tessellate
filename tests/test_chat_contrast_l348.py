"""Source text: contrast over a rendered Chat is a pixel fact (`pixelcontrast.py`); this pins the ink tokens it was measured with.

Chat's danger ink holds 4.5:1 in both themes (L-ui-modernisation-348).

Measured on a Chat screenshot, light / dark: citation peek "Open note" 15.26 /
11.28, conversation row meta 5.10 / 5.99, "Plan" 6.96 / 7.97; "Delete this
chat" resolves `--error` to #fa8585 in the dark theme (the audit's 176,26,26
was the light token on a dark ground).
"""

from __future__ import annotations

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parents[1] / "frontend" / "css" / "00-tokens-shell.css").read_text(encoding="utf-8")


def _lum(hex_colour: str) -> float:
    channels = [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _ratio(a: str, b: str) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_the_danger_ink_clears_4_5_on_each_themes_ground():
    """Source text: the tokens are stylesheet facts; the Chat screenshot sweep measures the rendered rows."""
    inks = re.findall(r"^\s*--error: (#[0-9a-f]{6});", CSS, re.M)
    assert len(inks) == 2, inks  # light, then the one dark palette
    light, dark = inks[0], inks[1]
    assert _ratio(light, "#ffffff") >= 4.5
    assert _ratio(dark, "#1e1e1c") >= 4.5
