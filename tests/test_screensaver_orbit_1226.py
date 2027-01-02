"""Above the Earth (screensaver-orbit.js; the owner, 2026-12-26: "accuracy, more depth"): what it says of the sky and of
the land is true, it is drawn a part a frame, and it comes back when its picture was taken away.

The sums run alone in node; the pictures of the Earth are read as they ship; the rest is in the real app
(tests/_screensaver_orbit_live.js)."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import pytest

from tests._browsers import browser_run

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "frontend" / "js" / "screensaver-orbit.js"
EARTH = ROOT / "frontend" / "vendor" / "natural-earth"

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")

SUMS = """
const { readFileSync } = require('node:fs');
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
globalThis.window = globalThis;
globalThis.screensaverPlaces = {};
globalThis.screensaverPaint = { TAU: Math.PI * 2, clamp, ease: (a, b, v) => clamp((v - a) / (b - a)), life: {} };
(0, eval)(readFileSync(process.argv[1], 'utf8'));
const { sunAt, moonAt } = screensaverPaint.orbitSums;
const deg = (v) => v * 180 / Math.PI;
const out = {};
for (const ms of JSON.parse(process.argv[2])) {
  const [sun, moon] = [sunAt(ms), moonAt(ms)];
  out[ms] = { lat: deg(sun.lat), lon: deg(sun.lon), age: moon.age, moon: [deg(moon.lat), deg(moon.lon)] };
}
console.log(JSON.stringify(out));
"""


def _ms(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=UTC).timestamp() * 1000)


#: The minutes of 2026's solstices and equinoxes, and how far north the sun is then.
TURNS = {"2026-03-20T14:46": 0.0, "2026-06-21T08:25": 23.436, "2026-09-23T00:05": 0.0, "2026-12-21T20:50": -23.436}
#: Noon at Greenwich, and how many minutes the sun is ahead of the clock there (the almanac's equation of time).
NOONS = {"2026-02-11T12:00": -14.2, "2026-04-15T12:00": -0.1, "2026-05-14T12:00": 3.7, "2026-07-26T12:00": -6.5, "2026-11-03T12:00": 16.4, "2026-12-25T12:00": -0.1}
#: The middle of an eclipse is a new or a full moon to within minutes: three of the sun, two of the moon.
NEW = ("2024-04-08T18:21", "2026-08-12T17:37", "2027-08-02T10:05")
FULL = ("2025-09-07T18:09", "2026-03-03T11:38")


@pytest.fixture(scope="module")
def sky() -> dict:
    asked = [_ms(text) for text in (*TURNS, *NOONS, *NEW, *FULL)]
    done = subprocess.run(["node", "-e", SUMS, str(SCENE), json.dumps(asked)], capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return {int(ms): one for ms, one in json.loads(done.stdout).items()}


@pytest.mark.parametrize(("when", "north"), TURNS.items())
def test_the_sun_is_over_the_tropics_and_the_equator_when_the_year_turns(sky, when, north):
    assert abs(sky[_ms(when)]["lat"] - north) < 0.02


@pytest.mark.parametrize(("when", "ahead"), NOONS.items())
def test_at_noon_the_sun_is_over_greenwich_but_for_the_minutes_the_almanac_gives(sky, when, ahead):
    """Four minutes a degree; a sun ahead of the clock is west of it already."""
    assert abs(-sky[_ms(when)]["lon"] * 4 - ahead) < 0.3


def test_the_moon_is_new_and_full_when_there_was_an_eclipse(sky):
    for when in NEW:
        age = sky[_ms(when)]["age"]
        assert min(age, 1 - age) < 0.002, (when, age)
    for when in FULL:
        assert abs(sky[_ms(when)]["age"] - 0.5) < 0.002, when


def test_at_an_eclipse_the_moon_stands_where_the_sun_does(sky):
    """So its place is right, and not only its age: in 2024 the middle of the shadow was over Mexico."""
    one = sky[_ms(NEW[0])]
    assert abs(one["moon"][0] - one["lat"]) < 1.2 and abs(one["moon"][1] - one["lon"]) < 1.2, one


# --- the Earth's own pictures ---

#: Latitude and longitude, far enough from a coast for a picture of 2048.
LAND = {"Sahara": (23, 10), "Alice Springs": (-23.7, 133.9), "Kansas": (38.5, -98), "Amazon": (-5, -62), "Siberia": (62, 100), "South Pole": (-88, 0), "Madagascar": (-19, 46.7), "Honshu": (36.3, 138.6)}
SEA = {"mid Atlantic": (0, -25), "Pacific": (10, -150), "Mediterranean": (34, 19), "Bay of Bengal": (14, 88), "Tasman Sea": (-38, 160), "Caspian Sea": (42, 50.5), "Hudson Bay": (59, -86), "Red Sea": (20, 38.5)}


@pytest.fixture(scope="module")
def bands():
    image = pytest.importorskip("PIL.Image").open(EARTH / "masks.webp").convert("L")
    wide, high = image.size
    assert high == wide * 5 // 4, "the coast and the lights, and the shallows half as high"

    def at(band: int, lat: float, lon: float, reach: int = 0) -> int:
        x, y = int((lon + 180) / 360 * wide), int((90 - lat) / 180 * wide / 2) + band * wide // 2
        return max(image.getpixel((x + i, y + j)) for i in range(-reach, reach + 1) for j in range(-reach, reach + 1))

    return at


def test_land_is_land_and_sea_is_sea(bands):
    assert [name for name, at in LAND.items() if bands(0, *at) < 200] == []
    assert [name for name, at in SEA.items() if bands(0, *at) > 50] == []


def test_the_lights_are_where_people_live(bands):
    towns = {"Paris": (48.86, 2.35), "Tokyo": (35.68, 139.69), "New York": (40.75, -73.95), "Delhi": (28.6, 77.2), "Lagos": (6.5, 3.4), "Sao Paulo": (-23.55, -46.6), "Sydney": (-33.87, 151.1)}
    dark = {"Sahara": (23, 10), "Greenland": (73, -40), "Gibson Desert": (-24.5, 124.5), "Tibet": (34, 86), "mid Atlantic": (0, -25)}
    assert [name for name, at in towns.items() if bands(1, *at, reach=2) < 150] == []
    assert [name for name, at in dark.items() if bands(1, *at, reach=2) > 25] == []


def test_the_pictures_are_small():
    size = sum((EARTH / name).stat().st_size for name in ("ground.webp", "masks.webp"))
    assert size < 300_000, size


# --- in the app ---

@pytest.fixture(scope="module")
def live(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("orbit-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    log = (data / "server.log").open("w")
    command = [sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)]
    server = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(80):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=1)
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.skip("the server did not come up")
        node_env = {**env, "BASE": f"http://127.0.0.1:{port}", "SWEEPS": str(ROOT / "scratchpad" / "ui-sweeps"), "SCRATCH": str(data)}
        node_env.setdefault("PLAYWRIGHT_BROWSERS_PATH", "/opt/pw-browsers")
        node_env["NODE_PATH"] = os.pathsep.join(filter(None, [node_env.get("NODE_PATH", ""), "/opt/node22/lib/node_modules"]))
        done = browser_run(["node", str(ROOT / "tests" / "_screensaver_orbit_live.js")], capture_output=True, text=True, env=node_env, timeout=240)
        if "Executable doesn't exist" in done.stderr or "Cannot find module" in done.stderr:
            pytest.skip("needs playwright and its browser")
        assert done.returncode == 0, done.stderr[-2000:]
        return json.loads(done.stdout.strip().splitlines()[-1])
    finally:
        server.terminate()
        server.wait(timeout=20)


def test_it_does_not_come_up_without_its_pictures_and_does_when_they_are_there(live):
    assert live["without"] == {"up": False, "threw": True}
    assert live["with"] is True


def test_the_pictures_come_with_the_scene_and_not_before(live):
    assert live["asked"] == {"open": 0, "scene": 2}


def test_the_day_is_over_the_place_it_is_day_at(live):
    """The same place at its noon and at its midnight, twelve hours apart: lit, then dark but for its towns."""
    assert live["noon"] > 70 and live["midnight"] < 40, (live["noon"], live["midnight"])


def test_the_earth_is_drawn_a_part_a_frame_and_shown_when_it_is_whole(live):
    parts = live["parts"]
    assert parts["perFrame"] == 1 and parts["still"] > 1, parts
    assert parts["between"] == 0 and parts["whole"] > 0, "nothing of a half drawn Earth is seen"


def test_with_reduced_motion_nothing_in_it_moves(live):
    assert live["quiet"] == {"loops": 0, "moved": 0}


def test_a_lost_picture_comes_back_and_an_ended_one_is_let_go(live):
    assert live["lost"] is True and live["back"] > 0.9 * live["before"] > 0, live
    assert live["freed"] == [True, True]
