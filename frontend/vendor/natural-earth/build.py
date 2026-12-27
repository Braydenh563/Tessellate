"""Makes the two pictures the "Above the Earth" screensaver reads (frontend/js/screensaver-orbit.js) from Natural Earth.

    mkdir ne && cd ne
    base=https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson
    for f in ne_50m_land ne_50m_lakes ne_10m_urban_areas ne_10m_populated_places_simple ne_10m_roads; do curl -O $base/$f.geojson; done
    curl -O https://naciscdn.org/naturalearth/50m/raster/NE1_50M_SR_W.zip && unzip NE1_50M_SR_W.zip
    python -I <this folder>/build.py ne

Needs Pillow and numpy. Both pictures are the whole Earth, longitude across and latitude down.
ground.webp: the land as it looks from above, run on under the sea so that no blue comes over a coast.
masks.webp, grey, three bands one under another: the coast (over half is land), the lights of towns and the roads
between them, and how shallow the sea is (half as high).
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

Image.MAX_IMAGE_PIXELS = None
WIDE = 2048
HIGH = WIDE // 2
FINE = 4  # drawn this many times larger, then brought down
OUT = Path(__file__).resolve().parent


def features(folder: Path, name: str) -> list[dict]:
    return json.loads((folder / f"{name}.geojson").read_text(encoding="utf-8"))["features"]


def points(line: list) -> list[tuple[float, float]]:
    k = WIDE * FINE / 360
    return [((at[0] + 180) * k, (90 - at[1]) * k) for at in line]


def fill(draw: ImageDraw.ImageDraw, shape: dict, ink: int, hole: int) -> None:
    for polygon in shape["coordinates"] if shape["type"] == "MultiPolygon" else [shape["coordinates"]]:
        draw.polygon(points(polygon[0]), fill=ink)
        for ring in polygon[1:]:
            draw.polygon(points(ring), fill=hole)


def smaller(big: Image.Image) -> Image.Image:
    return big.resize((WIDE, HIGH), Image.BOX)


def soft(values: np.ndarray, by: float) -> np.ndarray:
    """Blurred, and round the back of the Earth without a seam."""
    down, across = (np.fft.fftfreq(HIGH)[:, None], np.fft.rfftfreq(WIDE)[None, :])
    return np.fft.irfft2(np.fft.rfft2(values) * np.exp(-2 * (math.pi * by) ** 2 * (down**2 + across**2)), (HIGH, WIDE)).astype(np.float32)


def coast(folder: Path) -> Image.Image:
    big = Image.new("L", (WIDE * FINE, HIGH * FINE), 0)
    draw = ImageDraw.Draw(big)
    for one in features(folder, "ne_50m_land"):
        fill(draw, one["geometry"], 255, 0)
    for one in features(folder, "ne_50m_lakes"):
        fill(draw, one["geometry"], 0, 255)
    return big


#: Natural Earth's tints for a kind of land, and that land as a camera has it from above.
SEEN = [
    ((243, 234, 213), (205, 168, 122)), ((244, 240, 220), (216, 184, 138)),  # the Sahara, its sand seas
    ((171, 199, 173), (27, 47, 26)), ((176, 198, 172), (38, 53, 33)), ((187, 203, 181), (56, 65, 45)),  # rain forest, taiga, open taiga
    ((207, 218, 183), (62, 77, 42)), ((219, 225, 187), (84, 92, 52)), ((229, 230, 189), (118, 108, 66)), ((236, 236, 191), (130, 118, 74)),  # woods and fields
    ((209, 221, 189), (88, 92, 50)), ((235, 230, 195), (160, 130, 84)),  # savanna, the Sahel
    ((225, 215, 187), (156, 122, 82)), ((218, 204, 191), (158, 130, 100)), ((212, 201, 182), (146, 120, 92)),  # steppe, Gobi, Great Basin
    ((223, 223, 217), (122, 116, 100)), ((210, 212, 213), (142, 124, 106)),  # tundra, Tibet
    ((231, 236, 244), (238, 242, 247)), ((227, 233, 243), (232, 238, 245)),  # ice
]


def lights(folder: Path) -> np.ndarray:
    """Towns by their own outlines and by how many live there; roads only where towns are near."""
    towns = Image.new("L", (WIDE * FINE, HIGH * FINE), 0)
    draw = ImageDraw.Draw(towns)
    for one in features(folder, "ne_10m_urban_areas"):
        fill(draw, one["geometry"], 255, 0)
    built = np.asarray(smaller(towns), np.float32) / 255
    small, great = np.zeros((2, HIGH, WIDE), np.float32)
    for one in features(folder, "ne_10m_populated_places_simple"):
        [lon, lat] = one["geometry"]["coordinates"][:2]
        x, y = int((lon + 180) * WIDE / 360) % WIDE, min(HIGH - 1, int((90 - lat) * HIGH / 180))
        people = max(one["properties"]["pop_max"], 300)
        small[y, x] += (people / 1e6) ** 0.42
        great[y, x] += max(0.0, people / 1e6 - 0.4) ** 0.6
    roads = Image.new("L", (WIDE * FINE, HIGH * FINE), 0)
    draw = ImageDraw.Draw(roads)
    for one in features(folder, "ne_10m_roads"):
        kind = one["properties"]["type"]
        if not one["geometry"] or "Ferry" in kind:
            continue
        lines = one["geometry"]["coordinates"]
        for line in lines if one["geometry"]["type"] == "MultiLineString" else [lines]:
            draw.line(points(line), fill=255 if kind in ("Major Highway", "Beltway") else 120, width=2)
    ways = np.asarray(smaller(roads), np.float32) / 255
    near = np.clip(soft(built, 7) * 5 + soft(small, 7) * 4, 0, 1)
    out = built * (0.25 + 0.5 * near) + np.clip(soft(small, 0.55) * 1.1, 0, 0.7) + soft(great, 1.3) * 1.6 + ways * near * 0.34 + soft(built, 3) * 0.2
    return 1 - np.exp(-1.25 * np.clip(out, 0, None))


def ground(folder: Path, land: Image.Image) -> tuple[Image.Image, np.ndarray]:
    relief = Image.open(folder / "NE1_50M_SR_W" / "NE1_50M_SR_W.tif").convert("RGB").resize((WIDE, HIGH), Image.LANCZOS)
    seen = np.asarray(relief, np.float32) / 255
    inside = (np.asarray(smaller(land), np.float32) / 255 > 0.94).astype(np.float32)
    #: Its light and shade apart from its colour, so that a slope is a slope and not another kind of land.
    calm = np.stack([soft(seen[..., i] * inside, 1.6) for i in range(3)], axis=2) / np.maximum(soft(inside, 1.6), 1e-3)[..., None]
    slope = np.clip(seen.mean(axis=2) / np.maximum(calm.mean(axis=2), 0.05), 0.7, 1.2)
    deep, all_ = np.zeros_like(seen), np.zeros((HIGH, WIDE), np.float32)
    for tint, real in SEEN:
        far = ((calm * 255 - np.array(tint, np.float32)) ** 2).sum(axis=2)
        weight = np.exp(-far / 90) + 1 / (30 + far) ** 2
        deep += weight[..., None] * (np.array(real, np.float32) / 255) ** 2.2
        all_ += weight
    deep = deep / all_[..., None] * (slope**3.2)[..., None]
    #: Two lands of one tint on the map: the middle of Australia is red.
    lat, lon = np.linspace(90, -90, HIGH)[:, None], np.linspace(-180, 180, WIDE)[None, :]
    red = np.exp(-(((lat + 24.5) / 6.5) ** 2) - ((lon - 131) / 12) ** 2)[..., None]
    deep = deep * (1 - red + red * np.array([1.12, 0.7, 0.5]))
    #: The land goes on under the sea, softly.
    out, have = deep * inside[..., None], inside
    for by in (1.5, 4, 12, 40):
        weight = soft(inside, by)
        spread = np.stack([soft(deep[..., i] * inside, by) for i in range(3)], axis=2) / np.maximum(weight, 1e-4)[..., None]
        fresh = ((have < 0.5) & (weight > 0.02))[..., None]
        out = np.where(fresh, spread, out)
        have = np.maximum(have, fresh[..., 0])
    shallow = np.clip((seen[..., 1] - 0.56) / 0.2, 0, 1) * (1 - inside)
    return Image.fromarray((np.clip(out, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)), np.maximum(shallow, inside * 0.9)


def grey(values: np.ndarray) -> Image.Image:
    return Image.fromarray((np.clip(values, 0, 1) * 255).astype(np.uint8), "L")


if __name__ == "__main__":
    source = Path(sys.argv[1])
    land = coast(source)
    picture, shallow = ground(source, land)
    picture.save(OUT / "ground.webp", quality=72, method=6)
    masks = Image.new("L", (WIDE, HIGH * 5 // 2))
    masks.paste(smaller(land).filter(ImageFilter.GaussianBlur(0.6)), (0, 0))
    masks.paste(grey(lights(source)), (0, HIGH))
    masks.paste(grey(shallow).resize((WIDE, HIGH // 2), Image.BOX), (0, HIGH * 2))
    masks.save(OUT / "masks.webp", quality=70, method=6)
