"""Every palette reads, light and dark, over every stop of its page (L-ui-modernisation-8501).

The model is tests/_colour_model.py. Quiet, Paper and Mono are pinned looks: what they miss is written down
here as it stands, so it is seen and cannot grow."""

import re

import pytest
from tests._colour_model import LAZY, THEMES, colour, floor, measure, over, ratio, tokens

PALETTES = ["default", *dict.fromkeys(re.findall(r':root\[data-palette="(\w+)"\]', THEMES + LAZY))]
#: Pinned looks' own shortfalls (the owner: they stay as they are), measured 2026-12-26.
PINNED: dict[tuple[str, str], dict[str, float]] = {}


def test_every_palette_is_measured():
    assert len(PALETTES) == 25, PALETTES


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("palette", PALETTES)
def test_palette_reads(palette, mode):
    allowed = PINNED.get((palette, mode), {})
    low = {pair: round(value, 2) for pair, value in measure(tokens(palette, mode), mode).items()
           if value < allowed.get(pair, floor(pair)) - 0.005}
    assert not low, f"{palette} {mode}: {low}"


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_words_on_aurora_read_over_its_violet_tint(mode):
    """Aurora alone tints its ground: the words are held over the tint at its strongest, not only the flat page."""
    table = tokens("aurora", mode)
    tinted = over(colour(table["--blob-b"], table), colour(table["--page"], table))
    for name in ("--ink", "--muted", "--accent"):
        assert ratio(colour(table[name], table), tinted) >= (3.0 if name == "--accent" else 4.5), name
