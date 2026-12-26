"""Source text: what a kind looks like is computed CSS values, read from the sheet; the painted sweeps need a browser.

The four kinds of glass can be told apart with their labels hidden (docs/DESIGN.md, Glass; L-ui-modernisation-6555).

The owner, 2026-12-26: "the glass themes around the place ... how heavy it is and how it looks etc are still off".
Each kind is composed here from the CSS tokens over one colourful ground, in light and dark. In Chromium the same
pairs differ by 19 to 70 of 255 (sweep glass-9051, 2026-12-26), where Thick and Frosted read as one before."""

from __future__ import annotations

import itertools
import re
from pathlib import Path

import numpy as np
import pytest

from tests._glass_tokens import KINDS, colour, filter_of, tokens

FLOOR = 10.0
STRIPES = [(224, 69, 43), (242, 193, 78), (47, 158, 116), (59, 91, 219), (27, 31, 46), (255, 255, 255)]


def _ground():
    xs = np.arange(480)
    band = (xs // 28) % len(STRIPES)
    return np.array(STRIPES, float)[band]


def _blur(row, radius):
    if radius < 1:
        return row
    kernel = np.exp(-0.5 * (np.arange(-int(2 * radius), int(2 * radius) + 1) / radius) ** 2)
    pad = len(kernel) // 2
    wide = np.pad(row, ((pad, pad), (0, 0)), mode="edge")
    return np.stack([np.convolve(wide[:, c], kernel / kernel.sum(), "valid") for c in range(3)], 1)


def pane(kind, mode):
    props = tokens(kind, mode)
    radius, sat, bright = filter_of(props)
    under = _blur(_ground(), radius)
    grey = under @ np.array([0.2126, 0.7152, 0.0722])
    under = np.clip((grey[:, None] + (under - grey[:, None]) * sat) * bright, 0, 255)
    *rgb, alpha = colour(props["--pane-fill"], props)
    return under * (1 - alpha) + np.array(rgb) * alpha


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_every_pair_of_kinds_is_apart_over_the_same_ground(mode):
    panes = {kind: pane(kind, mode) for kind in KINDS}
    near = {f"{a}/{b}": round(float(np.abs(panes[a] - panes[b]).mean()), 1) for a, b in itertools.combinations(KINDS, 2)}
    assert min(near.values()) >= FLOOR, near


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_each_kind_has_the_mark_it_is_named_for(mode):
    made = {kind: tokens(kind, mode) for kind in KINDS}
    blur = {kind: filter_of(props)[0] for kind, props in made.items()}
    assert blur["clear"] == 0 and blur["frosted"] == max(blur.values()), blur
    material = Path("frontend/css/glass-material-lazy.css").read_text(encoding="utf-8")
    for grain in (m.start() for m in re.finditer("data:image/svg", material)):
        assert 'data-glass-kind="frosted"' in material[material.rindex("*/", 0, grain) if material.rfind("*/", 0, grain) > material.rfind("}", 0, grain) else material.rindex("}", 0, grain) : grain]
    #: Thick: light pooled along the top and a 2px shade under the lower edge.
    assert "inset 0 -2px 0" in made["thick"]["--glass-rim"] and "linear-gradient(light-dark(rgba(255, 255, 255, 0.48)" in made["thick"]["--glass-face"]
    #: A blurred inner shadow is painted again over a panel's whole height on every scroll.
    for kind in KINDS:
        assert not re.search(r"inset( -?[\d.]+(px)?){2} [1-9]", made[kind]["--glass-rim"]), kind
    #: Clear: a lens rim, lit upper left and dark lower right.
    assert "inset 1.5px 1.5px" in made["clear"]["--glass-rim"]
    assert ("inset -2px -2px" if mode == "light" else "inset -1.5px -1.5px") in made["clear"]["--glass-rim"]
    assert filter_of(made["light"])[1] > max(filter_of(made[k])[1] for k in ("thick", "frosted"))


def test_a_persons_own_dials_still_scale_a_kind():
    for kind in ("thick", "frosted"):
        full, low = tokens(kind, "light"), tokens(kind, "light", opacity=0.3)
        assert colour(low["--pane-fill"], low)[3] < colour(full["--pane-fill"], full)[3]


def test_the_grain_is_texture_not_a_tint_and_reaches_every_pane():
    """A grey wash at a quarter strength made the side columns warm grey beside a navy list (owner's shots, 9051): the
    grain is faint, in sRGB, and no pseudo-element sits inside `:is()`, where Chromium drops it."""
    css = Path("frontend/css/glass-material-lazy.css").read_text(encoding="utf-8")
    assert "color-interpolation-filters='sRGB'" in css
    matrix = [float(v) for v in re.search(r"feColorMatrix values='([^']+)'", css).group(1).split()]
    assert matrix[-5:-1] == [0, 0, 0, 0] and matrix[-1] <= 0.1, matrix
    assert not re.findall(r":is\([^{}]*::(?:before|after)", re.sub(r"/\*.*?\*/", "", css, flags=re.S))
    assert "#tab-notes #browse::before" in css


#: The darkest and brightest a background scene paints, per mode, in grey levels: all thirty styles, 1st and 99th
#: percentile of the painted page with the app hidden (art-lum sweep, 2026-12-26).
ART = {"light": (120, 242), "dark": (18, 100)}


def _lum(rgb):
    c = np.asarray(rgb, float) / 255
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(c @ np.array([0.2126, 0.7152, 0.0722]))


def _ratio(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def _nearest(opacity, blur):
    return min(KINDS, key=lambda k: np.hypot(opacity - KINDS[k][0], (blur - KINDS[k][1]) / 30))


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_words_hold_at_every_dial_over_the_brightest_and_darkest_art(mode):
    """L-ui-modernisation-6559: at the lowest glass the page showed through the words. A thin kind gives its quiet
    text nearly the full ink (`--muted-theme`), so both texts hold 4.5:1 on the pane at every dial."""
    worst = {}
    for opacity in np.linspace(0, 1, 11):
        for blur in (0, 8, 14, 24, 30):
            kind = _nearest(opacity, blur)
            props = tokens(kind, mode, opacity=round(float(opacity), 2), blur=blur)
            _radius, _sat, bright = filter_of(props)
            *fill, alpha = colour(props["--card-on-body"], props)
            for level in ART[mode]:
                pane = min(level * bright, 255) * (1 - alpha) + np.array(fill) * alpha
                for name in ("--ink", "--muted-theme"):
                    text = colour(props.get(name, props["--muted"]), props)[:3]
                    got = _ratio(text, pane)
                    if got < worst.get(name, (99,))[0]:
                        worst[name] = (round(got, 2), kind, round(float(opacity), 1), blur, level)
    assert all(v[0] >= 4.5 for v in worst.values()), worst


def test_settings_keeps_a_ground_under_its_words_in_light() -> None:
    """At the clearest dial its labels read 3.4:1 over the page's own words; 30% white under the 8% floor holds them."""
    css = (Path(__file__).resolve().parent.parent / "frontend/css/settings-controls-lazy.css").read_text(encoding="utf-8")
    assert "light-dark(color-mix(in srgb, var(--modal-bg-opaque) 30%, transparent), transparent)" in css


def test_a_paler_frosted_pane_keeps_its_grain():
    """Source text: the cascade is the browser's. A `background` shorthand on the list's pane took the grain off in the
    dark, so one page showed two glasses; it says the face again."""
    bars = Path("frontend/css/glass-bars-lazy.css").read_text(encoding="utf-8")
    start = bars.index('&[data-mode="dark"][data-glass-frost="on"] #tab-notes #browse::before')
    rule = bars[start : bars.index("}", start)]
    assert rule.index("background:") < rule.index("background-image: var(--glass-face)")


def test_the_dashboards_greeting_and_tiles_wear_the_kind():
    """Source text: they painted one edge of their own in every kind, so the first page showed a fifth glass."""
    css = Path("frontend/css/glass-material-lazy.css").read_text(encoding="utf-8")
    for pane in (".dash-head", ".quick-link"):
        rule = css[css.index(f"{pane} {{") :]
        rule = rule[: rule.index("}")]
        assert "var(--glass-face)" in rule and "var(--glass-rim)" in rule, pane
