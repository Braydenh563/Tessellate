"""What a figure's kind, costume and hands make of it on the desktop: its rides, its trick, its walk and its habits (L-general-8500).

The app decides all of it (`frontend/js/companion-rides.js`, `avatars-micro.js`, `avatars-acts.js`) and `scripts/render_desk_life.js`
writes those tables and their pictures to `frontend/img/desk/life/`, so nothing is typed twice. The app window says what the figure is
(`capture.FIGURE_JS`, its `life`); a `Life` is that figure's row of every table. An engine without one (`Engine.life` is None) does as it
did before. A missing or broken file is an empty table: no rides, no trick, no leaning.

Pure but for the two drawings at the end, which import Pillow when used. The engine passes its own seeded `rng`.
"""

from __future__ import annotations

import json
import random
from functools import lru_cache
from typing import Any

from . import catalogue
from . import sprites as sp

#: The act's name in `behaviour.ACTIVITIES`; the mind picks it only for a figure that has a `Life`.
TRICK = "trick"
#: The trick's weight, in shares of the mean act's (some eighty of them, a dozen an hour): about once an hour, more for a figure that leans on it.
TRICK_WEIGHT = 4.5
#: A mode's weight in `travel.pick_mode`: as likely as a cloud on a long way, a rare treat on a short one.
RIDE_LONG, RIDE_SHORT = 5.0, 0.7
#: The figure's box in the app: 64 by 92, its feet at 87; a drawn one is about 84 from crown to sole.
FEET, TALL, WIDE = 87.0, 84.0, 64.0
#: How much of its own kind it has: the walk's pace by its step.
PACE = {"plod": 0.72, "scamper": 1.28, "prowl": 0.9, "waddle": 0.88}
#: How far a waddle rocks to each side, as the desk's lean.
WADDLE = 0.055
#: What a mood shows of itself in passing (`faces.EXPRESSIONS`), beside what the day makes of it.
MOOD_FACES = {
    "sly": ("smirk", 1.6), "evil": ("smirk", 1.8), "cool": ("smirk", 1.4), "love": ("love", 1.6), "cute": ("shy", 1.6), "uwu": ("shy", 1.8), "sad": ("sad", 1.8),
    "nervous": ("worried", 1.2), "confused": ("confused", 1.4), "angry": ("miffed", 1.4), "unimpressed": ("miffed", 1.6), "excited": ("joy", 1.2), "laughing": ("laughing", 1.2),
    "serious": ("focus", 1.6), "sleepy": ("sleepy", 2.2), "happy": ("smile", 1.6), "starstruck": ("surprised", 1.0), "sick": ("sleepy", 1.8),
}
#: `off` holds the switches the person turned off under What it does on its own: "ride", "trick" or both in one word.
READING = ("costume", "animal", "hand", "mood", "off")

Track = list[list[float]]


@lru_cache(maxsize=1)
def tables() -> dict[str, Any]:
    try:
        doc = json.loads((sp.frames_dir() / "life" / "life.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


@lru_cache(maxsize=1)
def _desk_acts() -> dict[str, tuple[str, ...]]:
    """An app act's name to the desk's for the same thing, from the shared catalogue."""
    out: dict[str, tuple[str, ...]] = {}
    for e in catalogue.entries():
        there = [n[5:] for n in (e.get("app") or {}).get("names", []) if n.startswith("acts:")]
        here = tuple(n[5:] for n in (e.get("desk") or {}).get("names", []) if n.startswith("acts:"))
        for name in there:
            out[name] = here
    return out


def clean(reading: Any) -> dict[str, str]:
    """The app window's answer, or a saved one, as short plain words and nothing else."""
    if not isinstance(reading, dict):
        return {}
    kept = {k: reading.get(k) for k in READING}
    return {k: v for k, v in kept.items() if isinstance(v, str) and v.isalnum() and len(v) <= 40}


def along(track: Track, u: float) -> list[float]:
    """The values of a track (rows of `[at, ...]`) at `u`, eased between its rows."""
    if u <= track[0][0]:
        return track[0][1:]
    for a, b in zip(track, track[1:]):
        if u <= b[0]:
            f = (u - a[0]) / max(1e-6, b[0] - a[0])
            f = f * f * (3.0 - 2.0 * f)
            return [x + (y - x) * f for x, y in zip(a[1:], b[1:])]
    return track[-1][1:]


def _first(table: dict[str, Any], by: tuple[tuple[str, str], ...]) -> Any:
    """The first of a figure's own words (its costume, then its kind, then what it holds) that a table has a row for."""
    return next((row for group, name in by if (row := table.get(group, {}).get(name))), None)


def _leans(table: dict[str, Any], kind: str, costume: str) -> dict[str, float]:
    """How much likelier each desk act is for this kind in this costume, the two multiplied."""
    leans: dict[str, float] = {}
    for group, name in (("kind", kind), ("costume", costume)):
        for act, times in table.get(group, {}).get(name, {}).items():
            for desk in _desk_acts().get(act, ()):
                leans[desk] = leans.get(desk, 1.0) * float(times)
    return leans


class Life:
    """One figure's share of the tables. `reading` is `clean`ed; Atlas has none and keeps to what suits it."""

    def __init__(self, reading: Any = None, atlas: bool = False) -> None:
        t = tables()
        r = clean(reading)
        off = r.get("off", "")
        if atlas:
            r = {}  # a stand-in while your companion is drawn is still Atlas
        self.atlas = atlas
        self.mood = r.get("mood", "")
        kind, costume, hand = r.get("animal", ""), r.get("costume", ""), r.get("hand", "")
        self._rides = {} if "ride" in off else t.get("rides", {})
        self._any = t.get("any", [])
        by = (("costume", costume), ("kind", kind), ("hand", hand))
        self.own = t.get("atlas", []) if atlas else _first(t.get("own", {}), by) or []
        self.step = "" if atlas else next((s for s, kinds in t.get("steps", {}).items() if kind in kinds), "")
        self.trick = None if atlas or TRICK in off else _first(t.get("tricks", {}), by) or t.get("plain")
        self.leans = _leans(t.get("leans", {}), kind, costume)

    # --- getting about ---------------------------------------------------------------

    def ride_for(self, rng: random.Random, level: bool, last: str = "") -> str:
        """Which ride, for a way that is `level` or not: its own seven times in ten, never the last one; "" for none."""
        fits = [n for n in self._rides if n != last and (level or self._rides[n]["on"] == "air")]
        mine = [n for n in self.own if n in fits]
        pool = mine if mine and (self.atlas or rng.random() < 0.7) else [n for n in self._any if n in fits and not self.atlas] or mine
        return rng.choice(pool) if pool else ""

    def ride(self, name: str) -> dict[str, Any]:
        return self._rides.get(name) or {"on": "air", "quick": False, "sit": False}

    def ride_weight(self, long_leg: bool) -> float:
        return (RIDE_LONG if long_leg else RIDE_SHORT) if self._rides else 0.0

    @property
    def pace(self) -> float:
        return PACE.get(self.step, 1.0)

    @property
    def trick_name(self) -> str:
        """What the menus call its trick ("Call lightning"); "" for none."""
        return self.trick[6] if self.trick else ""

    # --- what it does ----------------------------------------------------------------

    def lean(self, table: list[tuple[str, float]], where: str = "") -> list[tuple[str, float]]:
        """The mind's weights with the figure's own habits on them, and its trick among them (feet on the ground only)."""
        out = [(n, w * self.leans.get(n, 1.0)) for n, w in table if n != TRICK]
        if self.trick and any(n == TRICK for n, _w in table) and where != "perch":
            mean = sum(w for _n, w in out) / max(1, len(out))
            out.append((TRICK, mean * TRICK_WEIGHT * self.leans.get(TRICK, 1.0)))
        return out

    def body(self, u: float) -> list[float]:
        """The body's part of the trick at `u`: `[wide, tall, lean, up (shares of its height), solid]`."""
        track = tables().get("bodies", {}).get(self.trick[4]) if self.trick else None
        return along(track, u) if track else [1.0, 1.0, 0.0, 0.0, 1.0]

    def prop(self, phase: int) -> tuple[str, int, int] | None:
        """The trick's picture for `Output.prop`: its whole row in the name, so the layer cache tells two apart."""
        if not self.trick:
            return None
        glyph, colour, start, move, _body, n, _name = self.trick
        return f"{TRICK}:{glyph}:{colour}:{start}:{move}{n}", phase, 3

    def face(self) -> tuple[str, float] | None:
        return MOOD_FACES.get(self.mood)


def of(look: str, saved: Any) -> Life | None:
    """The `Life` of the look being shown: Atlas's own, or your companion's from what was `saved` of it (`{"look", "is"}`); one with
    nothing saved, or saved of another figure, is a plain one. None when the tables are not there."""
    if not tables():
        return None
    said = saved.get("is") if isinstance(saved, dict) and saved.get("look") == look else None
    return Life(said, atlas=look in sp.LOOKS)


# --- drawing ---------------------------------------------------------------------------------


@lru_cache(maxsize=48)
def _picture(name: str) -> Any:
    from PIL import Image

    path = sp.frames_dir() / "life" / f"{name}.png"
    if not path.is_file():
        return None
    with Image.open(path) as im:
        return im.convert("RGBA")


@lru_cache(maxsize=64)
def _glyph(name: str, colour: str, px: int) -> Any:
    """A glyph in its colour at `px`: the picture is white with a grey edge, so the colour is a multiply."""
    from PIL import Image, ImageChops, ImageColor

    base = _picture(f"glyph_{name}")
    if base is None:
        return None
    tint = Image.new("RGBA", base.size, (*ImageColor.getrgb(colour)[:3], 255))
    return ImageChops.multiply(base, tint).resize((px, px), Image.Resampling.LANCZOS)


def _faded(image: Any, solid: float) -> Any:
    if solid >= 0.995:
        return image
    out = image.copy()
    out.putalpha(out.getchannel("A").point(lambda a: int(a * solid)))
    return out


def trick_layer(size: tuple[int, int], name: str, u: float, box: tuple[float, float, float, float], facing: int) -> Any:
    """The trick's glyphs at `u` of it on a clear picture of `size`; `box` is the figure's (left, top, right, bottom) in it."""
    from PIL import Image

    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    t = tables()
    _t, glyph, colour, start, path = name.split(":")
    tracks = t.get("paths", {}).get(path, [])
    fx, fy = t.get("from", {}).get(start, (0.5, 0.5))
    k = (box[3] - box[1]) / TALL
    ox = (box[0] + box[2]) / 2.0 + facing * (fx - 0.5) * WIDE * k
    oy = box[1] + fy * (box[3] - box[1])
    move = path.rstrip("0123456789")
    for i, track in enumerate(tracks):
        #: As in the app: they set off one after another, what falls or rises at moments that do not line up.
        late = (0.27 * ((i * 0.618) % 1.0)) if move in ("fall", "rise") else i * (0.12 if move == "grow" else 0.027)
        at = (u - 0.06 - late) / 0.72
        if not 0.0 < at < 1.0:
            continue
        x, y, scale, solid = along(track, at)
        px = round(11.0 * k * scale)
        if px < 2 or solid <= 0.02:
            continue
        rainbow = t.get("rainbow") or ["#ffffff"]
        image = _glyph(glyph, rainbow[i % len(rainbow)] if colour == "rainbow" else colour, px)
        cx, cy = ox + facing * x * k, oy + y * k
        if image is not None and px / 2 <= cx <= size[0] - px / 2 and px / 2 <= cy <= size[1] - px / 2:
            layer.alpha_composite(_faded(image, solid), (int(cx - px / 2), int(cy - px / 2)))
    return layer


@lru_cache(maxsize=8)
def _sized(name: str, w: int, h: int, flip: bool) -> Any:
    """A ride at the size it is drawn at, kept for the length of the ride (only the figure on it leans from tick to tick)."""
    from PIL import Image

    image = _picture(f"ride_{name}").resize((w, h), Image.Resampling.LANCZOS)
    return image.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else image


def ride_room(box: tuple[int, int, int, int]) -> int:
    """The margin a ride needs round the figure's picture, in px."""
    return round(0.5 * (box[3] - box[1]))


def ride_layer(size: tuple[int, int], name: str, strength: float, box: tuple[float, float, float, float], facing: int) -> Any:
    """The ride alone, standing under (or over) a figure whose box is `box`: it comes out of nothing as `strength` rises."""
    from PIL import Image

    layer = Image.new("RGBA", size, (0, 0, 0, 0))
    base = _picture(f"ride_{name}")
    room = tables().get("box")
    if base is None or not room:
        return layer
    k = (box[3] - box[1]) / TALL
    grow = 0.75 + 0.25 * strength
    image = _sized(name, max(1, round(room["w"] * k * grow)), max(1, round(room["h"] * k * grow)), facing < 0)
    dx = (room["x"] - WIDE / 2) * k * grow
    if facing < 0:
        dx = -dx - image.width
    # grown from the soles, the one point that must not move under the feet
    at = (round((box[0] + box[2]) / 2.0 + dx), round(box[3] + (room["y"] - FEET) * k * grow))
    layer.paste(_faded(image, min(1.0, strength * 1.2)), at)
    return layer
