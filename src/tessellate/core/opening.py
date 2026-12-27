"""What the opening looks like: everything on screen before the notebook is.

Four things show in turn while the app opens: the launcher's splash
(scripts/splash.ps1), the desktop loading window (launcher_loading.py), the
page's boot splash and the lock screen (frontend/css/blend.css). They draw one
picture, the notebook as tiles, on one ground (owner, 2026-12-27: "can you
redesign the splash with the new style?"). In the first two the tiles are the
progress: they are laid one by one as the steps finish.

The ground is the notebook's own paper. One colour is the person's: the hue of
the accent last in use, which the app mirrors to `ui_state` as `opening-hue`,
on the mark of the running step. With nothing stored it is the Tessellate
mark's indigo. Only the hue is taken. Lightness is fixed per mode and chroma is
capped, so a yellow accent and a navy one give the same contrast
(tests/test_opening.py measures every accent). The CSS states the same recipe
with `oklch(from var(--opening-hue) ...)`; the test holds the two together.

The splash runs before Python can, so the resolved colours are written to
`<data dir>/opening.json` whenever the look is saved and when the loading
window opens. The tiles are the same for everyone, so the splash keeps its own
copy of them, and the test compares the three.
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
        "bar": (0.76, 0.13),
        "muted": (0.8, 0.01),
        "ink": (0.965, 0.005),
    },
    "light": {
        "bar": (0.5, 0.17),
        "muted": (0.44, 0.015),
        "ink": (0.25, 0.01),
    },
}

#: The notebook's paper, the panel the steps stand on, and the outline of a tile not laid yet (blend.css: `--ground`,
#: `--rail-ground` or `--modal-bg`, and `--line` over the ground).
PAPER = {
    "dark": {"ground": "#1c1d1f", "panel": "#242527", "line": "#37383a"},
    "light": {"ground": "#ffffff", "panel": "#f0f1f2", "line": "#e1e2e2"},
}

#: What a tick, a wait and a failure wear; they mean the same in every look.
STATUS = {
    "dark": {"good": "#7fd6a4", "warn": "#f0be72", "bad": "#ffaca6"},
    "light": {"good": "#1c6840", "warn": "#774900", "bad": "#a3232a"},
}

FILE_NAME = "opening.json"

#: The notebook as tiles, as `#open-tiles` in frontend/index.html draws it: a cell is half a tile across and a row down.
#: A letter is a tile: a to g the seven subjects' old notes, h to n their newer ones, o to u the newest.
TILES = (
    "....a.b.i.i.b.b.......",
    "...o.a.b.p.p.b.c.c....",
    "h.h.a.a.b.b.b.c.c.q.j.",
    ".a.a.a.e.e.e.e.c.q.j..",
    "d.d.d.e.s.l.l.e.c.c.c.",
    ".k.d.d.e.l.e.e.f.f.f.f",
    "..r.k.e.s.s.e.f.m.t.f.",
    "...d.d.e.g.g.g.f.m....",
    "......g.g.n.g.g.......",
    "...........u..........",
)
#: The drawing's size, where its first cell's centre is, and how far apart cells and rows are.
ART = (260.9, 203.5)
FIRST = (12.3, 14.05)
STEP = (11.257, 19.5)
#: A tile from its own centre.
TILE = ((0, -12.35), (10.7, -6.15), (10.7, 6.15), (0, 12.35), (-10.7, 6.15), (-10.7, -6.15))
#: The seven subjects' hues, and (lightness, chroma) of the newest and the oldest tile of each.
SUBJECTS = (255, 28, 163, 305, 350, 62, 230)
SHADES = {"dark": ((0.56, 0.1), (0.375, 0.054)), "light": ((0.78, 0.1), (0.912, 0.048))}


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


def tiles() -> list[tuple[float, float, int]]:
    """Every tile in the order it is laid: its centre, and which of `tile_colours` it wears. A subject at a time, and
    in it the oldest notes first."""
    cells = [
        (ord(letter) - ord("a"), row, column)
        for row, line in enumerate(TILES)
        for column, letter in enumerate(line)
        if letter != "."
    ]
    cells.sort(key=lambda cell: (cell[0] % len(SUBJECTS), cell[0] // len(SUBJECTS), cell[1], cell[2]))
    return [(round(FIRST[0] + column * STEP[0], 1), round(FIRST[1] + row * STEP[1], 2), kind) for kind, row, column in cells]


def tile_colours(mode: str) -> list[str]:
    """The colour of each letter of `TILES`, a first."""
    (new_l, new_c), (old_l, old_c) = SHADES[mode]
    # The newer ones: 46% of the way from the oldest to the newest, as blend.css mixes them.
    middle = (old_l + 0.46 * (new_l - old_l), old_c + 0.46 * (new_c - old_c))
    return [_hex(*shade, math.radians(hue)) for shade in ((old_l, old_c), middle, (new_l, new_c)) for hue in SUBJECTS]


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
        out[mode] = {**PAPER[mode], **tones, **STATUS[mode]}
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
