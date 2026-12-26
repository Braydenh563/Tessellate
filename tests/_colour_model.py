"""The painted colours of every palette, worked out from the stylesheets (L-ui-modernisation-8501).

Reads the token blocks as the cascade would for one palette, mode and glass opacity, then composites the
translucent panes over the page's gradient stops. Checked against the running app by
scratchpad/ui-sweeps/palettecontrast.js."""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

from tests._repo_files import ROOT

CSS_DIR = ROOT / "frontend" / "css"
BASE = (CSS_DIR / "00-tokens-shell.css").read_text(encoding="utf-8")
THEMES = (CSS_DIR / "05-sidebars-themes.css").read_text(encoding="utf-8")
LAZY = (CSS_DIR / "palettes-lazy.css").read_text(encoding="utf-8")


def _strip(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def _without_media(css: str) -> str:
    """The sheet with every `@media` block gone: the model is one plain window."""
    while (at := css.find("@media")) >= 0:
        depth, end = 1, css.index("{", at) + 1
        while depth:
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        css = css[:at] + css[end:]
    return css


def rules(css: str):
    """(selector, {name: value}) for every innermost rule outside `@media`, in file order."""
    for selector, body in re.findall(r"(?:(?<=[{}])|\A)([^{}]+)\{([^{}]*)\}", _without_media(_strip(css))):
        decls = {k: " ".join(v.split()) for k, v in re.findall(r"(--[\w-]+)\s*:\s*([^;]+)", body)}
        if decls:
            yield " ".join(selector.split()), decls


def _matches(selector: str, palette: str, mode: str) -> bool:
    """One plain `:root...` selector against a palette and a mode, glass on, high contrast and page wash off."""
    if selector.startswith(":root:is("):
        inner, rest = selector[len(":root:is("):].split(")", 1)
        return any(_matches(":root" + p.strip() + rest, palette, mode) for p in inner.split(","))
    for neg in re.findall(r":not\(([^()]*)\)", selector):
        if neg == '[data-mode="dark"]' and mode == "dark":
            return False
    plain = re.sub(r":not\([^()]*\)", "", selector)
    attrs = re.findall(r'\[([\w-]+)(?:="([^"]*)")?\]', plain)
    if re.sub(r"\[[^\]]*\]", "", plain) not in (":root", "root"):
        return False
    have = {"data-palette": palette, "data-mode": mode}
    return all(name in have and have[name] == value for name, value in attrs)


def tokens(palette: str, mode: str, extra: str = "") -> dict[str, str]:
    """Every matching rule in cascade order: 00 is layered, so it yields to the palette sheets, whatever its
    specificity; then specificity, then file order (the lazy sheet is adopted, so it is last)."""
    found = []
    for order, css in enumerate((BASE, THEMES, LAZY + extra)):
        for index, (selector, decls) in enumerate(rules(css)):
            for one in re.split(r",(?![^()]*\))", selector):
                one = one.strip()
                if _matches(one, palette, mode):
                    weight = one.count("[") + 1
                    found.append((min(order, 1), weight, order, index, decls))
    out: dict[str, str] = {}
    for *_, decls in sorted(found, key=lambda f: f[:4]):
        out.update(decls)
    return out


def _linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _gamma(c: float) -> float:
    c = min(1.0, max(0.0, c))
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def oklab(rgb) -> tuple:
    r, g, b = (_linear(c) for c in rgb)
    long, medium, short = (
        math.copysign(abs(v) ** (1 / 3), v)
        for v in (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b,
                  0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b,
                  0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b)
    )
    return (0.2104542553 * long + 0.793617785 * medium - 0.0040720468 * short,
            1.9779984951 * long - 2.428592205 * medium + 0.4505937099 * short,
            0.0259040371 * long + 0.7827717662 * medium - 0.808675766 * short)


def from_oklab(L, a, b) -> tuple:
    long = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    medium = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    short = (L - 0.0894841775 * a - 1.291485548 * b) ** 3
    return (_gamma(4.0767416621 * long - 3.3077115913 * medium + 0.2309699292 * short),
            _gamma(-1.2684380046 * long + 2.6097574011 * medium - 0.3413193965 * short),
            _gamma(-0.0041960863 * long - 0.7034186147 * medium + 1.7076147010 * short))


def colour(value: str, table: dict[str, str], glass: float = 1.0) -> tuple:
    """(r, g, b, a), each 0 to 1."""
    value = value.strip()
    var = re.fullmatch(r"var\((--[\w-]+)(?:,\s*(.+))?\)", value)
    if var:
        return colour(table.get(var.group(1), var.group(2) or ""), table, glass)
    if value == "transparent":
        return (0.0, 0.0, 0.0, 0.0)
    if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        return tuple(int(value[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1.0,)
    if re.fullmatch(r"#[0-9a-fA-F]{3}", value):
        return tuple(int(c * 2, 16) / 255 for c in value[1:]) + (1.0,)
    fn = re.fullmatch(r"rgba?\(([^)]*)\)", value)
    if fn:
        parts = [float(p) for p in re.split(r"[,\s/]+", fn.group(1).strip())]
        return tuple(p / 255 for p in parts[:3]) + (parts[3] if len(parts) > 3 else 1.0,)
    mix = re.fullmatch(r"color-mix\(in srgb, (.+) calc\(var\(--glass-opacity\) \* 100%\), transparent\)", value)
    if mix:
        r, g, b, a = colour(mix.group(1), table, glass)
        return (r, g, b, a * glass)
    raise ValueError(f"unreadable colour: {value!r}")


def over(top, bottom) -> tuple:
    a = top[3]
    return tuple(a * t + (1 - a) * u for t, u in zip(top[:3], bottom[:3])) + (1.0,)


def lum(rgb) -> float:
    r, g, b = (_linear(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(x, y) -> float:
    high, low = sorted((lum(x), lum(y)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def stops(page: str) -> list:
    if page.startswith("linear-gradient"):
        return [colour(h, {}) for h in re.findall(r"#[0-9a-fA-F]{6}", page)]
    return [colour(page, {})]


def accent_text(accent, mode: str) -> tuple:
    """`--accent-text`: oklch(from var(--accent) min(l, .45)/max(l, .8) min(c, .16/.12) h), channels clipped."""
    L, a, b = oklab(accent[:3])
    c, h = math.hypot(a, b), math.atan2(b, a)
    L = max(L, 0.8) if mode == "dark" else min(L, 0.45)
    c = min(c, 0.12 if mode == "dark" else 0.16)
    return from_oklab(L, c * math.cos(h), c * math.sin(h)) + (1.0,)


def accent_surface(accent, mode: str) -> tuple:
    """What words on a filled button sit on: the accent, or in light 88% of it with black (in oklab)."""
    if mode == "dark":
        return accent
    L, a, b = oklab(accent[:3])
    return from_oklab(L * 0.88, a * 0.88, b * 0.88) + (1.0,)


def on_accent(mode: str) -> tuple:
    return colour("#0d1017" if mode == "dark" else "#ffffff", {})


def measure(table: dict[str, str], mode: str, glass: float = 1.0) -> dict[str, float]:
    """Every pair a palette is held to, as the worst ratio over the page's stops."""
    def get(name):
        return colour(table[name], table, glass)

    accent = get("--accent")
    pairs: dict[str, list] = {}

    def add(name, fg, bg):
        pairs.setdefault(name, []).append(ratio(over(fg, bg), bg))

    for page in stops(table["--page"]):
        card = over(get("--card"), page)
        grounds = {
            "page": page,
            "card": card,
            "inner": over(get("--inner"), card),
            "input": over(get("--input-bg"), card),
            "modal": over(get("--modal-bg"), page),
            "chip": over(get("--chip-bg"), card),
        }
        for where, ground in grounds.items():
            add(f"ink on {where}", get("--ink"), ground)
            add(f"muted on {where}", get("--muted"), ground)
        soft = over(get("--accent-soft"), card)
        add("accent-text on card", accent_text(accent, mode), card)
        add("accent-text on soft", accent_text(accent, mode), soft)
        surface = accent_surface(accent, mode)
        add("on-accent on accent", on_accent(mode), surface)
        for where in ("page", "card"):
            add(f"accent mark on {where}", accent, grounds[where])
            add(f"control-edge on {where}", get("--control-edge"), grounds[where])
            for state in ("--ok", "--warn", "--error"):
                add(f"{state[2:]} on {where}", get(state), grounds[where])
    return {name: min(values) for name, values in pairs.items()}


def floor(pair: str) -> float:
    return 3.0 if " mark on " in pair or pair.startswith("control-edge") else 4.5


def compare(path: str) -> None:
    """The largest gap between this model and palettecontrast.js's reading of the running app."""
    app = json.loads(Path(path).read_text())
    gaps = []
    for key, pairs in app.items():
        palette, mode = key.split()
        model = measure(tokens(palette, mode), mode)
        gaps += [(abs(model[name] - value) / value, key, name, round(model[name], 2), round(value, 2)) for name, value in pairs.items()]
    gaps.sort(reverse=True)
    print(f"{len(gaps)} pairs over {len(app)} looks; largest gaps (share, look, pair, model, app):")
    for gap in gaps[:6]:
        print(f"  {gap[0]:.1%}", *gap[1:])


if __name__ == "__main__":
    compare(sys.argv[1])
