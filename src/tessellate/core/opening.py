"""The colours of the opening: everything on screen before the notebook is.

Four things show in turn while the app opens: the launcher's splash
(scripts/splash.ps1), the desktop loading window (launcher_loading.py), the
page's boot splash and the lock screen (`--opening-*`,
frontend/css/00-tokens-shell.css). They stand on one ground, made from one
colour: the hue of the accent last in use, which the app mirrors to `ui_state`
as `opening-hue`. With nothing stored it is the Tessellate mark's indigo.

The ground is the notebook's own charcoal or near white with a trace of that
hue; the mark and the bar are the only colour (owner, 2026-12-22, of a navy
ground: "should the launcher splash be this blue??").

Only the hue is taken. Lightness is fixed per mode and chroma is capped, so a
yellow accent and a navy one give the same contrast (tests/test_opening.py
measures every accent). The CSS states the same recipe with
`oklch(from var(--opening-hue) ...)`; the test holds the two together.

The splash runs before Python can, so the resolved colours are written to
`<data dir>/opening.json` whenever the look is saved and when the loading
window opens.
"""

from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

from tessellate.core.atomic_io import atomic_write_text

#: The mark's own indigo (frontend/favicon.svg `tile`).
MARK_HUE = "#4f6df5"

#: name -> (lightness, most chroma), in oklch.
RECIPE = {
    "dark": {
        "ground": (0.22, 0.002),
        "panel": (0.262, 0.002),
        "track": (0.4, 0.01),
        "bar": (0.76, 0.13),
        "muted": (0.8, 0.01),
        "ink": (0.965, 0.005),
    },
    "light": {
        "ground": (0.965, 0.002),
        "panel": (0.99, 0.001),
        "track": (0.86, 0.008),
        "bar": (0.5, 0.17),
        "muted": (0.44, 0.015),
        "ink": (0.25, 0.01),
    },
}

#: What a tick, a wait and a failure wear; they mean the same in every look.
STATUS = {
    "dark": {"good": "#7fd6a4", "warn": "#f0be72", "bad": "#ffaca6"},
    "light": {"good": "#1c6840", "warn": "#774900", "bad": "#a3232a"},
}

FILE_NAME = "opening.json"


def _channels(hex_colour: str) -> list[float]:
    return [int(hex_colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]


def _oklch(hex_colour: str) -> tuple[float, float]:
    """Chroma and hue (radians) of an sRGB hex."""
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in _channels(hex_colour))
    lo = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    me = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    sh = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    a = 1.9779984951 * lo - 2.4285922050 * me + 0.4505937099 * sh
    b2 = 0.0259040371 * lo + 0.7827717662 * me - 0.8086757660 * sh
    return math.hypot(a, b2), math.atan2(b2, a)


def _hex(lightness: float, chroma: float, hue: float) -> str:
    a, b = chroma * math.cos(hue), chroma * math.sin(hue)
    lo = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    me = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    sh = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    out = "#"
    for value in (
        4.0767416621 * lo - 3.3077115913 * me + 0.2309699292 * sh,
        -1.2684380046 * lo + 2.6097574011 * me - 0.3413193965 * sh,
        -0.0041960863 * lo - 0.7034186147 * me + 1.7076147010 * sh,
    ):
        value = min(1.0, max(0.0, value))
        value = 12.92 * value if value <= 0.0031308 else 1.055 * value ** (1 / 2.4) - 0.055
        out += f"{round(value * 255):02x}"
    return out


def colours(ui_state: dict | None) -> dict:
    """`{"theme", "light", "dark"}` for a saved look. Both modes are resolved,
    since "system" is only known by whoever draws."""
    state = ui_state or {}
    hue = str(state.get("opening-hue") or "")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", hue):
        hue = MARK_HUE
    chroma, angle = _oklch(hue)
    theme = state.get("theme")
    out: dict = {"theme": theme if theme in ("light", "dark") else "system"}
    for mode, recipe in RECIPE.items():
        tones = {name: _hex(light, min(chroma, most), angle) for name, (light, most) in recipe.items()}
        if state.get("contrast") == "on":
            tones["muted"] = tones["ink"]
        out[mode] = {**tones, **STATUS[mode]}
    return out


def saved(data_dir: str | None) -> tuple[dict, dict]:
    """The look mirrored in `data_dir` and its colours. Never raises: a
    cosmetic read must not stop a launch."""
    state: dict = {}
    try:
        from tessellate.core.config import ConfigManager

        state = ConfigManager(data_dir or None).get_preference("ui_state", {}) or {}
    except Exception:  # noqa: BLE001
        state = {}
    return state, colours(state)


def remember(data_dir: str | Path, ui_state: dict | None) -> None:
    """Write the colours where the splash reads them. Best effort."""
    path = Path(data_dir) / FILE_NAME
    text = json.dumps(colours(ui_state), indent=1)
    try:
        if not path.is_file() or path.read_text(encoding="utf-8", errors="replace") != text:
            atomic_write_text(path, text)
    except OSError:
        pass  # the splash then opens in the colours it has


def system_is_dark() -> bool:
    """Whether Windows asks apps for dark; False where it cannot be read."""
    if sys.platform != "win32":
        return False
    try:
        import winreg

        key = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
            return winreg.QueryValueEx(handle, "AppsUseLightTheme")[0] == 0
    except (ImportError, OSError):
        return False


def window_ground(data_dir: str | None) -> str:
    """The one colour a new window paints before its page does."""
    found = saved(data_dir)[1]
    mode = found["theme"]
    if mode == "system":
        mode = "dark" if system_is_dark() else "light"
    return found[mode]["ground"]
