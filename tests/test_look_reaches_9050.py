"""Source text: which rules leave three looks alone and read tokens is a property of the sheet, with no browser here.

A look reaches everything (owner, 2026-12-26): the selection, caret, scrollbar, code colour and the constellation's
greys take the look's own hue, from tokens it already has. Quiet, Paper and Mono stay as they were (compared pixel by
pixel in the running app when this landed)."""

import json
import re
import shutil
import subprocess

import pytest
from tests._colour_model import colour, over, ratio, tokens
from tests._repo_files import ROOT
from tests.test_palette_contrast_8501 import PALETTES

JS = ROOT / "frontend" / "js"
SHEET = ROOT / "frontend" / "css" / "05-sidebars-themes.css"
PINNED = ("utilitarian", "paper", "mono")


def _css() -> str:
    """The reach rules alone: the sheet holds the looks' own rules before them."""
    return re.sub(r"/\*.*?\*/", "", SHEET.read_text(encoding="utf-8").split("/* A look reaches everything", 1)[1].split("*/", 1)[1], flags=re.S)


def test_every_rule_leaves_quiet_paper_and_mono_alone():
    selectors = [s.strip() for s in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{", _css())]
    assert len(selectors) == 2
    for selector in selectors:
        for look in PINNED:
            assert f'[data-palette="{look}"]' in selector.split(":not(", 1)[1], (selector, look)


def test_the_colours_come_from_the_looks_own_tokens():
    css = _css()
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsl", css), "a colour typed here would be a second source"
    for part in ("caret-color: var(--accent-text)", "scrollbar-color:", "--syntax-keyword: var(--accent-text)", "::selection"):
        assert part in css


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_words_over_the_selection_read_in_every_look(mode):
    share = int(re.search(r"background-color: color-mix\(in srgb, var\(--accent\) (\d+)%", _css()).group(1)) / 100
    low = {}
    for palette in PALETTES:
        if palette in PINNED:
            continue
        table = tokens(palette, mode)
        under = over(colour(table["--card"], table), colour("#ffffff" if mode == "light" else "#000000", table))
        chosen = over((*colour(table["--accent"], table)[:3], share), under)
        for name in ("--ink", "--muted"):
            if ratio(colour(table[name], table), chosen) < 4.5:
                low[(palette, name)] = round(ratio(colour(table[name], table), chosen), 2)
    assert not low


def test_it_is_there_at_boot_and_never_lands_later():
    """It inherits from the root, so arriving after boot it restyled the whole page (95 ms at 4x CPU)."""
    assert "05-sidebars-themes.css" in (ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    assert 'lookReach: ["/js/look-reach.js"]' in (JS / "lazy-entries.js").read_text(encoding="utf-8")
    assert "lookReach" not in (JS / "ai-tools.js").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_constellations_greys_take_the_looks_hue():
    """The painting code is run: a grey star (no category) under four looks."""
    sky = (JS / "dash-art-sky.js").read_text(encoding="utf-8")
    parts = [re.search(rf"^  {start}.*?^  {end}$", sky, re.S | re.M).group(0) for start, end in (("const artCss = ", "};"), (r"function tint\(\)", "}"))]
    script = "\n".join(
        ["const ART_CSS = new Map(); const root = { dataset: {} }; const document = { documentElement: root };",
         "const currentAccentHex = () => '#55691c'; const emblemHsl = () => [75, 0.6, 0.26];", *parts,
         "const out = {}; for (const look of [undefined, 'moss', 'utilitarian', 'paper']) {",
         "  root.dataset.palette = look; tint(); out[look || 'default'] = artCss(-220, 60, 50, 1); }",
         "out.category = artCss(120, 60, 50, 1); console.log(JSON.stringify(out));"])
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out["moss"] == out["default"] == "hsla(75, 28%, 50%, 1)"
    assert out["utilitarian"] == out["paper"] == "hsla(220, 8%, 50%, 1)"
    assert out["category"] == "hsla(120, 60%, 50%, 1)", "a category keeps the colour chosen for it"
    assert "tint();" in sky[sky.index("function layout("):]
