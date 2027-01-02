"""Source text: only the one list of scenes is read; each is run in the real app (tests/_screensaver_travel_live.js).

Scenes that travel (L-general-5600; the owner, 2026-12-23: "they dont procedurally generate and somethings are wrong, liek
kelp staying in th asame place on the screen as the scene moves to the right, fire being infront of the fire place on the
wooden floor, the coffee table and plants at the front moving with the screen").

Every thing a scene draws belongs to one depth and goes by at that depth's share of the camera's way; the ground is made as
it is come to, the same again on the way back; what hangs turns about its hook, stiff.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from tests._browsers import browser_run


ROOT = Path(__file__).resolve().parents[1]
_LIST = (ROOT / "frontend" / "js" / "screensaver-list.js").read_text(encoding="utf-8")
SCENES = {scene["id"]: scene for scene in json.loads(_LIST[_LIST.index("= [") + 2 : _LIST.rindex("]") + 1])}
#: Drawn in browsers side by side, the slow ones apart.
GROUPS = ("deep,sky,pond", "night,wash,relief", "home,pen,galaxy", "lake,tiles,train", "dusk,meadow,orbit", "rain,paper,marble", "atlantis", "lanterns,cave,library", "isles,balloons")
#: The battery savers of screensaver-quiet.js, twelve minutes of each (tests/_screensaver_savers_live.js).
SAVERS = "turning,moon,faces,leaf,windows,year,frost"
DRAWN = tuple(name for group in GROUPS for name in group.split(","))
#: What the light saver scenes and one's own pictures are is not drawn on the two stages.
ENDLESS = ("deep", "night", "lake", "dusk", "meadow", "paper", "tiles", "atlantis", "lanterns", "cave", "isles", "balloons")
BOUNDED = ("home", "rain", "train")
#: Let go, and hanging from nothing: a paper lantern on the air or the water, a page that got out of its book.
LOOSE = {"papers", "page"}
#: Hangs from nothing either: it stands on the floor and rocks, so it is its foot that stays.
ROCKS = {"rocker"}
#: So far off that no walk moves them: only what is in the sky, and only behind all that stands on the ground.
SKY = {"moon", "milky", "star", "glow", "disc", "cloud", "meteor", "tail", "streak"}

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")


@pytest.fixture(scope="module")
def seen(tmp_path_factory: pytest.TempPathFactory) -> dict:
    data = tmp_path_factory.mktemp("travel-data")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src"), "TESSELLATE_NO_AUTO_INSTALL": "1", "TESSELLATE_DATA_DIR": str(data)}
    log = (data / "server.log").open("w")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "tessellate.api.app:create_app", "--factory", "--port", str(port)], env=env, stdout=log, stderr=subprocess.STDOUT)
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

        def run(group: str) -> subprocess.CompletedProcess:
            return browser_run(["node", str(ROOT / "tests" / f"_screensaver_{'savers' if group == SAVERS else 'travel'}_live.js")], capture_output=True, text=True, env={**node_env, "SCENES": group}, timeout=240)

        found: dict = {}
        with ThreadPoolExecutor(3) as pool:
            for group, done in zip((*GROUPS, SAVERS), pool.map(run, (*GROUPS, SAVERS)), strict=True):
                if "Executable doesn't exist" in done.stderr or "Cannot find module" in done.stderr:
                    pytest.skip("needs playwright and its browser")
                assert done.returncode == 0, f"{group}: {done.stderr[-2000:]}"
                found.update(json.loads(done.stdout.strip().splitlines()[-1]))
        return found
    finally:
        server.terminate()
        server.wait(timeout=20)


def test_every_scene_drawn_on_the_stages_is_measured():
    drawn = {name for name, scene in SCENES.items() if scene["group"] == "full"}
    assert drawn <= set(DRAWN), sorted(drawn - set(DRAWN))


@pytest.mark.parametrize("name", ENDLESS + BOUNDED)
def test_nothing_that_stands_somewhere_stays_on_the_screen(seen, name):
    """Each thing goes by its depth's share of the camera's way; only the sky, behind it all, does not go."""
    places = seen[name]["shares"]
    assert len(places) == 3 and all(places), name
    for calls in places:
        back = [call for call in calls if call["where"] == "back"]
        land = next(i for i, call in enumerate(back) if call["kind"] == "layer" and call["share"] > 0.03)
        held = {call["name"] for call in back[:land] if abs(call["share"]) < 0.001}
        assert held <= SKY, f"{name}: held to the screen behind the land: {sorted(held - SKY)}"
        still = sorted({call["name"] for call in back[land:] + [call for call in calls if call["where"] == "front"] if call["share"] < 0.02})
        assert not still, f"{name}: held to the screen: {still}"


@pytest.mark.parametrize("name", ENDLESS + BOUNDED)
def test_what_is_nearer_goes_by_quicker(seen, name):
    """The far is drawn first; so where one is drawn over another the share never falls, and nothing before the ground is
    slower than it. (A balloon wholly above the trees is over nothing.)"""
    fast = 0
    for calls in seen[name]["shares"]:
        layers = [(call["name"], call["share"], call["y"], call["y"] + call["h"]) for call in calls if call["where"] == "back" and call["kind"] == "layer" and call["name"] not in SKY]
        back = [(a[:2], b[:2]) for a, b in zip(layers, layers[1:], strict=False) if b[1] < a[1] - 0.02 and b[3] > a[2] and a[3] > b[2]]
        assert not back, f"{name}: further off, yet drawn over what is nearer: {back[:3]}"
        slow = sorted({(call["name"], call["share"]) for call in calls if call["where"] == "front" and call["kind"] == "layer" and call["share"] < 0.99})
        assert not slow, f"{name}: in front of the ground, yet slower than it: {slow}"
        fast = max(fast, *(layer[1] for layer in layers))
    if "who" in SCENES[name]["own"]:
        assert fast > 0.98, f"{name}: nothing stands where the companion walks ({fast})"
    else:  # nobody walks there; it still has to have a depth to look into
        assert fast > 0.45, f"{name}: all of it is far away ({fast})"


@pytest.mark.parametrize("name", ENDLESS + BOUNDED)
def test_things_come_in_at_the_edge_and_are_there_again_on_the_way_back(seen, name):
    assert seen[name]["pops"] == [], name
    assert seen[name]["same"] is True, f"{name}: another place on the way back"


@pytest.mark.parametrize("name", ENDLESS)
def test_the_way_has_no_end_and_does_not_repeat(seen, name):
    it = seen[name]
    assert it["endless"] is True, name
    #: Twelve places, minutes apart (48,000 units at fifteen a second is most of an hour), none like another.
    assert it["places"] == [12, 12], f"{name}: {it['places']}"
    assert it["goes"] > 300, f"{name} hardly goes: {it['goes']} in a minute"


@pytest.mark.parametrize("name", DRAWN)
def test_each_start_is_another_place(seen, name):
    differs = seen[name]["differs"]
    assert differs["things"] or differs["picture"] > 4, f"{name}: the same from another seed: {differs}"


@pytest.mark.parametrize("name", DRAWN)
def test_what_hangs_turns_about_its_hook(seen, name):
    """The owner: the clock's "stick attached to the ball moving funkily at the top". Its top stays; it does not bend.
    A paper cloud's thread is slid along from above the picture, where its top is not seen."""
    loose = [one for one in seen[name]["hangs"] if one["name"] not in LOOSE | ROCKS and one["turn"] and (one["off"] > 0.6 and not one["above"] or one["bends"] > 0.01)]
    assert not loose, f"{name}: {loose}"
    slid = [one for one in seen[name]["hangs"] if one["name"] in ROCKS and one["foot"] > 0.6]
    assert not slid, f"{name}: rocks off the place it stands: {slid}"


def test_the_clocks_pendulum_swings_a_little_and_is_one_piece(seen):
    bob = next(one for one in seen["home"]["hangs"] if one["name"] == "bob" and one["seen"] >= 12)
    assert bob["off"] < 0.1 and 0.03 < bob["turn"] < 0.12, bob


def test_the_fire_burns_in_the_fireplace_behind_its_bars(seen):
    """The owner: "fire being infront of the fire place on the wooden floor"."""
    fires = seen["home"]["fires"]
    assert fires, "no fire came into the view"
    for fire in fires:
        drawn = dict(one.rsplit("@", 1) for one in fire["after"])
        assert list(drawn)[0] == "grate", fire
        assert "wood" in drawn and fire["foot"] < int(drawn["wood"]), f"on the floor, not in the hearth: {fire}"
        assert fire["head"] > 500, f"over the arch of it: {fire}"


@pytest.mark.parametrize("name", SAVERS.split(","))
def test_a_battery_saver_is_dark_seldom_drawn_and_never_in_one_place(seen, name):
    """The owner (2026-12-23): "can ther ebe more cheap options as well??" Milliseconds are for each second it is up."""
    assert SCENES[name]["group"] == "saver"
    got = seen[name]
    assert got["ms"] < 1 and got["perMinute"] <= 60 and got["loops"] == 0, got
    assert got["dark"] < 0.05, "mostly black"
    assert got["placed"] > 9 * got["boxes"], "all words on it stand somewhere else each minute"
    assert got["differs"], "another start, another picture"


def test_no_ice_comes_under_the_time(seen):
    """Window frost grows for ten minutes round the patch somebody breathed on, and the time stands in that patch."""
    assert seen["frost"]["iced"] == 0
    assert seen["windows"]["iced"] == 0  # no roof under the time


def test_the_bright_flake_never_crosses_the_time(seen):
    assert seen["leaf"]["met"] == 0


def test_a_battery_saver_follows_the_window_to_another_size(seen):
    """Made at 1440 wide and shown at 390, Window frost had its time off the side and its picture squashed."""
    turned = seen["turned"]
    assert {k: v for k, v in turned.items() if not v["inside"] or v["times"] != v["before"]} == {}
    assert {k: v for k, v in turned.items() if any(not 0.97 <= shape <= 1.03 for shape in v["shapes"])} == {}
    assert turned["frost"]["times"] == 1 and turned["frost"]["shapes"] and turned["still"]["shapes"]


def test_the_sky_and_the_words_of_the_savers_are_true(seen):
    """The moon against three eclipses, the stars' day against the sun's, and the lit words against the time."""
    sums = seen["sums"]
    assert all(min(age, 1 - age) < 0.002 for age in sums["new"]) and abs(sums["full"] - 0.5) < 0.002
    assert abs(sums["next"]) < 60, "minutes off the eclipse"
    assert sums["name"] == ["New moon", "Waxing crescent", "First quarter", "Waxing gibbous", "Full moon", "Waning gibbous", "Last quarter", "Waning crescent"]
    assert sums["again"] < 5, "the moon paints its whole face again at each phase"
    assert 0.0655 < sums["day"] < 0.0659, "3 minutes 56 seconds earlier each night"
    said = ["FOUR OCLOCK", "FIVE PAST FOUR", "HALF PAST FOUR", "QUARTER TO FIVE", "FIVE TO TWELVE", "TWENTY FIVE PAST TWELVE"]
    assert sums["words"] == [[True, f"IT IS {words}"] for words in said]
