"""Every palette reads, light and dark, over every stop of its page (L-ui-modernisation-8501).

The model is tests/_colour_model.py. Quiet, Paper and Mono are pinned looks: what they miss is written down
here as it stands, so it is seen and cannot grow."""

import re

import pytest
from tests._colour_model import LAZY, THEMES, floor, measure, tokens

PALETTES = ["default", *dict.fromkeys(re.findall(r':root\[data-palette="(\w+)"\]', THEMES + LAZY))]
#: Pinned looks' own shortfalls (the owner: they stay as they are), measured 2026-12-26.
PINNED: dict[tuple[str, str], dict[str, float]] = {}


def test_every_palette_is_measured():
    assert len(PALETTES) == 19, PALETTES


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("palette", PALETTES)
def test_palette_reads(palette, mode):
    allowed = PINNED.get((palette, mode), {})
    low = {pair: round(value, 2) for pair, value in measure(tokens(palette, mode), mode).items()
           if value < allowed.get(pair, floor(pair)) - 0.005}
    assert not low, f"{palette} {mode}: {low}"
