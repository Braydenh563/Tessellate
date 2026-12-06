"""Source text: this test reads the palette CSS as text, because the rule it keeps is which selectors mix each solid colour by --glass-opacity, measured elsewhere in a browser.

The Glass opacity slider must reach the solid palettes (owner, 2026-12-01).

Quiet utilitarian, Paper and Mono set `--card`, `--inner` and `--input-bg` to solid colours, so the slider's
`--glass-opacity` was read by nothing: every panel's alpha was 1 at 5% and at 100% (measured, glassnum.js). Each solid
palette now has a glass-on rule that mixes its own solid toward clear by the slider.
"""

import re
from pathlib import Path

CSS = (Path(__file__).resolve().parent.parent / "frontend/css/05-sidebars-themes.css").read_text()
SOLID = re.findall(r'^:root\[data-palette="(\w+)"\](\[data-mode="dark"\])? \{\n  --page:[^}]*?--card: (#[0-9a-f]{6});', CSS, re.M | re.S)


def test_every_solid_palette_has_a_glass_opacity_rule_in_both_modes():
    assert {name for name, _, _ in SOLID} == {"utilitarian", "paper", "mono"}
    for name, dark, solid in SOLID:
        selector = f':root[data-palette="{name}"]{dark}:not([data-glass="off"]):not([data-contrast="on"]) {{'
        assert selector in CSS, selector
        body = CSS.split(selector, 1)[1].split("}", 1)[0]
        assert f"--card: color-mix(in srgb, {solid} calc(var(--glass-opacity) * 100%), transparent);" in body
        assert "--inner: color-mix(" in body and "--input-bg: color-mix(" in body
