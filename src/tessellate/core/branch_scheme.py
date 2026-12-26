"""A map's branch colours made from one colour (L-ui-modernisation-8501).

The same OKLCH steps own-palette.js takes: the colour's hue and its neighbours, and its complement's, at one
lightness, so no branch shouts over another. The lightness is solved for calm's own contract (decision 49): every
colour 4.5:1 under white words and 3:1 as a line on the dark board, so any seed, near white or black too, draws a
map that reads. The server holds it because `/tree` and the thumbnail both take their colours from here (decision 8).
"""

from __future__ import annotations

import math
from functools import lru_cache

#: Degrees round from the seed's hue, in the order the branches claim them: neighbours in the list are far apart.
_TURNS = (0, 180, -40, 140, 40, -140, -80, 100)
#: Between 4.5:1 under white (0.183 at most) and 3:1 on the dark board's card (0.147 at least).
_LUMINANCE = 0.165


def _linear(value: float) -> float:
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _gamma(value: float) -> float:
    return value * 12.92 if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055


def _chroma_and_hue(hex_colour: str) -> tuple[float, float]:
    r, g, b = (_linear(int(hex_colour[at : at + 2], 16) / 255) for at in (1, 3, 5))
    long, mid, short = (
        math.copysign(abs(x) ** (1 / 3), x)
        for x in (
            0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b,
            0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b,
            0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b,
        )
    )
    a = 1.9779984951 * long - 2.428592205 * mid + 0.4505937099 * short
    b2 = 0.0259040371 * long + 0.7827717662 * mid - 0.808675766 * short
    return math.hypot(a, b2), math.atan2(b2, a)


def _linear_rgb(lightness: float, chroma: float, hue: float) -> tuple[float, float, float]:
    a, b = chroma * math.cos(hue), chroma * math.sin(hue)
    long = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    mid = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    short = (lightness - 0.0894841775 * a - 1.291485548 * b) ** 3
    return (
        4.0767416621 * long - 3.3077115913 * mid + 0.2309699292 * short,
        -1.2684380046 * long + 2.6097574011 * mid - 0.3413193965 * short,
        -0.0041960863 * long - 0.7034186147 * mid + 1.707614701 * short,
    )


def _colour(chroma: float, hue: float) -> str:
    """The `#rrggbb` of this hue at the shared luminance, giving up chroma until a screen has it."""
    while True:
        low, high = 0.0, 1.0
        for _ in range(30):
            lightness = (low + high) / 2
            r, g, b = _linear_rgb(lightness, chroma, hue)
            if 0.2126 * r + 0.7152 * g + 0.0722 * b < _LUMINANCE:
                low = lightness
            else:
                high = lightness
        rgb = _linear_rgb(low, chroma, hue)
        if chroma < 0.002 or all(-0.001 < v < 1.001 for v in rgb):
            return "#" + "".join(f"{round(_gamma(min(1.0, max(0.0, v))) * 255):02x}" for v in rgb)
        chroma *= 0.9


@lru_cache(maxsize=64)
def _scheme(seed: str) -> tuple[str, ...]:
    chroma, hue = _chroma_and_hue(seed)
    #: A grey seed still gives eight branches apart; a neon one is held to what the other palettes wear.
    chroma = min(0.14, max(0.09, chroma))
    return tuple(_colour(chroma, hue + math.radians(turn)) for turn in _TURNS)


def scheme_from(seed: str) -> list[str]:
    """Eight branch colours from a `#rrggbb` seed."""
    return list(_scheme(seed))
