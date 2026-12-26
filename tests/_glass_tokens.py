"""The glass material read from the CSS itself: the tokens a kind of glass sets, in a mode, worked out to colours.

A small reader for what `00-tokens-shell.css` and `glass-material-lazy.css` write (`var()`, `color-mix(in srgb, ...)`
with a `calc(N% * var(--glass-opacity))`, `blur()`), so the kinds can be composed over a ground and measured without a
browser. The browser's own figures are in the sweep named in each test."""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

CSS = Path("frontend/css")
KINDS = {"thick": (1.0, 14), "frosted": (0.7, 24), "light": (0.35, 8), "clear": (0.05, 0)}
GATE = ':root:not([data-glass="off"]):not([data-contrast="on"])'


def _strip(text):
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


@lru_cache
def _rules():
    out = []
    shell = _strip((CSS / "00-tokens-shell.css").read_text(encoding="utf-8"))
    for selector in (":root", ':root[data-mode="dark"]'):
        for block in re.findall(r"(?m)^" + re.escape(selector) + r" \{\n(.*?)^\}", shell, re.S):
            out.append((selector, block))
    material = _strip((CSS / "glass-material-lazy.css").read_text(encoding="utf-8"))
    out += re.findall(r'(?m)^(:root(?:\[data-[a-z-]+="[a-z]+"\])*(?::not\([^)]*\))*)(?:,\n\.[^{}]*?|,\n:root[^{}]*?\.glass-demo[^{}]*?)? \{\n(.*?)^\}', material, re.S)
    return out


def tokens(kind: str, mode: str, opacity: float | None = None, blur: float | None = None) -> dict:
    """Every custom property the root holds under this kind and mode, later and more specific rules winning."""
    applies = []
    for order, (selector, block) in enumerate(_rules()):
        attrs = dict(re.findall(r'(?<!\()\[data-([a-z-]+)="([a-z]+)"\]', re.sub(r":not\([^)]*\)", "", selector)))
        if attrs.keys() - {"mode", "glass-kind"}:  # one palette's or one scene's own; this is the kind anywhere else
            continue
        if attrs.get("mode", mode) != mode or attrs.get("glass-kind", kind) != kind:
            continue
        specificity = selector.count("[")
        applies.append((specificity, order, block))
    props = {}
    for _s, _o, block in sorted(applies, key=lambda a: a[:2]):
        for decl in _split(block, ";"):
            name, colon, value = decl.partition(":")
            if colon and name.strip().startswith("--"):
                props[name.strip()] = " ".join(value.split())
    body = re.search(r"\) body \{(.*?)^\}", _strip((CSS / "glass-material-lazy.css").read_text(encoding="utf-8")), re.S | re.M)
    props["--card-on-body"] = re.search(r"--card: ([^;]+);", body.group(1)).group(1)
    props["--glass-opacity"] = str(KINDS[kind][0] if opacity is None else opacity)
    props["--glass-blur"] = f"{KINDS[kind][1] if blur is None else blur}px"
    return props


def _split(text, at=","):
    parts, depth, quoted, last = [], 0, False, 0
    for i, ch in enumerate(text):
        quoted ^= ch == '"'
        depth += 0 if quoted else {"(": 1, ")": -1}.get(ch, 0)
        if ch == at and not depth and not quoted:
            parts.append(text[last:i])
            last = i + 1
    parts.append(text[last:])
    return [p.strip() for p in parts]


def expand(value: str, props: dict) -> str:
    """`var()` replaced by what it names."""
    while "var(" in value:
        value = re.sub(r"var\((--[\w-]+)\)", lambda m: props[m.group(1)], value)
    return value


def number(text: str) -> float:
    """A percentage or a `calc` (factors, differences, `min`), as a fraction."""
    expr = re.sub(r"([\d.]+)%", r"(\1 / 100)", text).replace("calc", "")
    assert re.fullmatch(r"(?:min|max|[\d.\s()*/+,-])+", expr), text
    return eval(expr, {"__builtins__": {}, "min": min, "max": max})  # noqa: S307 - digits and operators only, checked above


def colour(value: str, props: dict) -> tuple:
    """(r, g, b, a), 0 to 255 and 0 to 1."""
    value = expand(value.strip(), props).strip()
    if value == "transparent":
        return (0, 0, 0, 0.0)
    if value == "white":
        return (255, 255, 255, 1.0)
    if value.startswith("#"):
        return (*(int(value[i : i + 2], 16) for i in (1, 3, 5)), 1.0)
    if value.startswith("rgb"):
        n = [float(x) for x in re.findall(r"[\d.]+", value)]
        return (n[0], n[1], n[2], n[3] if len(n) > 3 else 1.0)
    assert value.startswith("color-mix(in srgb,"), value
    _space, first, second = _split(value[len("color-mix(") : -1])

    def part(text):
        #: The share is the last top-level word, when it is one.
        words = _split(text, " ")
        if len(words) > 1 and (words[-1].startswith("calc(") or words[-1].endswith("%")):
            return colour(" ".join(words[:-1]), props), number(words[-1])
        return colour(text, props), None

    (a, p), (b, q) = part(first), part(second)
    if p is None and q is None:
        p = q = 0.5
    elif p is None:
        p = 1 - q
    elif q is None:
        q = 1 - p
    total = p + q
    scale = min(total, 1.0)
    p, q = p / total, q / total
    alpha = a[3] * p + b[3] * q
    rgb = tuple((a[i] * a[3] * p + b[i] * b[3] * q) / alpha if alpha else 0 for i in range(3))
    return (*rgb, alpha * scale)


def filter_of(props: dict) -> tuple:
    """(blur px, saturation, brightness) of the pane's filter."""
    value = expand(props["--glass-filter"], props)
    if value == "none":
        return (0.0, 1.0, 1.0)
    blur = re.search(r"blur\((calc\([^)]*\)|[\d.]+px)\)", value).group(1)
    blur = blur.replace("calc(", "").replace(")", "").replace("px", "")
    radius = 1.0
    for f in blur.split("*"):
        radius *= float(f)
    sat = re.search(r"saturate\(([\d.]+)%\)", value)
    bright = re.search(r"brightness\(([\d.]+)\)", value)
    return (radius, float(sat.group(1)) / 100 if sat else 1.0, float(bright.group(1)) if bright else 1.0)
