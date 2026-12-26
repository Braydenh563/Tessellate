"""Source text: the order and markup of the Settings section; laying it out needs a browser.

Settings, Appearance, Glass: the kind is chosen first, from cards of the material itself; the dials sit under Fine tune."""

from __future__ import annotations

import re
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


def test_the_sample_is_a_picture_a_mouse_can_try_and_the_keyboard_passes_by():
    """It was five tab stops that did nothing, one announced as a "Sample tick box"."""
    sample = GLASS[GLASS.rindex("<", 0, _at("glass-sample")) : GLASS.rindex("<", 0, _at("glass-controls-row"))]
    assert 'aria-hidden="true"' in sample[: sample.index(">")]
    controls = re.findall(r"<(?:button|input)[^>]*>", sample)
    assert len(controls) == 5 and all('tabindex="-1"' in control for control in controls), controls


def test_the_sample_card_wears_the_glass_it_shows():
    css = (ROOT / "frontend/css/settings-controls-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index(':not([data-contrast="on"]) .glass-sample > .card.glass-sample-card {') :]
    assert "var(--glass-face)" in rule[: rule.index("}")] and "var(--glass-rim)" in rule[: rule.index("}")]


def test_high_contrast_asks_for_no_blur_in_any_tier():
    rule = MATERIAL[MATERIAL.index(':root[data-contrast="on"][data-contrast] {') :]
    rule = rule[: rule.index("}")]
    for tier in ("--glass-filter", "--glass-filter-float"):
        assert f"{tier}: none" in rule, tier


def test_a_menu_keeps_its_more_below_shade_and_a_fold_is_not_chosen():
    css = (ROOT / "frontend/css/glass-controls-lazy.css").read_text(encoding="utf-8")
    menu = css[css.index("& :where(.action-menu") :]
    assert "background" not in menu[: menu.index("}")]
    assert '[aria-pressed="true"], [aria-expanded="true"])' not in css


def test_the_switchs_bead_is_its_knob_not_its_touch_area():
    """`::before` is the invisible touch area (05-sidebars-themes.css): lit, it drew a stray line over every switch."""
    css = (ROOT / "frontend/css/glass-controls-lazy.css").read_text(encoding="utf-8")
    assert 'input[type="checkbox"])::after' in css and 'input[type="checkbox"]:not(.sr-only))::before' not in css
