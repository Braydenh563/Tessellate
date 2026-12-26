"""No two palettes are the same look under two names (L-ui-modernisation-8501).

A look is told by its ground and its accent: the OKLab distance of each, added, per mode. The floor is just under
the closest pair the app shipped before the twelve flat looks (measured below), so a new one has to differ at
least as much as the old ones did from each other."""

from __future__ import annotations

import itertools
import math

import pytest
from tests._colour_model import colour, oklab, stops, tokens
from tests.test_palette_contrast_8501 import PALETTES

#: The twelve flat palettes, added together.
NEW = ["fjord", "moss", "pine", "dusk", "cocoa", "onyx", "blossom", "heather", "clay", "newsprint", "seaglass", "aurora"]


def _look(palette: str, mode: str):
    table = tokens(palette, mode)
    grounds = [oklab(stop[:3]) for stop in stops(table["--page"])]
    page = tuple(sum(c) / len(grounds) for c in zip(*grounds))
    return page, oklab(colour(table["--accent"], table)[:3])


def _apart(a: str, b: str, mode: str) -> float:
    (page_a, accent_a), (page_b, accent_b) = _look(a, mode), _look(b, mode)
    return math.dist(page_a, page_b) + math.dist(accent_a, accent_b)


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_every_new_palette_differs_from_every_other(mode):
    old = [p for p in PALETTES if p not in NEW]
    floor = min(_apart(a, b, mode) for a, b in itertools.combinations(old, 2))
    close = sorted(
        (round(_apart(a, b, mode), 3), a, b)
        for a, b in itertools.combinations(PALETTES, 2)
        if (a in NEW or b in NEW) and _apart(a, b, mode) < max(floor, 0.04)
    )
    assert not close, f"{mode}, floor {floor:.3f}: {close}"


#: By day the grounds tell them apart on their own, with no help from the accent (they were 0.009 apart).
PAGE_FLOOR = 0.022


def test_the_new_light_grounds_differ_without_their_accents():
    pages = {p: _look(p, "light")[0] for p in NEW}
    close = sorted((round(math.dist(pages[a], pages[b]), 3), a, b) for a, b in itertools.combinations(NEW, 2) if math.dist(pages[a], pages[b]) < PAGE_FLOOR)
    assert not close, close
