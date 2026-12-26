"""Source text: the palette is CSS custom properties; the card and the note are literals.

L-ui-modernisation-8350: Midnight loses its gold as Parchment did (test_parchment_no_gold_6503.py): a pale
moonlight accent, and words that promise none. Contrast is test_palette_contrast_8501.py's."""

import colorsys

import pytest
from tests._colour_model import THEMES, colour, tokens
from tests._repo_files import ROOT

SETTINGS = (ROOT / "frontend" / "js" / "settings.js").read_text(encoding="utf-8")
CARD = SETTINGS[SETTINGS.index('id: "midnight",') :]
CARD = CARD[: CARD.index("\n  },")]


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_the_accent_is_moonlight_not_gold(mode):
    table = tokens("midnight", mode)
    for name in ("--accent", "--blob-a", "--accent-soft"):
        hue, _, saturation = colorsys.rgb_to_hls(*colour(table[name], table)[:3])
        assert not (20 <= hue * 360 <= 65 and saturation > 0.3), f"{name} {table[name]} is a gold"
    assert f'accent: "{table["--accent"]}"' in CARD.split(f"{mode}: {{")[1].split("}")[0]


def test_the_words_promise_no_gold():
    assert "gold" not in CARD.lower()
    assert "gold" not in THEMES[THEMES.index("/* --- Midnight") : THEMES.index("/* --- Rosewood")].lower()
