"""The palette cards repeat the stylesheet's colours so they can preview a palette that is not worn
(L-ui-modernisation-8501, one source per fact): page, card, accent and border are held equal to the CSS."""

from __future__ import annotations

import re

import pytest
from tests._app_js import with_pieces
from tests._colour_model import colour, tokens

LIST = re.search(r"const PALETTES = \[(.*?)\n\];", with_pieces("settings.js"), re.S).group(1)
CARDS = {
    ident: {mode: dict(re.findall(r'(page|card|accent|border): "([^"]*)"', body))
            for mode, body in re.findall(r"(light|dark): \{(.*?)\}", entry, re.S)}
    for ident, entry in re.findall(r'id: "(\w+)",(.*?)(?=\bid: "|\Z)', LIST, re.S)
}


def _same(shown: str, worn: str, table: dict, alpha: bool) -> bool:
    if "gradient" in shown or "gradient" in worn:
        return re.findall(r"#[0-9a-fA-F]{6}", shown.lower()) == re.findall(r"#[0-9a-fA-F]{6}", worn.lower())
    parts = 4 if alpha else 3
    return all(abs(a - b) < 0.005 for a, b in zip(colour(shown, table)[:parts], colour(worn, table)[:parts]))


@pytest.mark.parametrize("palette", sorted(CARDS))
def test_the_card_is_the_palette(palette):
    wrong = []
    for mode in ("light", "dark"):
        table = tokens(palette, mode)
        for part, shown in CARDS[palette][mode].items():
            worn = table[{"page": "--page", "card": "--card", "accent": "--accent", "border": "--border"}[part]]
            #: A card's pane and hairline are drawn stronger in a swatch 40px tall: their colour is the
            #: palette's, their alpha the preview's.
            #: Classic's card is pinned (test_theme_pins: the owner keeps it as it is), a shade off its own CSS.
            if (palette, mode, part) == ("default", "dark", "card"):
                continue
            if not _same(shown, worn, table, part in ("page", "accent")):
                wrong.append((mode, part, shown, worn))
    assert not wrong, f"{palette}: {wrong}"


def test_every_palette_has_a_card():
    assert len(CARDS) == 25
