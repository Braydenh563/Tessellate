"""Source text: the order and markup of the Settings section; laying it out needs a browser.

Settings, Appearance, Glass: the kind is chosen first, from cards of the material itself; the dials sit under Fine tune."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "frontend/surfaces/settings.html").read_text(encoding="utf-8")
GLASS = HTML[HTML.index('data-fold-key="appearance-glass">') : HTML.index('data-fold-key="appearance-effects">')]
MATERIAL = (ROOT / "frontend/css/glass-material-lazy.css").read_text(encoding="utf-8")


def _at(element_id: str) -> int:
    assert GLASS.count(f'id="{element_id}"') == 1, element_id
    return GLASS.index(f'id="{element_id}"')


def test_the_kind_comes_first_and_every_dial_is_under_fine_tune():
    order = [_at(i) for i in ("glass-row", "glass-look-row", "glass-sample", "glass-controls-row", "glass-fine")]
    assert order == sorted(order)
    fine = GLASS[_at("glass-fine") : GLASS.index("</details>", _at("glass-fine"))]
    for row in ("glass-opacity-row", "glass-blur-row", "glass-sheen-strength-row", "glass-bg-row"):
        assert f'id="{row}"' in fine, row
    assert "Fine tune" in fine and "Glass controls" in GLASS


def test_each_card_shows_its_material_with_words_and_a_button():
    for kind in ("thick", "frosted", "light", "clear"):
        card = GLASS[GLASS.index(f'data-glass-look="{kind}"') :]
        card = card[: card.index("</button>")]
        assert f'class="glass-demo" data-glass-kind="{kind}"' in card and "glass-demo-line" in card and "glass-demo-btn" in card
    for kind in ("frosted", "light", "clear"):
        assert f'.glass-demo[data-glass-kind="{kind}"]' in MATERIAL, kind


def test_the_sample_has_real_controls_that_can_be_tried():
    sample = GLASS[_at("glass-sample") : _at("glass-controls-row")]
    assert 'aria-hidden="true" id' not in sample and 'role="tablist"' in sample and "<button" in sample and 'type="checkbox"' in sample
