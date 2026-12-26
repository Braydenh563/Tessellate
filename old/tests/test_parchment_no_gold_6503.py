"""Source text: the palette is CSS custom properties; the contrast is worked out from them.

L-ui-modernisation-6503: the owner does not like gold, and Parchment's words said "a little gold" over a gold accent.
The palette and its name stay; its ink is a walnut brown that reads at 4.5:1 or better on every ground it sits on."""

import colorsys
import re

import pytest
from tests._repo_files import ROOT

CSS = (ROOT / "frontend" / "css" / "05-sidebars-themes.css").read_text(encoding="utf-8")
SETTINGS = (ROOT / "frontend" / "js" / "settings.js").read_text(encoding="utf-8")
CARD = SETTINGS[SETTINGS.index('id: "parchment",') :]
CARD = CARD[: CARD.index("\n  },")]
LIGHT = ':root[data-palette="parchment"] {'
DARK = ':root[data-palette="parchment"][data-mode="dark"] {'


def _block(head: str) -> str:
    start = CSS.index(head)
    return CSS[start : CSS.index("}", start)]


def _rgb(value: str) -> tuple:
    return tuple(int(value[i : i + 2], 16) / 255 for i in (1, 3, 5))


def _lum(rgb) -> float:
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _ratio(a, b) -> float:
    high, low = sorted((_lum(a), _lum(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("head,mode", [(LIGHT, "light"), (DARK, "dark")])
def test_the_ink_is_not_gold_and_reads(head, mode):
    block = _block(head)
    accent = re.search(r"--accent: (#[0-9a-f]{6});", block).group(1)
    hue, _, saturation = colorsys.rgb_to_hls(*_rgb(accent))
    assert not (32 <= hue * 360 <= 65 and saturation > 0.3), f"{accent} is a gold"
    assert f'accent: "{accent}"' in CARD.split(f"{mode}: {{")[1].split("}")[0], "the card in Settings shows another colour"
    soft = [float(x) for x in re.search(r"--accent-soft: rgba\(([^)]*)\)", block).group(1).split(",")]
    for ground in re.findall(r"#[0-9a-f]{6}", re.search(r"--page: [^;]*;", block).group(0)):
        washed = [soft[3] * s / 255 + (1 - soft[3]) * g for s, g in zip(soft[:3], _rgb(ground))]
        assert _ratio(_rgb(accent), _rgb(ground)) >= 4.5, ground
        assert _ratio(_rgb(accent), washed) >= 4.5, f"its own wash on {ground}"


def test_the_words_promise_no_gold():
    assert "gold" not in CARD.lower()
    assert "gold" not in CSS[CSS.index("/* --- Parchment") : CSS.index("/* --- Sage")].lower()
