"""Source text: two tables of look rows, one read before first paint; wearing them needs a browser.

Four glass looks, one per kind of glass: Ice (frosted), Smoke (thick), Dew (clear) and Opal (light, pearl rim)."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BOOT = (ROOT / "frontend/js/theme-boot.js").read_text(encoding="utf-8")
SETTINGS = (ROOT / "frontend/js/settings.js").read_text(encoding="utf-8")

LOOKS = {"ice": ("ocean", "70", "24"), "smoke": ("carbon", "100", "14"), "dew": ("sage", "5", "0"), "opal": ("plum", "35", "8")}


@pytest.mark.parametrize("name", sorted(LOOKS))
def test_each_glass_theme_wears_its_kind_before_the_first_paint(name):
    palette, opacity, blur = LOOKS[name]
    for source in (BOOT, SETTINGS[SETTINGS.index("const THEME_PRESETS = {") :]):
        row = source[source.index(f"  {name}: ") :]
        row = row[: row.index("\n  },") if row.startswith(f"  {name}: {{\n") else row.index("\n")]
        for part in (f'palette: "{palette}"', 'glass: "on"', f'"glass-opacity": "{opacity}"', f'"glass-blur": "{blur}"', '"glass-controls": "on"'):
            assert part in row, f"{name}: {part}"


def test_opal_has_a_rim_of_two_hues_by_position():
    css = (ROOT / "frontend/css/glass-material-lazy.css").read_text(encoding="utf-8")
    rule = css[css.index('[data-palette="plum"][data-glass-kind="light"]') :]
    rule = rule[: rule.index("}")]
    assert "inset 1px 1px 0" in rule and "inset -1px -1px 0" in rule and "animation" not in rule
